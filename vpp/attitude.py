# -*- coding: utf-8 -*-
"""Le bateau dessiné à son attitude : gîte, assiette, dérive, et partie de chaque coque sous l'eau.

La fiche garde trois contours de la coque, pas sa 3D. D'une section à l'autre, on suppose la forme du maître-couple, à la largeur et au creux de sa place : le dessin est approché, le calcul du VPP n'en dépend pas.
Le bateau descend jusqu'à ce que son volume sous l'eau, comparé à celui du bateau à plat, soit la part du poids que portent ses coques.
"""
from math import pi
from typing import NamedTuple

import numpy as np

from .reperes import Repere, repere_bateau

SOUS = 1 - np.sin(np.linspace(0, pi / 2, 15))                                                # profondeur des points d'une section, de la quille (1) à l'eau (0)


class Coque(NamedTuple):
    nom: str
    sections: np.ndarray           # (sections, points, 3) ; contour fermé de chacune, de l'arrière à l'avant
    flottaison: np.ndarray         # (points, 3) ; bateau à plat
    dessinee: bool                 # False : la fiche n'en connaît que la partie sous l'eau


class Pose(NamedTuple):
    repere: Repere                 # du bateau aux axes de son cap : gîte, assiette, hauteur
    route: Repere                  # du bateau aux axes de la route : la même chose, et la dérive
    derive: float                  # rad
    enfoncement: float             # m, vers le bas
    rappel: float                  # place de l'équipage : 1 au rappel maximal
    coques: list                   # dans le repère du bateau ; vide s'il manque une dimension


def _bords(points, i, k, ou):
    """(mini, maxi) de la coordonnée k d'un contour fermé là où sa coordonnée i vaut chacune des valeurs « ou » ; nan en dehors."""
    a = np.array(points, float)[:, (i, k)]
    b, u = np.roll(a, -1, axis=0), np.asarray(ou, float)[:, None]
    pas = np.where(a[:, 0] == b[:, 0], 1.0, b[:, 0] - a[:, 0])
    v = np.where((np.minimum(a[:, 0], b[:, 0]) <= u) & (u <= np.maximum(a[:, 0], b[:, 0])), a[:, 1] + (u - a[:, 0]) / pas * (b[:, 1] - a[:, 1]), np.nan)
    vide = np.isnan(v).all(1)
    v[vide] = 0.0
    return np.where(vide, np.nan, np.nanmin(v, 1)), np.where(vide, np.nan, np.nanmax(v, 1))


