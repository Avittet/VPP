# -*- coding: utf-8 -*-
"""3D : dimensions exactes d'une coque de Wigley, appendice en trapèze, bulbe."""
import struct
from math import atan, degrees, pi, sin, radians

import numpy as np
import pytest

from vpp.coques import VAGUES_MICHELL
from vpp.hydrostatique import Coque3D, appendice_3d, deviner, lire_stl, monocoque_3d, multicoque_3d, orienter
from vpp.reperes import G, NOEUD, RHO_EAU

L, B, T = 14.0, 1.4, 0.7


def nappe(P):
    """Grille de points (n, m, 3) -> facettes."""
    a, b, c, d = P[:-1, :-1], P[1:, :-1], P[1:, 1:], P[:-1, 1:]
    return np.concatenate([np.stack([a, b, c], -2).reshape(-1, 3, 3), np.stack([a, c, d], -2).reshape(-1, 3, 3)])


def demi_wigley(nx=140, nz=50, franc_bord=0.6):
    """Moitié y ≥ 0 d'une coque de Wigley, prolongée au-dessus de l'eau par des murailles verticales ; x de 0 à L."""
    x, z = np.linspace(-L / 2, L / 2, nx), np.concatenate([-T * np.cos(np.linspace(0, pi / 2, nz)), np.linspace(0, franc_bord, 6)[1:]])
    y = B / 2 * (1 - (2 * x[:, None] / L) ** 2) * (1 - (np.minimum(z, 0) / T) ** 2)
    return nappe(np.stack(np.broadcast_arrays(x[:, None] + L / 2, y, z), -1))


def stl(F, texte=False):
    if texte:
        return ("solid essai\n" + "".join("facet normal 0 0 0\nouter loop\n" + "".join(f"vertex {x:.6e} {y:.6e} {z:.6e}\n" for x, y, z in t) + "endloop\nendfacet\n" for t in F) + "endsolid\n").encode()
    return b"\0" * 80 + struct.pack("<I", len(F)) + b"".join(struct.pack("<12fH", 0, 0, 0, *t.ravel(), 0) for t in F)


WIGLEY = 4 / 9 * L * B * T                              # volume exact


@pytest.mark.parametrize("texte, unite, avant", [(False, "m", "+x"), (True, "mm", "−x"), (False, "mm", "+y")])
def test_fichier_unite_et_sens(texte, unite, avant):
    """Le même fichier en m ou en mm, étrave vers +x, −x ou +y : mêmes dimensions. L'unité est devinée."""
    F = demi_wigley(60, 24)
    if avant == "−x":
        F = F * [-1, -1, 1]
    elif avant == "+y":
        F = np.stack([-F[..., 1], F[..., 0], F[..., 2]], -1)
    lu = lire_stl(stl(F / (0.001 if unite == "mm" else 1), texte))
    assert deviner(lu)[0] == unite and deviner(lu)[1][1] == avant[1]
    m, alertes = Coque3D(orienter(lu, unite, avant)).mesurer(RHO_EAU * WIGLEY)
    assert not alertes and (m["Lwl"], m["T"], m["Bwl"]) == pytest.approx((L, T, B), rel=5e-3)


def test_wigley_contre_les_formules_exactes():
    """Volume 4/9·L·B·T ; surface de flottaison 2/3·L·B ; maître-couple 2/3·B·T ; centre de carène au milieu, à 3/8 du tirant d'eau."""
    coque = Coque3D(demi_wigley())
    v, courbe, dessin, alertes = monocoque_3d(coque, RHO_EAU * WIGLEY)
    assert not alertes and "symétrie" in coque.remarques[0]
    assert (v["volume"], v["Lwl"], v["Bwl"], v["Tc"], v["Aw"]) == pytest.approx((WIGLEY, L, B, T, 2 / 3 * L * B), rel=2e-3)
    assert (v["Cp"], v["Cm"], v["LCB"], v["LCF"]) == pytest.approx((2 / 3, 2 / 3, L / 2, L / 2), rel=3e-3)
    assert coque.mesurer(RHO_EAU * WIGLEY)[0]["z_B"] == pytest.approx(-3 / 8 * T, rel=3e-3) and v["A_tableau"] < 0.01 * B * T
    # petites gîtes : GZ = (rayon métacentrique + z du centre de carène) · sin(gîte), avec I = ∫ 2/3·y³ dx = L·B³/12 · 16/35
    BM = L * B**3 / 12 * 16 / 35 / WIGLEY
    assert dict((l["gite"], l["GZ"]) for l in courbe)[5.0] == pytest.approx((BM - 3 / 8 * T) * sin(radians(5)), abs=0.004)
    assert dessin["côté", "coque"][1][2] == pytest.approx(0.6, abs=0.02)


