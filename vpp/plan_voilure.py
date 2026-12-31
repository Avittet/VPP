# -*- coding: utf-8 -*-
"""Plan de voilure : lit le contour des voiles dans un DXF ou un STL, reconnaît la grand-voile, le foc et le spi, et en tire les cases de la fiche.

DXF : le bateau vu de côté ; chaque voile est un contour fermé (polyligne ou spline, ou bien des lignes et des arcs mis bout à bout). Le mât, la bôme, la coque et le cadre du plan sont écartés d'après leur forme.
STL : une voile par fichier ; son contour est relevé sur 80 coupes horizontales.
Un contour est une suite de points (x vers l'avant, z vers le haut), en m.
"""
import re
from math import atan, cos, degrees, hypot, pi, radians, sin, tan
from typing import NamedTuple

import numpy as np

from .fiche import arrondi
from .hydrostatique import UNITES, couper, lire_stl
from .voiles import aire_et_centre

UNITES_DXF = {1: 0.0254, 2: 0.3048, 4: 0.001, 5: 0.01, 6: 1.0}                             # $INSUNITS : pouces, pieds, mm, cm, m
ROLES = {"S_gv": "grand-voile", "S_foc": "foc", "S_spi": "spi"}
INDICES = {"S_gv": r"(^|[^a-z])gv([^a-z]|$)|grand.?voile|main", "S_foc": r"foc|g[ée]nois|solent|trinquette|jib|genoa", "S_spi": r"spi|kite|gennaker"}          # mots cherchés dans le nom du calque ou du fichier


class Voile(NamedTuple):
    nom: str                       # calque du DXF ou nom du fichier STL
    contour: np.ndarray            # (n, 2)
    aire: float                    # m² ; sur un STL, celle de la voile creusée


class Plan(NamedTuple):
    voiles: list                   # de la plus grande à la plus petite
    roles: dict                    # {S_gv, S_foc, S_spi : numéro dans « voiles »}
    unite: str
    avant: str                     # « +x » ou « −x » : où est l'avant dans le fichier


# ------------------------------------------------------------------------------------------------ DXF
def _entites(texte):
    """({nom : (origine, entités)} des blocs, entités du dessin, unité). Une entité : (type, [(code, valeur)], sommets de polyligne)."""
    lignes = texte.splitlines()
    paires = [(int(c), v.strip()) for c, v in zip(lignes[::2], lignes[1::2])]
    blocs, dessin, unite, section, cible = {}, [], None, "", None
    for k, (code, valeur) in enumerate(paires):
        if code == 9 and valeur == "$INSUNITS":
            unite = UNITES_DXF.get(int(paires[k + 1][1]))
        if code != 0:
            if cible is not None and cible:
                (cible[-1][2][-1] if cible[-1][2] and section == "sommet" else cible[-1][1]).append((code, valeur))
            continue
        if valeur == "SECTION":
            section = paires[k + 1][1]
            cible = dessin if section == "ENTITIES" else [] if section == "BLOCKS" else None
        elif valeur == "BLOCK":
            cible = [("BLOCK", [], [])]
        elif valeur == "ENDBLK" and cible:
            entete = dict(cible[0][1])
            blocs[entete.get(2, "")] = np.array([float(entete.get(c, 0)) for c in (10, 20, 30)]), cible[1:]
            cible = []
        elif cible is not None and valeur == "VERTEX" and cible:
            cible[-1][2].append([])
            section = "sommet"
        elif cible is not None:
            section = "" if valeur in ("SEQEND", "ENDSEC") else section if section != "sommet" else ""
            cible.append((valeur, [], []))
    return blocs, dessin, unite


def _arc(a, b, bombe):
    """Points de l'arc de a à b ; bombe : tangente du quart de son angle (« bulge » du format DXF)."""
    if not bombe:
        return [a]
    angle, d = 4 * atan(bombe), (b - a)
    centre = (a + b) / 2 + np.array([-d[1], d[0]]) / 2 / tan(angle / 2)
    t, r = np.linspace(0, angle, 13)[:-1], a - centre
    return [centre + np.array([r[0] * cos(u) - r[1] * sin(u), r[0] * sin(u) + r[1] * cos(u)]) for u in t]


