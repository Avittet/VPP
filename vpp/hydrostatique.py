# -*- coding: utf-8 -*-
"""Dimensions tirées d'une 3D (fichier STL) : une coque, pour une masse donnée et sans assiette, ou un appendice.

Volume sous l'eau : somme sur les facettes de (aire projetée sur l'horizontale × profondeur moyenne), formule de la divergence. Une ouverture verticale
(tableau arrière, plan de symétrie) n'y change rien ; un trou dans le fond, si : c'est pourquoi le volume est recalculé par les sections et comparé.
Repère : x vers l'avant depuis le point le plus en arrière de la coque, y = 0 dans son axe, z vers le haut depuis la flottaison trouvée.
"""
import re
from copy import copy
from math import atan, cos, degrees, radians, sin

import numpy as np

from .coques import integrale_sections, michell
from .fiche import arrondi
from .reperes import G, NOEUD, RHO_EAU

UNITES = {"m": 1.0, "cm": 0.01, "mm": 0.001, "pouces": 0.0254, "pieds": 0.3048}
AVANTS = ("+x", "−x", "+y", "−y")


# ------------------------------------------------------------------------------------------------ lecture
def lire_stl(contenu):
    """Facettes (n, 3 sommets, 3 coordonnées) d'un fichier STL, binaire ou texte."""
    n = int.from_bytes(contenu[80:84], "little")
    if n and len(contenu) >= 84 + 50 * n:
        facettes = np.frombuffer(contenu, dtype=[("normale", "<f4", 3), ("sommets", "<f4", (3, 3)), ("fin", "<u2")], offset=84, count=n)["sommets"].astype(float)
    else:
        nombres = re.findall(rb"vertex\s+(\S+)\s+(\S+)\s+(\S+)", contenu)
        facettes = np.array(nombres[:len(nombres) // 3 * 3], dtype=float).reshape(-1, 3, 3)
    if not len(facettes):
        raise ValueError("aucune facette lue : ce n'est pas un fichier STL.")
    return facettes


def deviner(facettes, appendice=False):
    """(unité, sens de l'avant) les plus plausibles : plus de 100 unités de long, ce sont des mm ; l'avant d'une coque est son bout le plus fin, celui d'un appendice le plus épais."""
    P = facettes.reshape(-1, 3)
    etendue = np.ptp(P, axis=0)
    axe = int(np.argmax(etendue[:2]))
    x, y = P[:, axe], P[:, 1 - axe]
    a, b = np.quantile(x, (0.05, 0.95))
    arriere, avant = np.ptp(y[x <= a]), np.ptp(y[x >= b])
    return "mm" if etendue.max() > 100 else "m", ("+" if (avant <= arriere) != appendice else "−") + "xy"[axe]


def orienter(facettes, unite, avant):
    """Facettes en mètres, x vers l'avant, z vers le haut (l'axe z du fichier)."""
    signe, axe = -1.0 if avant[0] == "−" else 1.0, "xy".index(avant[1])
    x, autre, z = signe * facettes[..., axe], facettes[..., 1 - axe], facettes[..., 2]
    return np.stack([x, autre * (signe if axe == 0 else -signe), z], axis=-1) * UNITES[unite]


# ------------------------------------------------------------------------------------------------ géométrie
def couper(F, axe, niveau):
    """Facettes du côté « coordonnée < niveau » ; celles que le plan traverse sont coupées. Renvoie aussi les segments de coupe."""
    v = F[..., axe] - niveau
    dessous, garde, segments = (v < 0).sum(axis=1), [], []
    garde.append(F[dessous == 3])
    for nombre in (1, 2):                                          # sommets dessous ; « seul » : celui qui est seul de son côté, mis en premier sans changer le sens
        T, w = F[dessous == nombre], v[dessous == nombre]
        if len(T):
            seul = np.argmin(w, axis=1) if nombre == 1 else np.argmax(w, axis=1)
            ordre = (seul[:, None] + np.arange(3)) % 3
            T, w = np.take_along_axis(T, ordre[..., None], 1), np.take_along_axis(w, ordre, 1)
            a, b, c = T[:, 0], T[:, 1], T[:, 2]
            ab, ac = (a + (p - a) * (w[:, 0] / (w[:, 0] - w[:, k]))[:, None] for p, k in ((b, 1), (c, 2)))
            garde += [np.stack([a, ab, ac], 1)] if nombre == 1 else [np.stack([ab, b, c], 1), np.stack([ab, c, ac], 1)]
            segments.append(np.stack([ab, ac], 1))
    return np.concatenate(garde), np.concatenate(segments) if segments else np.empty((0, 2, 3))


def mesurer_coupes(F, axe, niveaux, mesure):
    """« mesure » (fonction des points d'une coupe) pour la coupe de F par chaque plan « axe = niveau » ; nan si le plan ne coupe rien."""
    bas, haut = F[..., axe].min(1), F[..., axe].max(1)
    return np.array([mesure(s) if len(s := couper(F[(bas < h) & (haut >= h)], axe, h)[1]) else np.nan for h in niveaux])


def integrales(F):
    """Volume, centre de carène, surface de flottaison, son centre et son inertie en longueur, surface mouillée, et ce qui manque pour fermer la coque sur le côté. F : facettes sous l'eau, eau en z = 0."""
    a, b, c = F[:, 0], F[:, 1], F[:, 2]
    N = np.cross(b - a, c - a) / 2                                 # aire de chaque facette, portée par sa normale
    n, (x, y, z) = N[:, 2], np.moveaxis(F, 2, 0)
    produit = lambda f, g: (f.sum(1) * g.sum(1) + (f * g).sum(1)) / 12               # moyenne de f·g sur une facette
    V = (n * z.mean(1)).sum()
    if not V:
        return None
    xF = (n * x.mean(1)).sum() / n.sum()
    return dict(V=abs(V), B=tuple((n * m).sum() / V for m in (produit(x, z), produit(y, z), produit(z, z) / 2)), Aw=abs(n.sum()), xF=xF, I_L=abs((n * produit(x, x)).sum() - xF**2 * n.sum()), S=np.linalg.norm(N, axis=1).sum(),
                desordre=1 - abs(n.sum()) / np.abs(n).sum(), ouverture=abs(N[:, 1].sum()) / abs(n.sum()), tableau=np.abs(N[(N[:, 0] / np.maximum(np.linalg.norm(N, axis=1), 1e-12) < -0.9) & (x.min(1) < x.min() + 0.02 * np.ptp(x)), 0]).sum())


class Coque3D:
    """Une coque seule, sans appendices, orientée par « orienter ». Une demi-coque est complétée ; de deux coques, on garde celle dont y est positif."""

    def __init__(self, F):
        y = F[..., 1]
        bas, haut = y.min(), y.max()
        milieu, L = (bas + haut) / 2, np.ptp(F[..., 0])
        self.remarques = []
        if haut - bas > 0.05 * L and not ((y.min(1) < milieu + 0.02 * (haut - bas)) & (y.max(1) > milieu - 0.02 * (haut - bas))).any():
            F = F[y.mean(1) > milieu]
            y = F[..., 1]
            self.remarques.append("Deux coques dans le fichier : une seule est mesurée.")
            self.entraxe = float((y.min() + y.max()) - 2 * milieu)
            bas, haut = y.min(), y.max()
        else:
            self.entraxe = None
        z, N = F[..., 2], np.cross(F[:, 1] - F[:, 0], F[:, 2] - F[:, 0])
        flancs = N[:, 1].sum() / np.abs(N[:, 1]).sum() * np.sign((N[:, 2] * (z.mean(1) - z.max())).sum())          # 1 ou -1 si tous les flancs regardent du même côté, 0 pour une coque entière
        fond = y[z < z.min() + 0.01 * np.ptp(z)].mean()            # y moyen du bas de la coque
        place = (fond - bas) / (haut - bas) if abs(flancs) < 0.5 else float(flancs < 0)
        if place < 0.1 or place > 0.9:                             # flancs d'un seul côté, ou bas de la coque sur un bord : c'est une moitié
            plan = bas if place < 0.1 else haut
            reflet = F[:, ::-1] * [1, -1, 1] + [0, 2 * plan, 0]
            F = np.concatenate([F, reflet])
            self.remarques.append("Demi-coque dans le fichier : l'autre moitié est ajoutée par symétrie.")
        else:
            plan = (bas + haut) / 2
        self.F = F - [F[..., 0].min(), plan, F[..., 2].min()]      # z depuis le bas de la coque, en attendant la flottaison
        self.L, self.creux = np.ptp(self.F[..., 0]), self.F[..., 2].max()
        if not 0.1 < self.creux / self.L * 5 < 5:
            self.remarques.append("Proportions étranges pour une coque : vérifie l'unité, le sens de l'avant et que l'axe z du fichier monte.")

    def basculer(self, assiette):
        """La même coque, étrave levée de « assiette » degrés."""
        a, x, z, coque = radians(assiette), self.F[..., 0] - self.L / 2, self.F[..., 2], copy(self)
        F = np.stack([x * cos(a) - z * sin(a), self.F[..., 1], x * sin(a) + z * cos(a)], -1)
        coque.F = F - [F[..., 0].min(), 0, F[..., 2].min()]
        return coque

    def flotter(self, masse, gite=0.0, depart=None):
        """(facettes sous l'eau, z depuis l'eau ; intégrales ; hauteur de l'eau) pour cette masse (kg). gite en degrés, vers y positif."""
        a, V = radians(gite), masse / RHO_EAU
        F = self.F if not gite else np.stack([self.F[..., 0], self.F[..., 1] * cos(a) + self.F[..., 2] * sin(a), -self.F[..., 1] * sin(a) + self.F[..., 2] * cos(a)], -1)
        bas, haut = F[..., 2].min(), F[..., 2].max()
        F = F[F[..., 2].min(1) < haut]
        z = depart if depart is not None else bas + 0.35 * (haut - bas)
        for _ in range(40):                                        # Newton : la dérivée du volume est la surface de flottaison
            r = integrales(couper(F, 2, z)[0] - [0, 0, z])
            dz = (V - r["V"]) / r["Aw"]
            z = min(max(z + dz, bas + 0.02 * (haut - bas)), haut)
            if abs(dz) < 1e-5 * self.creux or z == haut:
                break
        if abs(dz) >= 1e-5 * self.creux:
            raise ValueError(f"la coque ne porte pas {masse:.0f} kg : elle serait entièrement sous l'eau, ou le fichier n'est pas une coque.")
        dessous = couper(F, 2, z)[0] - [0, 0, z]
        return dessous, integrales(dessous), z

    def sections(self, dessous, nx=121, nz=61):
        """x, aire, tirant d'eau et largeur à la flottaison de chaque section, puis z et demi-largeurs y[section, niveau] pour la théorie de Michell."""
        x0, x1 = dessous[..., 0].min(), dessous[..., 0].max()
        x, z = x0 + (x1 - x0) * np.linspace(0.001, 0.9995, nx), dessous[..., 2].min() * (1 - np.sin(np.linspace(0, np.pi / 2, nz)))
        aire, tirant, largeur, Y = np.zeros(nx), np.zeros(nx), np.zeros(nx), np.zeros((nx, nz))
        gauche, droite = dessous[..., 0].min(1), dessous[..., 0].max(1)
        for i, xi in enumerate(x):
            _, s = couper(dessous[(gauche < xi) & (droite >= xi)], 0, xi)
            if len(s):
                (y0, z0), (y1, z1) = s[:, 0, 1:].T, s[:, 1, 1:].T
                aire[i], tirant[i] = (np.abs(z1 - z0) * np.abs(y0 + y1) / 2).sum(), -min(z0.min(), z1.min())
                t = (z[:, None] - z0) / np.where(z1 == z0, 1, z1 - z0)
                y = np.where((t >= -1e-9) & (t <= 1 + 1e-9) & (z1 != z0), y0 + t * (y1 - y0), np.nan)
                presents = ~np.isnan(y).all(1)
                Y[i, presents] = (np.nanmax(y[presents], 1) - np.nanmin(y[presents], 1)) / 2
                largeur[i] = 2 * Y[i].max(initial=0, where=z > -0.02 * tirant[i] - 1e-9)
        return x, aire, tirant, largeur, z, Y

    def mesurer(self, masse, depart=None):
        """Toutes les dimensions de la carène pour cette masse (kg) portée par la coque."""
        dessous, r, eau = self.flotter(masse, depart=depart)
        ligne = dessous[dessous[..., 2] > -1e-6 * self.L]          # bord de la flottaison
        axe = (ligne[:, 1].max() + ligne[:, 1].min()) / 2          # son milieu : 0 pour une coque symétrique
        x, aire, tirant, largeur, z, Y = self.sections(dessous - [0, axe, 0])
        m = dict(eau=eau, volume=r["V"], T=-dessous[..., 2].min(), Lwl=np.ptp(ligne[:, 0]), x_avant=ligne[:, 0].max(), Bwl=largeur.max(), Aw=r["Aw"], x_carene=r["B"][0], z_B=r["B"][2], x_flottaison=r["xF"], I_L=r["I_L"],
                 S=r["S"] - r["tableau"], A_maitre=aire.max(), A_tableau=aire[0], I0=integrale_sections(x, tirant, np.clip(aire / np.maximum(largeur * tirant, 1e-9), 0, 1)), grille=(x, z, Y))
        ecart = np.sum((aire[1:] + aire[:-1]) / 2 * np.diff(x)) / r["V"] - 1
        alertes = []
        if r["desordre"] > 0.02:
            alertes.append(f"{100 * r['desordre']:.0f} % du fond regarde vers le haut : facettes mal orientées, peau intérieure ou forme en retour. Exporte la surface extérieure, toutes les normales du même côté.")
        if abs(axe) > 0.05 * m["Bwl"]:
            alertes.append(f"Coque dissymétrique : sa flottaison est décalée de {abs(axe):.2f} m sur un côté. Le VPP calcule et dessine une coque symétrique de mêmes largeurs.".replace(".", ",", 1))
        if abs(ecart) > 0.03:
            alertes.append(f"Les sections donnent {100 * ecart:+.0f} % de volume par rapport aux facettes : trou dans le fond, peau intérieure ou appendice dans le fichier.")
        return m, alertes

    def bras(self, masse, gites=(0, 5, 10, 15, 20, 25, 30, 35, 40, 50, 60)):
        """[(gîte, GZ)] pour un centre de gravité à la flottaison, dans l'axe. S'arrête quand le bord d'une coque sans pont passe sous l'eau."""
        _, _, eau = self.flotter(masse)
        courbe, z = [], eau
        for g in gites:
            try:
                _, r, z = self.flotter(masse, g, z)
            except ValueError:
                break
            if r["ouverture"] > 0.01:
                self.remarques.append(f"Courbe de redressement arrêtée à {courbe[-1][0]}° : au-delà, le bord du pont est sous l'eau et le fichier n'a pas de pont.")
                break
            courbe.append((g, r["B"][1] - eau * sin(radians(g))))
        return courbe

    def carene(self, m, y_axe=0.0):
        """Contours sous l'eau, pour la feuille « dessin » : flottaison, ligne de quille et maître-couple. m : résultat de « mesurer »."""
        x, z, Y = m["grille"]
        i, bas = int(np.argmax(np.trapezoid(Y, z, axis=1))), np.array([z[np.nonzero(l)[0][0]] if l.any() else 0.0 for l in Y])
        demi, maitre, pas = Y[:, -1], Y[i], slice(None, None, 3)
        tour = lambda pts: [tuple(round(float(v), 3) for v in p) for p in pts]
        return {("dessus", "carène"): tour([(a, y_axe + b, 0.0) for a, b in zip(x[pas], demi[pas])] + [(a, y_axe - b, 0.0) for a, b in zip(x[pas][::-1], demi[pas][::-1])]), ("côté", "carène"): tour([(x[0], 0.0, 0.0), *((a, 0.0, b) for a, b in zip(x[pas], bas[pas])), (x[-1], 0.0, 0.0)]),
                ("face", "carène"): tour([(0.0, y_axe + b, h) for b, h in zip(maitre[pas], z[pas])][::-1] + [(0.0, y_axe - b, h) for b, h in zip(maitre[pas], z[pas])])}

    def silhouettes(self, eau, y_axe=0.0, n=40):
        """Contours hors de l'eau pour la feuille « dessin » : côté, face et dessus. Mesurés sur des coupes : les sommets des facettes, placés au hasard, donneraient un bord ondulé."""
        F, serre = self.F - [0, 0, eau], lambda m: (1 - np.cos(np.linspace(0, np.pi, m))) / 2        # coupes serrées aux deux bouts, où la forme change vite
        dehors, demi_largeur = -couper(-F, 2, 0.0)[0], lambda s: np.ptp(s[..., 1]) / 2
        x, z = self.L * serre(n), F[..., 2].max() * serre(24)
        coupes = np.clip(x, 1e-3 * self.L, 0.999 * self.L)         # juste à l'intérieur : aux deux bouts, un plan ne coupe rien
        haut, large, face = mesurer_coupes(dehors, 0, coupes, lambda s: s[..., 2].max()), mesurer_coupes(dehors, 0, coupes, demi_largeur), mesurer_coupes(F, 2, np.minimum(z, 0.999 * z[-1]), demi_largeur)
        ok, okz = haut > 0, face > 0
        xs, hs, ls = x[ok], haut[ok], large[ok]
        cote = [(xs[0], 0.0, 0.0), *((a, 0.0, h) for a, h in zip(xs, hs)), (xs[-1], 0.0, 0.0)]
        if y_axe:                                                  # coque décalée de l'axe du bateau : le contour en fait le tour
            avant = [(0.0, y_axe + f, h) for f, h in zip(face[okz], z[okz])] + [(0.0, y_axe - f, h) for f, h in zip(face[okz][::-1], z[okz][::-1])]
            dessus = [(a, y_axe + l, 0.0) for a, l in zip(xs, ls)] + [(a, y_axe - l, 0.0) for a, l in zip(xs[::-1], ls[::-1])]
        else:
            avant = [(0.0, f, h) for f, h in zip(face[okz], z[okz])] + [(0.0, 0.0, z[-1])]
            dessus = [(xs[0], 0.0, 0.0), *((a, l, 0.0) for a, l in zip(xs, ls)), (xs[-1], 0.0, 0.0)]
        arrondi = lambda pts: [tuple(round(float(v), 3) for v in p) for p in pts]
        return {("côté", "coque"): arrondi(cote), ("face", "coque"): arrondi(avant), ("dessus", "coque"): arrondi(dessus)}


# ------------------------------------------------------------------------------------------------ de la 3D à la fiche
def volume_appendices(d):
    """Volume (m³) des appendices déjà décrits : profil NACA à 4 chiffres, d'aire 0,685 × épaisseur × corde ; bulbe, 0,5 × longueur × largeur × hauteur (ORC, § 4.2.6)."""
    V = 0.0
    for l in d["appendices"]:
        a, c, b, e = l["c_haut"], l["c_bas"], l["b"], l["epaisseur"]
        if l["role"] == "bulbe" and None not in (a, b, e):
            V += 0.5 * a * e * a * b
        elif None not in (a, c, b, e):
            V += 0.685 * e * b * (a * a + a * c + c * c) / 3
    return V


def monocoque_3d(coque, masse):
    """({grandeur : valeur} de la feuille « coque », lignes de « stabilite », dessin, alertes). masse : ce que la coque porte, appendices déduits (kg)."""
    m, alertes = coque.mesurer(masse)
    valeurs = dict(Lwl=m["Lwl"], Bwl=m["Bwl"], Tc=m["T"], volume=m["volume"], x_avant=m["x_avant"], LCB=m["x_avant"] - m["x_carene"], LCF=m["x_avant"] - m["x_flottaison"], Cp=m["volume"] / (m["A_maitre"] * m["Lwl"]),
                   Cm=m["A_maitre"] / (m["Bwl"] * m["T"]), Aw=m["Aw"], I_L=m["I_L"], S0=m["S"], A_tableau=m["A_tableau"], I0=m["I0"], z_ref=0.0)
    return valeurs, [dict(gite=float(g), GZ=GZ) for g, GZ in coque.bras(masse)], {**coque.silhouettes(m["eau"]), **coque.carene(m)}, alertes


def multicoque_3d(coque, masse, y_axe, parts=(0.1, 0.25, 0.4, 0.55, 0.7, 0.85, 1.0, 1.15), vitesses=range(2, 31, 2)):
    """({grandeur : valeur} de la feuille « coques », lignes de « charges », « vagues », dessin, alertes). masse : celle du bateau, que la coque sous le vent porte seule au plus (kg)."""
    charges, vagues, z, plein, demi = [], [], None, None, None
    for p in parts:
        try:
            m, alertes = coque.mesurer(p * masse, z)
        except ValueError:
            if p <= 1:
                raise
            break                                                  # la coque ne porte pas plus que le bateau : on s'en passe
        z = m["eau"]
        charges.append({**{k: float(m[k]) for k in ("T", "S", "A_maitre", "A_tableau", "x_carene", "I_L")}, "charge": p * masse})
        x, zs, Y = m["grille"]
        vagues.append([michell(x, zs, Y, v * NOEUD) for v in vitesses])
        if p == 1.0:
            plein, notes = m, alertes
        demi = m if p <= 0.55 else demi                            # à plat, chaque coque porte la moitié : c'est cette carène qu'on dessine
    V = 0.6 * (G * plein["Lwl"]) ** 0.5                            # effet de l'assiette : à une vitesse courante au près, coque sous le vent chargée à 85 % de la masse
    (R0, A0), (R1, A1), (R2, A2) = ((michell(*m["grille"], V), m["A_tableau"]) for a in (0.0, -0.5, 0.5) for m in [coque.basculer(a).mesurer(0.85 * masse)[0]])
    assiette = dict(k_vagues=100 * (R1 - R2) / R0, k_tableau=100 * (A2 - A1) / A0 if A0 > 0.02 * plein["A_maitre"] else 0.0)          # tableau sous l'eau de moins de 2 % du maître-couple : négligé
    return dict(L=plein["Lwl"], x_etrave=plein["x_avant"], z_portance=plein["z_B"], **assiette), charges, {"vitesses": [float(v) for v in vitesses], "R": vagues}, {**coque.silhouettes(demi["eau"], y_axe), **coque.carene(demi, y_axe)}, notes


def appendice_3d(F, role):
    """{grandeur : valeur} d'un appendice, mesuré sur neuf coupes horizontales. F : facettes orientées, sans la partie qui entre dans la coque."""
    P = F.reshape(-1, 3)
    (x0, y0, z0), (x1, y1, z1) = P.min(0), P.max(0)
    if role == "bulbe":
        return dict(x=x1, y=(y0 + y1) / 2, z=(z0 + z1) / 2, c_haut=x1 - x0, b=z1 - z0, epaisseur=(y1 - y0) / (x1 - x0))
    s, mesures = np.linspace(0.06, 0.94, 9) * (z1 - z0), []        # s : distance sous le haut
    for h in s:
        _, seg = couper(F, 2, z1 - h)
        x, y = seg[..., 0], seg[..., 1]
        mesures.append((np.ptp(x), x.max(), (y.max() + y.min()) / 2, np.ptp(y)) if len(seg) else (np.nan,) * 4)
    corde, avant, milieu, largeur = np.array(mesures).T
    if np.isnan(corde).any():
        raise ValueError("une coupe horizontale ne rencontre rien : l'axe z du fichier ne suit pas l'envergure.")
    droite = lambda v: np.polyfit(s, v, 1)                         # (pente, valeur en haut)
    (dc, c_haut), (dq, quart), (dy, y_haut) = droite(corde), droite(avant - corde / 4), droite(milieu)
    cant, ecart = atan(-dy), np.abs(corde - (c_haut + dc * s)).max() / corde.mean()
    r = dict(x=quart + c_haut / 4, y=y_haut, z=z1, cant=degrees(cant), c_haut=c_haut, c_bas=c_haut + dc * (z1 - z0), b=(z1 - z0) / cos(cant), fleche=degrees(atan(-dq * cos(cant))), epaisseur=float(np.mean(largeur * cos(cant) / corde)))
    return {k: float(v) for k, v in r.items()} | ({"alerte": f"Forme loin d'un trapèze : la corde s'en écarte de {100 * ecart:.0f} %."} if ecart > 0.1 else {})


def contour_appendice(F):
    """Pour vérifier un fichier : l'appendice vu de côté, et sa coupe à mi-hauteur. Même forme que Coque3D.silhouettes."""
    z0, z1 = F[..., 2].min(), F[..., 2].max()
    bords = [(s[..., 0].max(), s[..., 0].min(), h) for h in np.linspace(z0, z1, 27)[1:-1] if len(s := couper(F, 2, h)[1])]
    P = couper(F, 2, (z0 + z1) / 2)[1].reshape(-1, 3)
    x, n = np.linspace(P[:, 0].min(), P[:, 0].max(), 25), np.zeros(25)
    np.maximum.at(n, np.clip(np.round((P[:, 0] - x[0]) / (x[-1] - x[0]) * 24).astype(int), 0, 24), np.abs(P[:, 1] - (P[:, 1].min() + P[:, 1].max()) / 2))
    return {("côté", "coque"): [(a, 0.0, h) for a, _, h in bords] + [(b, 0.0, h) for _, b, h in bords[::-1]], ("dessus", "coque"): [(a, e, 0.0) for a, e in zip(x, n) if e > 0]}


def remplir_coque(d, coque, fichier):
    """(fiche d avec les dimensions de la coque 3D, [remarques]). La masse et le type du bateau doivent être donnés."""
    b, y = d["bateau"], (d["bateau"]["entraxe"] or coque.entraxe or 0.0) / 2
    propre = lambda valeurs: {k: arrondi(float(v)) for k, v in valeurs.items()}
    if b["type"] == "monocoque":
        portee = b["masse"] - RHO_EAU * volume_appendices(d)
        valeurs, courbe, dessin, alertes = monocoque_3d(coque, portee)
        source = f"calculé dans {fichier}, coque portant {portee:.0f} kg, sans assiette"
        f, change = "coque", {"stabilite": [{**propre(l), "source": source} for l in courbe]}
        texte = f"Coque mesurée dans **{fichier}** pour {portee:.0f} kg : la masse du bateau, moins ce que portent les appendices ({b['masse'] - portee:.0f} kg). La courbe de redressement est tracée pour un centre de gravité à la flottaison ; le VPP la corrige avec la hauteur donnée dans l'onglet Bateau."
    else:
        valeurs, charges, vagues, dessin, alertes = multicoque_3d(coque, b["masse"], y)
        source = f"calculé dans {fichier}, sans assiette"
        f, change = "coques", {"charges": [{**propre(l), "source": source} for l in charges], "vagues": {"vitesses": vagues["vitesses"], "R": [[arrondi(R) for R in r] for r in vagues["R"]]}}
        texte = f"Coque mesurée dans **{fichier}** pour {len(charges)} charges, de {charges[0]['charge']:.0f} à {charges[-1]['charge']:.0f} kg, avec sa résistance de vagues par la théorie de Michell de 2 à 30 nds."
        if coque.entraxe and not b["entraxe"]:
            change["bateau"] = {**b, "entraxe": arrondi(coque.entraxe)}
    sources = {**d["sources"], f: {**d["sources"][f], **dict.fromkeys(valeurs, source)}}
    return {**d, **change, f: {**d[f], **propre(valeurs)}, "sources": sources, "dessin": {**{k: v for k, v in d["dessin"].items() if k[1] not in ("coque", "carène")}, **dessin}}, [texte, *coque.remarques, *alertes]


def remplir_appendice(d, i, F, fichier, avec_place):
    """(fiche d avec les dimensions de l'appendice n° i, [remarques]). avec_place : l'origine du fichier est celle du bateau."""
    l = d["appendices"][i]
    r = appendice_3d(F, l["role"])
    alertes = [r.pop("alerte")] if "alerte" in r else []
    r = {k: arrondi(v) for k, v in r.items() if avec_place or k not in ("x", "y", "z", "cant")}
    lignes = [{**a, **r, "source": f"mesuré dans {fichier}"} if k == i else a for k, a in enumerate(d["appendices"])]
    return {**d, "appendices": lignes}, [f"« {l['nom']} » mesuré dans **{fichier}**, sur neuf coupes horizontales{', avec sa place' if avec_place else ' ; sa place reste à donner'}. L'effet miroir et le profil restent à remplir.", *alertes]