def coque_approchee(nom, y_axe, dessin, dim, forme_type, n=61):
    """Coque de la fiche, section par section. dim : x arrière, x avant, tirant d'eau et largeur de sa partie sous l'eau ; forme_type : (demi-largeur, creux, maître-couple) si la fiche n'a pas de contours tirés d'une 3D."""
    x0, x1, T, B = dim
    cote, pont, face = (dessin.get((v, "coque")) for v in ("côté", "dessus", "face"))
    moitie = lambda points, i, ou: (lambda b: b[1] if min(p[1] for p in points) > -1e-6 and min(abs(p[1]) for p in points) < 0.01 else (b[1] - b[0]) / 2)(_bords(points, i, 1, ou))          # demi-coque ou coque entière
    xs = [x0, x1, *(p[0] for p in cote or ())]
    x = min(xs) + np.ptp(xs) * (1 - np.cos(np.linspace(0, pi, n))) / 2
    if ("côté", "carène") in dessin and ("dessus", "carène") in dessin and ("face", "carène") in dessin:
        creux, demi = -_bords(dessin["côté", "carène"], 0, 2, x)[0], moitie(dessin["dessus", "carène"], 0, x)
        maitre = dessin["face", "carène"]
        fond = min(p[2] for p in maitre)
        section = np.nan_to_num(moitie(maitre, 2, 0.999 * fond * SOUS))
        section = section / section[-1]
    else:
        t = np.clip((x - x0) / (x1 - x0), 0, 1)
        largeur, profil, couple = forme_type
        dedans = (x >= x0) & (x <= x1)
        demi, creux, section = np.where(dedans, B / 2 * largeur(t), 0.0), np.where(dedans, T * profil(t), 0.0), couple(SOUS)
    demi, creux = np.nan_to_num(demi), np.maximum(np.nan_to_num(creux), 0.0)
    bas, haut = _bords(cote, 0, 2, x) if cote else (np.zeros(n), np.full(n, 0.6 * B))        # sans contour au-dessus de l'eau : murailles verticales
    bas, haut = np.where(creux > 1e-3, 0.0, np.nan_to_num(bas)), np.nan_to_num(haut)         # une voûte ou un élancement commence au-dessus de l'eau
    livet = np.maximum(np.nan_to_num(moitie(pont, 0, x)), 0.0) if pont else demi
    muraille, evase, rentre = np.array([1.0]), np.array([1.0]), np.array([1.0])             # points de la muraille : hauteur, de l'eau (0) au pont (1) ; évasement, de la largeur à l'eau (0) à la plus grande (1) ; part de la largeur à l'eau s'ils sont plus étroits
    if face:                                                                                 # moitié de la coque vue de face, de l'eau au pont
        axe = 0.0 if min(abs(p[1]) for p in face) < 0.25 * max(p[1] for p in face) or min(p[1] for p in face) == 0 else (min(p[1] for p in face) + max(p[1] for p in face)) / 2
        demie = sorted(((p[2], p[1] - axe) for p in face if p[1] >= axe - 1e-9), key=lambda p: p[0])
        h, l = np.array(demie).T
        muraille, rentre = h[1:] / h[-1], np.minimum(l[1:] / l[0], 1.0)
        evase = np.maximum(l[1:] - l[0], 0) / (l.max() - l[0]) if l.max() > 1.03 * l[0] else (rentre > 0.97) * 1.0
        milieu, large = (demi / demi.max())[:, None], np.arange(len(evase)) <= l[1:].argmax()  # 1 au maître-couple, 0 à l'étrave : les sections y sont en V, à flancs droits jusqu'au plus large
        evase = np.where(large, milieu * evase + (1 - milieu) * h[1:] / h[1:][l[1:].argmax()], evase)
    y = np.concatenate([demi[:, None] * section, demi[:, None] * rentre + (livet - demi)[:, None] * evase], 1)
    z = np.concatenate([-creux[:, None] * SOUS + bas[:, None], bas[:, None] + (haut - bas)[:, None] * muraille], 1)
    une = np.stack(np.broadcast_arrays(x[:, None], y_axe + y, z), -1)
    autre = np.stack(np.broadcast_arrays(x[:, None], y_axe - y, z), -1)[:, ::-1]
    mouille = creux > 1e-3
    ligne = np.concatenate([np.stack([x, y_axe + demi, 0 * x], 1)[mouille], np.stack([x, y_axe - demi, 0 * x], 1)[mouille][::-1]])
    return Coque(nom, np.concatenate([une, autre], 1), ligne, bool(cote))


def placer(repere, P):
    """Points (..., 3) du bateau, dans les axes du repère."""
    return np.asarray(P, float) @ np.array(repere.R, float).T + np.array(repere.origine, float)


def volume_immerge(P):
    """Volume (m³) sous z = 0 d'une coque déjà placée : aire sous l'eau de chaque section, par la formule de Green, puis somme le long de la coque."""
    y, z = P[..., 1], P[..., 2]
    y1, z1 = np.roll(y, -1, 1), np.roll(z, -1, 1)
    bas, haut = np.minimum(z, z1), np.maximum(z, z1)
    moyenne = np.where(haut <= 0, (z + z1) / 2, np.where(bas >= 0, 0.0, -bas * bas / 2 / np.maximum(haut - bas, 1e-12)))          # moyenne de min(z, 0) le long de chaque côté
    return float(np.trapezoid(np.abs((moyenne * (y1 - y)).sum(1)), P[..., 0].mean(1)))