def _courbe(type_, codes, sommets):
    """(points (n, 3), fermée) d'une entité, ou None si ce n'est pas une ligne."""
    un = lambda c, defaut=0.0: float(next((v for k, v in codes if k == c), defaut))
    tous = lambda *cs: np.array([[float(v) for k, v in codes if k == c] or [0.0] * sum(k == cs[0] for k, _ in codes) for c in cs]).T
    N = np.array([un(210), un(220), un(230, 1.0)])                                         # une entité plane est écrite dans son propre repère, de normale N
    N = N / np.linalg.norm(N)
    X = np.cross((0, 1, 0) if max(abs(N[0]), abs(N[1])) < 1 / 64 else (0, 0, 1), N)
    X = X / np.linalg.norm(X)
    espace = lambda p, h=0.0: np.outer(p[:, 0], X) + np.outer(p[:, 1], np.cross(N, X)) + h * N
    if type_ == "LINE":
        return np.array([[un(10), un(20), un(30)], [un(11), un(21), un(31)]]), False
    if type_ in ("LWPOLYLINE", "POLYLINE") and not int(un(70)) & 80:                         # 80 : ce n'est pas une ligne, mais un maillage
        sommets = [s for s in sommets if not int(float(dict(s).get(70, 0))) & 16]            # 16 : point de contrôle d'une courbe, pas un point de la ligne
        if type_ == "POLYLINE" and int(un(70)) & 8:                                         # polyligne en 3D : pas de repère propre
            return np.array([[float(dict(s).get(c, 0)) for c in (10, 20, 30)] for s in sommets]), bool(int(un(70)) & 1)
        if type_ == "LWPOLYLINE":
            sommets = []
            for c, v in codes:
                if c == 10:
                    sommets.append([])
                if c in (10, 20, 42) and sommets:
                    sommets[-1].append((c, v))
        p = [(np.array([float(dict(s).get(10, 0)), float(dict(s).get(20, 0))]), float(dict(s).get(42, 0))) for s in sommets]
        fermee = bool(int(un(70)) & 1)
        points = [q for (a, bombe), (b, _) in zip(p, p[1:] + p[:1]) for q in _arc(a, b, bombe)] if fermee else [q for (a, bombe), (b, _) in zip(p, p[1:]) for q in _arc(a, b, bombe)] + [p[-1][0]]
        return espace(np.array(points), un(38, un(30))), fermee
    if type_ == "ARC":
        a, b = un(50), un(51)
        t = np.radians(np.linspace(a, b if b > a else b + 360, 33))
        return espace(np.stack([un(10) + un(40) * np.cos(t), un(20) + un(40) * np.sin(t)], 1), un(30)), False
    if type_ == "ELLIPSE":
        grand = np.array([un(11), un(21), un(31)])
        t = np.linspace(un(41), un(42, 2 * pi), 65)
        return np.array([un(10), un(20), un(30)]) + np.outer(np.cos(t), grand) + np.outer(np.sin(t), un(40, 1.0) * np.cross(N, grand)), abs(un(42, 2 * pi) - un(41) - 2 * pi) < 1e-6
    if type_ == "SPLINE":
        from scipy.interpolate import BSpline, make_interp_spline
        noeuds, C, fermee, n = tous(40)[:, 0], tous(10, 20, 30), bool(int(un(70)) & 1), int(un(71, 3))
        if len(C) > n:
            w = tous(41)[:, 0] if any(k == 41 for k, _ in codes) else np.ones(len(C))
            q = BSpline(noeuds, np.column_stack([C * w[:, None], w]), n)(np.linspace(noeuds[n], noeuds[-n - 1], 81))
            return q[:, :3] / q[:, 3:], fermee
        passage = tous(11, 21, 31)                                                           # spline donnée par ses points de passage
        return (make_interp_spline(np.linspace(0, 1, len(passage)), passage, min(3, len(passage) - 1))(np.linspace(0, 1, 81)), fermee) if len(passage) > 1 else None
    return None