def test_contours_sans_ondulation():
    """Facettes grossières et irrégulières : le pont, le bord et le flanc dessinés sont ceux de la coque, sans dentelure."""
    z = np.concatenate([np.linspace(-T, 0, 7), np.linspace(0, 0.6, 6)[1:]])
    u = np.linspace(-1, 1, 30)[:, None] + np.pad(np.random.default_rng(1).uniform(-0.03, 0.03, (28, len(z))), ((1, 1), (0, 0)))
    y = B / 2 * (1 - u**2) * (1 - (np.minimum(z, 0) / T) ** 2)
    C = {k: np.array(v) for k, v in Coque3D(nappe(np.stack(np.broadcast_arrays(L / 2 * (1 + u), y, z), -1))).silhouettes(T).items()}
    x, bord = C["dessus", "coque"][1:-1, :2].T
    assert len(x) == 40 and bord == pytest.approx(B / 2 * (1 - (2 * x / L - 1) ** 2), abs=0.005 * B)
    assert C["côté", "coque"][1:-1, 2] == pytest.approx(0.6, abs=1e-3) and C["face", "coque"][:-1, 1] == pytest.approx(B / 2, abs=0.005 * B)


def test_coque_dissymetrique():
    """Une carène poussée de 0,2 m sur un côté, sous un pont centré : signalée, avec les mêmes largeurs."""
    F = demi_wigley(60, 24)
    F = np.concatenate([F, F[:, ::-1] * [1, -1, 1]])
    pousse = lambda F: F + np.stack([0 * F[..., 2], 0.2 * np.clip(1 - F[..., 2] / 0.6, 0, 1), 0 * F[..., 2]], -1)
    (m0, a0), (m1, a1) = (Coque3D(f).mesurer(RHO_EAU * WIGLEY) for f in (F, pousse(F)))
    assert not a0 and len(a1) == 1 and "dissymétrique" in a1[0] and m1["Bwl"] == pytest.approx(m0["Bwl"], rel=5e-3)


def test_surface_mouillee():
    """Contre l'intégrale numérique de √(1 + y_x² + y_z²)."""
    x, z = (np.linspace(a, b, n) for a, b, n in ((-L / 2, L / 2, 801), (-T, 0, 801)))
    yx, yz = -4 * B * x[:, None] / L**2 * (1 - (z / T) ** 2), -B * z / T**2 * (1 - (2 * x[:, None] / L) ** 2)
    f = np.sqrt(1 + yx**2 + yz**2)
    S = 2 * ((f[1:, 1:] + f[:-1, 1:] + f[1:, :-1] + f[:-1, :-1]) / 4).sum() * (x[1] - x[0]) * (z[1] - z[0])
    assert Coque3D(demi_wigley()).mesurer(RHO_EAU * WIGLEY)[0]["S"] == pytest.approx(S, rel=2e-3)


def test_catamaran():
    """Deux coques dans le fichier : une seule est mesurée ; ses vagues sont celles de la formule de Michell pour la même coque de Wigley."""
    demi = demi_wigley()
    une = np.concatenate([demi, demi[:, ::-1] * [1, -1, 1]])
    coque = Coque3D(np.concatenate([une + [0, 3, 0], une - [0, 3, 0]]))
    assert coque.entraxe == pytest.approx(6.0) and "Deux coques" in coque.remarques[0]
    c, charges, vagues, dessin, alertes = multicoque_3d(coque, RHO_EAU * WIGLEY, 3.0)
    assert not alertes and c["L"] == pytest.approx(L, rel=2e-3) and [l["charge"] for l in charges] == sorted(l["charge"] for l in charges)
    plein = charges[6]
    assert (plein["T"], plein["A_maitre"], plein["x_carene"]) == pytest.approx((T, 2 / 3 * B * T, L / 2), rel=3e-3)
    for v, R in zip(vagues["vitesses"], vagues["R"][6]):
        if v >= 8:
            assert R == pytest.approx(VAGUES_MICHELL(V=v * NOEUD, Lwl=L, Bwl=B, Tc=T, g=G, rho=RHO_EAU)["R"], rel=0.02), v
    assert min(y for _, y, _ in dessin["face", "coque"]) > 2


def test_defauts_signales():
    """Trou dans le fond, facettes à l'envers : le fichier est mesuré, avec une alerte."""
    F = demi_wigley(80, 30)
    trou = F[~((F[..., 2].mean(1) < -0.85 * T) & (abs(F[..., 0].mean(1) - L / 2) < 3))]
    assert "trou dans le fond" in Coque3D(np.concatenate([trou, trou[:, ::-1] * [1, -1, 1]])).mesurer(RHO_EAU * WIGLEY)[1][0]
    F[::7] = F[::7, ::-1]
    assert "mal orientées" in Coque3D(F).mesurer(RHO_EAU * WIGLEY)[1][0]
    with pytest.raises(ValueError, match="ne porte pas"):
        Coque3D(demi_wigley(60, 24)).mesurer(1e6)
    with pytest.raises(ValueError, match="STL"):
        lire_stl(b"bonjour" * 20)