def poser(coques, pivot, etat=None, portee=1.0):
    """Pose du bateau. pivot : point qui ne bouge pas quand il gîte ou change d'assiette ; etat : celui de l'équilibre ; None : bateau à plat ; portee : part du poids que portent les coques."""
    if etat is None:
        return Pose(repere_bateau(pivot=pivot), repere_bateau(pivot=pivot), 0.0, 0.0, 1.0, coques)
    angles, h = (etat.gite, etat.assiette), 0.0
    if coques and not etat.vol:
        voulu, places = portee * sum(volume_immerge(c.sections) for c in coques), [placer(repere_bateau(0.0, *angles, 0.0, pivot), c.sections) for c in coques]
        bas, haut = -3.0, 3.0
        for _ in range(40):
            h = (bas + haut) / 2
            bas, haut = (h, haut) if sum(volume_immerge(P - [0, 0, h]) for P in places) < voulu else (bas, h)
    return Pose(*(repere_bateau(lacet, *angles, h - etat.altitude, pivot) for lacet in (0.0, etat.derive)), etat.derive, h, etat.rappel, coques)


def _par_section(P, k):
    """(points du côté le plus haut, points du côté le plus bas) selon la coordonnée k, une paire par section."""
    s = np.arange(len(P))
    return P[s, P[..., k].argmax(1)], P[s, P[..., k].argmin(1)]


def _sous_l_eau(P):
    """Les mêmes sections, coupées à z = 0 : chaque point au-dessus de l'eau est ramené là où son côté la traverse. Seulement celles qui touchent l'eau."""
    P = P[P[..., 2].min(1) < -1e-4]
    if not len(P):
        return P
    a, b = P, np.roll(P, -1, axis=1)
    traverse = (a[..., 2] < 0) != (b[..., 2] < 0)
    t = np.where(traverse, a[..., 2] / np.where(traverse, a[..., 2] - b[..., 2], 1), 0)[..., None]
    croise = a + t * (b - a)
    ancre = np.take_along_axis(P, P[..., 2].argmin(1)[:, None, None].repeat(3, 2), 1)         # le point le plus bas de la section, toujours sous l'eau
    return np.concatenate([np.where(a[..., 2:] < 0, a, ancre), np.where(traverse[..., None], croise, ancre)], 1)


def silhouettes(P, vue):
    """(contour de la coque, contour de sa partie sous l'eau ou []) vus de côté, de l'avant ou de dessus. P : sections placées ; points à trois coordonnées."""
    def contour(Q):
        if not len(Q):
            return []
        if vue != "face":
            haut, bas = _par_section(Q, 2 if vue == "côté" else 1)
            return [*map(tuple, haut), *map(tuple, bas[::-1])]
        a, b = Q.reshape(-1, 3), np.roll(Q, -1, axis=1).reshape(-1, 3)                       # de l'avant : à chaque hauteur, le point le plus à gauche et le plus à droite de toutes les sections
        niveaux = np.linspace(a[:, 2].min(), a[:, 2].max(), 61)[1:-1]
        if (fond := a[:, 2].min()) < -1e-4:                                                  # la surface de l'eau en fait partie, et le bas d'une coque qui l'effleure aussi
            niveaux = np.unique([*niveaux, 0.98 * fond, 0.5 * fond, 0.0])
        bords = [(y.min(), y.max(), h) for h in niveaux if len(y := (lambda k: a[k, 1] + (h - a[k, 2]) / (b[k, 2] - a[k, 2]) * (b[k, 1] - a[k, 1]))((a[:, 2] < h) != (b[:, 2] < h)))]
        return [(0.0, d, h) for _, d, h in bords] + [(0.0, g, h) for g, _, h in bords[::-1]]
    dehors = contour(P)
    if vue == "côté" and dehors:                                                             # la partie sous l'eau s'arrête à la surface
        haut, bas = _par_section(P, 2)
        k = bas[:, 2] < -1e-4
        return dehors, [(x, 0.0, min(z, 0.0)) for x, _, z in haut[k]] + [tuple(p) for p in bas[k][::-1]] if k.any() else []
    if vue == "face":
        return dehors, [(0.0, y, h) for _, y, h in dehors if h <= 0]
    return dehors, contour(_sous_l_eau(P))