def _lignes(entites, blocs, profondeur=0):
    """[(calque, points (n, 3), fermée)], blocs compris."""
    r = []
    for type_, codes, sommets in entites:
        if (67, "1") in codes:                                                               # dessinée sur une feuille de mise en page : cadre, cartouche
            continue
        calque = next((v for k, v in codes if k == 8), "")
        if type_ == "INSERT" and profondeur < 4:
            c = {k: v for k, v in codes[::-1]}
            origine, contenu = blocs.get(c.get(2), (np.zeros(3), []))
            f, a = (lambda k, d: float(c.get(k, d))), radians(float(c.get(50, 0)))
            tourner = np.array([[cos(a), sin(a), 0], [-sin(a), cos(a), 0], [0, 0, 1]])
            r += [(k if k not in ("", "0") else calque, (p - origine) * [f(41, 1), f(42, 1), f(43, 1)] @ tourner + [f(10, 0), f(20, 0), f(30, 0)], fermee) for k, p, fermee in _lignes(contenu, blocs, profondeur + 1)]
        elif (courbe := _courbe(type_, codes, sommets)) is not None and len(courbe[0]) > 1:
            r.append((calque, *courbe))
    return r


def _chainer(lignes, jeu):
    """(contours fermés, lignes qui restent). Les morceaux qui se suivent bout à bout, à « jeu » près, forment un contour ; les bouts libres (lattes, cotes) sont laissés."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree
    fermes = [(c, p) for c, p, f in lignes if f or np.linalg.norm(p[0] - p[-1]) < jeu]
    ouverts = [(c, p, f) for c, p, f in lignes if not f and np.linalg.norm(p[0] - p[-1]) >= jeu]
    if not ouverts:
        return fermes, []
    bouts = np.array([q for _, p, _ in ouverts for q in (p[0], p[-1])])
    paires = np.array(sorted(cKDTree(bouts).query_pairs(jeu)), dtype=int).reshape(-1, 2)
    noeud = connected_components(coo_matrix((np.ones(len(paires)), paires.T), shape=(len(bouts), len(bouts))), directed=False)[1]          # les bouts qui se touchent
    noeuds, voisins = [(int(noeud[2 * k]), int(noeud[2 * k + 1])) for k in range(len(ouverts))], {int(n): set() for n in noeud}
    for k, n in enumerate(noeuds):
        voisins[n[0]].add(k), voisins[n[1]].add(k)
    libres = [n for n, v in voisins.items() if len(v) == 1]
    while libres:                                                                            # une ligne qui ne mène nulle part n'est pas un bord de voile
        for k in list(voisins[libres.pop()]):
            for m in noeuds[k]:
                voisins[m].discard(k)
                libres += [m] if len(voisins[m]) == 1 else []
    restants, prises = set().union(*voisins.values()), set()
    while restants:
        k = restants.pop()
        (depart, n), suite = noeuds[k], [(k, 1)]
        while n != depart and len(v := voisins[n] & restants) == 1:
            k = v.pop()
            restants.discard(k)
            suite.append((k, 1 if noeuds[k][0] == n else -1))
            n = noeuds[k][1] if noeuds[k][0] == n else noeuds[k][0]
        if n == depart:
            fermes.append((ouverts[suite[0][0]][0], np.concatenate([ouverts[k][1][::sens][:-1] for k, sens in suite])))
            prises |= {k for k, _ in suite}
    return fermes, [l for k, l in enumerate(ouverts) if k not in prises]


def _fermer(lignes, jeu):
    """[(calque, contour fermé)] : d'abord calque par calque, car le mât ou la bôme touchent souvent la voile, puis tous les calques ensemble."""
    fermes, restes = [], []
    for calque in dict.fromkeys(c for c, *_ in lignes):
        f, r = _chainer([l for l in lignes if l[0] == calque], jeu)
        fermes += f
        restes += r
    return fermes + _chainer(restes, jeu)[0]


def lire_dxf(contenu):
    """([(calque, contour (n, 2) dans l'unité du fichier)], unité en m ou None). contenu : octets d'un DXF en texte."""
    if contenu[:18] == b"AutoCAD Binary DXF":
        raise ValueError("DXF binaire : enregistre-le en DXF texte (ASCII).")
    try:
        blocs, dessin, unite = _entites(contenu.decode("utf-8", errors="replace"))
    except (ValueError, IndexError):
        raise ValueError("ce fichier n'est pas un DXF lisible.") from None
    lignes = _lignes(dessin, blocs)
    if not lignes:
        raise ValueError("aucune ligne dans ce DXF.")
    P = np.concatenate([p for _, p, _ in lignes])
    dx, dy, dz = np.ptp(P, axis=0)
    plan = (0 if dx >= dy else 1, 2) if dz > 0.01 * max(dx, dy) else (0, 1)                 # vue de côté : dans le plan vertical, ou à plat dans le plan du dessin
    return _fermer([(c, p[:, plan], f) for c, p, f in lignes], 1e-3 * max(np.ptp(P[:, plan[0]]), np.ptp(P[:, plan[1]]))), unite