@pytest.mark.parametrize("cant", [0.0, 15.0])
def test_appendice(cant):
    """Trapèze d'épaisseur constante en proportion : cordes 1,0 et 0,6 m, envergure 1,8 m, bord d'attaque reculé de 0,3 m en bas."""
    c0, c1, b, recul, ep = 1.0, 0.6, 1.8, 0.3, 0.12
    s, t = np.linspace(0, b, 13), np.linspace(0, 2 * pi, 121)
    corde = (c0 + (c1 - c0) * s / b)[:, None]
    x, y = -recul * (s / b)[:, None] - corde * (1 - np.cos(t)) / 2, ep / 2 * corde * np.sin(t)
    a = radians(cant)
    P = np.stack([x + 6.0, y * np.cos(a) - s[:, None] * np.sin(a), -s[:, None] * np.cos(a) - y * np.sin(a) - 0.4], -1)
    r = appendice_3d(nappe(P), "quille")
    fleche = degrees(atan((recul + 0.25 * c1 - 0.25 * c0) / b))
    assert (r["c_haut"], r["c_bas"], r["b"], r["epaisseur"]) == pytest.approx((c0, c1, b, ep), rel=0.02)
    assert (r["cant"], r["fleche"], r["x"], r["z"]) == pytest.approx((cant, fleche, 6.0, -0.4), abs=0.3 if cant else 0.02) and "alerte" not in r


def test_bulbe():
    t, p = np.linspace(0, pi, 41), np.linspace(0, 2 * pi, 41)
    P = np.stack(np.broadcast_arrays(np.cos(t)[:, None], 0.18 * np.sin(t)[:, None] * np.cos(p), -2.0 + 0.15 * np.sin(t)[:, None] * np.sin(p)), -1)
    r = appendice_3d(nappe(P), "bulbe")
    assert (r["c_haut"], r["b"], r["epaisseur"], r["x"], r["z"]) == pytest.approx((2.0, 0.30, 0.18, 1.0, -2.0), rel=0.01)


def coin(cote=1):
    """Demi-coque à fond plat et muraille verticale : largeur nulle à l'étrave, 1,2 m au tableau ; 12 m de long. cote : -1 pour l'autre moitié."""
    x, z = np.linspace(0, 12.0, 61), np.linspace(-0.5, 1.0, 40)
    demi = 0.6 * (1 - x / 12)[:, None] * np.ones_like(z)
    fond = np.stack(np.broadcast_arrays(x[:, None], demi[:, :1] * np.linspace(0, 1, 9), -0.5), -1)
    F = np.concatenate([nappe(np.stack(np.broadcast_arrays(x[:, None], demi, z), -1)), nappe(fond)])
    return F if cote == 1 else F[:, ::-1] * [1, -1, 1]


@pytest.mark.parametrize("F", [coin(), coin(-1), coin()[:, ::-1], np.concatenate([coin(), coin(-1)])], ids=["moitié bâbord", "moitié tribord", "normales retournées", "entière"])
def test_coque_a_fond_plat(F):
    """Un fond plat n'a pas de point le plus bas : la moitié se reconnaît à ses flancs, tous du même côté. Volume et tableau exacts."""
    coque = Coque3D(F)
    m, alertes = coque.mesurer(RHO_EAU * 12 * 0.6 * 0.4)
    assert (m["T"], m["Bwl"], m["A_tableau"]) == pytest.approx((0.4, 1.2, 0.48), rel=5e-3) and not alertes and len(coque.remarques) == (0 if len(F) > len(coin()) else 1)


def test_effet_de_l_assiette_sur_une_coque_de_multicoque():
    """Wigley, la même d'avant en arrière : piquer ou cabrer change autant ses vagues, donc rien à petite assiette, et elle n'a pas de tableau. Coque en coin : le tableau sort de l'eau de tan(1°) × sa distance au centre de flottaison, L/3."""
    v = multicoque_3d(Coque3D(demi_wigley(60, 24, 1.2)), RHO_EAU * WIGLEY, 3.0)[0]
    assert abs(v["k_vagues"]) < 1 and v["k_tableau"] == 0
    v = multicoque_3d(Coque3D(coin()), RHO_EAU * 12 * 0.6 * 0.5, 3.0)[0]
    assert v["k_tableau"] == pytest.approx(100 * np.tan(radians(1)) * 12 / 3 / (0.85 * 0.5), rel=0.03)