# ------------------------------------------------------------------------------------------------ STL
def contour_stl(F, n=80):
    """(contour (n, 2) de la voile étalée à plat, aire en m²). F : facettes orientées, en m. La largeur se mesure le long de la toile, creux compris, à partir du bord avant."""
    z0, z1 = F[..., 2].min(), F[..., 2].max()
    bas, haut, coupes = F[..., 2].min(1), F[..., 2].max(1), []
    for h in z0 + (z1 - z0) * (1 - np.cos(np.linspace(0.02, pi - 0.02, n))) / 2:
        s = couper(F[(bas < h) & (haut >= h)], 2, h)[1]
        if len(s):
            coupes.append((s[..., 0].max(), np.linalg.norm(s[:, 1] - s[:, 0], axis=1).sum(), hypot(np.ptp(s[..., 0]), np.ptp(s[..., 1])), h))
    avant, largeur, corde, z = np.array(coupes).T
    faces = 2 if np.median(largeur / corde) > 1.6 else 1                                       # une voile épaisse a deux faces
    contour = np.concatenate([np.stack([avant, z], 1), np.stack([avant - largeur / faces, z], 1)[::-1]])
    return contour, np.linalg.norm(np.cross(F[:, 1] - F[:, 0], F[:, 2] - F[:, 0]), axis=1).sum() / 2 / faces


# ------------------------------------------------------------------------------------------------ reconnaître et mesurer
def bords(contour, z):
    """(x de l'arrière, x de l'avant) du contour à la hauteur z ; None s'il n'y passe pas."""
    a, b = contour, np.roll(contour, -1, axis=0)
    k = (a[:, 1] <= z) != (b[:, 1] <= z)
    if not k.any():
        return None
    x = a[k, 0] + (z - a[k, 1]) / (b[k, 1] - a[k, 1]) * (b[k, 0] - a[k, 0])
    return x.min(), x.max()


def coins(contour):
    """(amure, tête, écoute) : les coins en bas à l'avant, en haut à l'avant et en bas à l'arrière. Le bord avant va de l'amure à la tête."""
    x, z = contour.T
    return contour[(x - z).argmax()], contour[(x + z).argmax()], contour[(-x - z).argmax()]


def _angle(contour):
    """Angle du bord avant avec la verticale (degrés), positif si la tête est en arrière."""
    (xa, za), (xb, zb), _ = coins(contour)
    return degrees(atan((xa - xb) / (zb - za))) if zb > za else 90.0


def _droiture(contour):
    """Petit pour une grand-voile bien orientée : bord avant vertical et droit."""
    (xa, za), (xb, zb), _ = coins(contour)
    ecarts = [abs(b[1] - (xa + (xb - xa) * t)) for t in np.linspace(0.1, 0.9, 20) if (b := bords(contour, za + t * (zb - za)))]
    return abs(_angle(contour)) + 300 * float(np.mean(ecarts or [1])) / np.ptp(contour[:, 1])


def _ventre(contour):
    """De combien le bord avant passe devant la droite qui joint ses coins, rapporté à la hauteur : presque rien pour un foc tendu sur son étai, beaucoup pour un spi."""
    (xa, za), (z0, z1) = coins(contour)[0], (contour[:, 1].min(), contour[:, 1].max())
    xb = contour[contour[:, 1] > z1 - 1e-3 * (z1 - z0), 0].max()                             # la tête
    return max((b[1] - (xa + (xb - xa) * t) for t in np.linspace(0.1, 0.9, 20) if (b := bords(contour, za + t * (z1 - za)))), default=0.0) / (z1 - z0)


def lire(fichiers, unite="devinée", avant="deviné"):
    """Plan. fichiers : [(nom, contenu)], un DXF ou un STL par voile ; unite et avant : ceux des menus de la page."""
    dxf = [f for f in fichiers if f[0].lower().endswith(".dxf")]
    if len(dxf) > 1 or dxf and len(fichiers) > 1:
        raise ValueError("un seul DXF à la fois, ou un STL par voile.")
    if dxf:
        contours, metre = lire_dxf(dxf[0][1])
        brutes = [(c, p, None) for c, p in contours if len(p) > 2]
    else:
        facettes = [(nom, lire_stl(contenu)) for nom, contenu in fichiers]
        axe = int(np.ptp(np.concatenate([F.reshape(-1, 3) for _, F in facettes])[:, :2], axis=0).argmax())          # le plus long des deux axes horizontaux
        sens = [1] if avant == "+x" else [-1] if avant == "−x" else [1, -1]
        essais = [[(re.sub(r"\.stl$", "", nom, flags=re.I), *contour_stl(F[..., [axe, 1 - axe, 2]] * [s, 1, 1])) for nom, F in facettes] for s in sens]          # la largeur se compte depuis l'avant : il faut le connaître
        k = min(range(len(sens)), key=lambda k: min(_droiture(p) for _, p, _ in essais[k]))
        brutes, metre, avant = [(nom, p * [sens[k], 1], a) for nom, p, a in essais[k]], None, "+x" if sens[k] == 1 else "−x"
    aires = [aire if aire is not None else aire_et_centre([tuple(q) for q in p])[0] for _, p, aire in brutes]
    tailles = [np.ptp(p, axis=0) for _, p, _ in brutes]
    larges = [k for k, (l, h) in enumerate(tailles) if 0.06 * h**2 < aires[k] < (0.97 * l * h if dxf else np.inf)]          # ni mât, trop étroit, ni cadre ou cartouche : un rectangle
    larges = [k for k in larges if tailles[k][1] > max(0.8 * tailles[k][0], 0.3 * max(tailles[j][1] for j in larges))]      # ni bôme, ni coque, plus longues que hautes ; ni petit détail
    if not larges:
        raise ValueError("aucun contour fermé assez grand pour une voile. Dans le DXF, dessine chaque voile, vue de côté, avec une polyligne fermée.")
    hauteur = max(np.ptp(brutes[k][1][:, 1]) for k in larges)
    if unite == "devinée":
        metre = metre if metre and 2 < hauteur * metre < 100 else next((v for v in (1.0, 0.001, 0.01) if 2 < hauteur * v < 100), 1.0)
        unite = next((n for n, v in UNITES.items() if abs(v - metre) < 1e-9), f"{metre:g} m")
    else:
        metre = UNITES[unite]
    ordre = sorted(larges, key=lambda k: -aires[k])
    if avant == "deviné":                                                                    # la grand-voile a le bord avant le plus vertical : le bon sens est celui où on la trouve
        avant = min(("+x", "−x"), key=lambda a: min(_droiture(brutes[k][1] * [1 if a == "+x" else -1, 1]) for k in ordre[:4]))
    s = -1.0 if avant[0] == "−" else 1.0
    voiles = [Voile(brutes[k][0], brutes[k][1] * [s * metre, metre], aires[k] * metre**2) for k in ordre]
    return Plan(voiles, reconnaitre(voiles), unite, avant)


def reconnaitre(voiles):
    """{rôle : numéro}, d'après le nom du calque ou du fichier, puis la forme : bord avant presque vertical pour la grand-voile, plus en avant et droit pour le foc, plus en avant et bombé pour le spi."""
    roles = {}
    for r, motif in INDICES.items():
        trouves = [k for k, v in enumerate(voiles) if re.search(motif, v.nom, re.I) and k not in roles.values()]
        if trouves:
            roles[r] = trouves[0]
    libres = [k for k in range(len(voiles)) if k not in roles.values()]
    if "S_gv" not in roles and libres:
        droites = [k for k in libres if abs(_angle(voiles[k].contour)) < 13]
        if droites:
            roles["S_gv"] = droites[0]
            libres.remove(droites[0])
    if "S_gv" in roles:
        x_mat = coins(voiles[roles["S_gv"]].contour)[0][0]
        devant = [k for k in libres if coins(voiles[k].contour)[0][0] > x_mat + 0.02 * np.ptp(voiles[k].contour[:, 1])]
        ventrues = [k for k in devant if _ventre(voiles[k].contour) > 0.06]
        for r, choix in (("S_spi", ventrues), ("S_foc", [k for k in devant if k not in ventrues])):          # à défaut de nom : la plus grande de chaque sorte
            if r not in roles and choix:
                roles[r] = choix[0]
    return roles


def mesurer(gv, foc=None, spi=None):
    """{case de la feuille « voiles » : valeur}, dans les axes du plan. Chaque voile est un Voile ou None."""
    bas, haut, ecoute = coins(gv.contour)
    P, pente = haut[1] - bas[1], (bas[0] - haut[0]) / (haut[1] - bas[1])
    guindant = lambda z: bas[0] - pente * (z - bas[1])
    largeur = lambda h: (lambda b: guindant(bas[1] + h * P) - b[0] if b else 0.0)(bords(gv.contour, bas[1] + h * P))
    en_haut = np.array([largeur(h) for h in np.linspace(0.875, 1, 201)[:-1]] + [largeur(1 - 1e-6)])
    tetiere = 2 * float((en_haut[1:] + en_haut[:-1]).mean() / 2) - en_haut[0]                # largeur en tête qui garde la même aire au-dessus des 7/8, même si la têtière est inclinée
    r = dict(x=bas[0], z=bas[1], P=P, E=bas[0] - ecoute[0], MQW=largeur(0.25), MHW=largeur(0.5), MTW=largeur(0.75), MUW=largeur(0.875), quete=degrees(atan(pente)), S_gv=gv.aire)
    r["MHB"] = tetiere if tetiere > 0.02 * r["E"] else 0.0
    if foc:
        (xa, za), (xt, zt), _ = coins(foc.contour)
        L = hypot(xt - xa, zt - za)
        distance = ((foc.contour[:, 0] - xa) * (zt - za) - (foc.contour[:, 1] - za) * (xt - xa)) / L
        ecoute = foc.contour[distance.argmin()]
        r.update(I=zt - za, J=xa - bas[0], LP=-distance.min(), z_foc=za, z_ecoute=ecoute[1], avance=max(xt - guindant(zt), 0.0), S_foc=foc.aire)
    if spi:
        (xa, za), _, (xe, _) = coins(spi.contour)
        tete = spi.contour[:, 1].max()
        arriere, avant = bords(spi.contour, (za + tete) / 2)
        r.update(x_spi=xa, z_spi=za, z_tete_spi=tete, SFL=xa - xe, SHW=avant - arriere, S_spi=spi.aire)
    return {k: float(v) for k, v in r.items()}


def remplir(d, plan, roles, fichier, avec_place):
    """(fiche d avec les dimensions des voiles, [remarques]). roles : {S_gv, S_foc, S_spi : numéro ou None} ; avec_place : l'origine du plan est au tableau arrière, à la flottaison."""
    choisie = {r: plan.voiles[k] for r, k in roles.items() if k is not None}
    if "S_gv" not in choisie:
        raise ValueError("dis d'abord quel contour est la grand-voile.")
    if len({id(v) for v in choisie.values()}) < len(choisie):
        raise ValueError("le même contour sert deux fois : choisis-en un par voile.")
    r, v = mesurer(choisie["S_gv"], choisie.get("S_foc"), choisie.get("S_spi")), d["voiles"]
    notes = [f"Voiles mesurées dans **{fichier}** : {', '.join(f'{ROLES[k]} {arrondi(x.aire):.4g} m²'.replace('.', ',') for k, x in choisie.items())}."]
    if not avec_place:
        dx, dz = (v[k] - r[k] if v[k] is not None else None for k in ("x", "z"))              # le plan est posé sur l'amure de la grand-voile déjà donnée
        for cases, ecart in ((("x", "x_spi"), dx), (("z", "z_foc", "z_ecoute", "z_spi", "z_tete_spi"), dz)):
            for k in cases:
                if k in r:
                    r[k] = r[k] + ecart if ecart is not None else None
        manque = [t for t, ecart in (("x du mât", dx), ("la hauteur de l'amure de la grand-voile", dz)) if ecart is None]
        notes.append(f"Leur place reste à donner : {' et '.join(manque)} ; remplis, puis mesure de nouveau." if manque else "Leur place n'a pas changé : l'amure de la grand-voile est restée où la fiche la mettait.")
    r = {k: arrondi(float(x)) for k, x in r.items() if x is not None}
    return {**d, "voiles": {**v, **r}, "sources": {**d["sources"], "voiles": {**d["sources"]["voiles"], **dict.fromkeys(r, f"mesuré dans {fichier}")}}}, notes
