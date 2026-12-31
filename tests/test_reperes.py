# -*- coding: utf-8 -*-
"""Contrôle 1 : sens des angles, passage d'un repère à l'autre, transport des moments."""
from math import atan2, cos, hypot, radians, sin

import numpy as np
import pytest

from vpp.appendices import Appendice
from vpp.equilibre import Etat
from vpp.reperes import DEG, RHO_EAU, Repere, Torseur, repere_bateau, rotation, somme, torseur_dans_route
from vpp.vent import vent_apparent

BAS, AVANT = (0.0, 0.0, -1.0), (1.0, 0.0, 0.0)


def test_sens_des_angles():
    """Cant : le bas part vers le vent (-y). Rake : le bas part vers l'avant (+x). Lacet : l'avant part vers le vent (-y)."""
    x, y, z = Repere(R=rotation(cant=0.2)).vecteur(BAS)
    assert y < 0 and abs(x) < 1e-12
    x, y, z = Repere(R=rotation(rake=0.2)).vecteur(BAS)
    assert x > 0 and abs(y) < 1e-12
    x, y, z = Repere(R=rotation(lacet=0.2)).vecteur(AVANT)
    assert y < 0 and abs(z) < 1e-12


def test_gite_et_assiette_du_bateau():
    """Une gîte sous le vent envoie la tête de mât vers +y ; une assiette positive monte l'étrave ; la dérive tourne l'axe vers le vent."""
    assert repere_bateau(gite=0.3).point((0, 0, 10))[1] > 0
    assert repere_bateau(assiette=0.05).point((10, 0, 0))[2] > 0
    assert repere_bateau(derive=0.1).vecteur(AVANT)[1] < 0
    assert repere_bateau(enfoncement=0.2).point((0, 0, 0))[2] == pytest.approx(-0.2)


def test_rotation_identique_au_produit_de_trois_rotations():
    c, r, l = 0.31, -0.12, 0.27
    Rx = np.array([[1, 0, 0], [0, cos(-c), -sin(-c)], [0, sin(-c), cos(-c)]])
    Ry = np.array([[cos(-r), 0, sin(-r)], [0, 1, 0], [-sin(-r), 0, cos(-r)]])
    Rz = np.array([[cos(-l), -sin(-l), 0], [sin(-l), cos(-l), 0], [0, 0, 1]])
    assert np.allclose(rotation(c, r, l), Rz @ Ry @ Rx, atol=1e-14)
    assert Repere(R=rotation(c, r, l)).angles() == pytest.approx((c, r, l))


def test_cant_et_gite_s_ajoutent():
    """Un appendice canté de 20° sur un bateau gîté de 8° est exactement un appendice canté de 28°."""
    a = repere_bateau(gite=8 * DEG).placer((0, 0, 0), cant=20 * DEG)
    b = Repere(R=rotation(cant=28 * DEG))
    assert np.allclose(a.R, b.R, atol=1e-14)


def test_pivot_immobile():
    pivot = (0.0, 3.0, 0.0)
    assert repere_bateau(gite=0.2, assiette=0.05, pivot=pivot).point(pivot) == pytest.approx(pivot)


def test_aller_retour():
    r = repere_bateau(0.1, 0.3, 0.05, 0.1).placer((7, 3, -0.8), 0.4, 0.1, 0.05)
    v = (1.0, -2.0, 3.0)
    assert r.vecteur_local(r.vecteur(v)) == pytest.approx(v)


def test_varignon_a_la_main():
    """100 N vers le vent à 7 m de O et 2 m sous l'eau : Mx = -z.Fy... calculé à la main."""
    t = Torseur(Fy=-100.0, x=7.0, y=3.0, z=-2.0).en()
    assert (t.Mx, t.My, t.Mz) == pytest.approx((-200.0, 0.0, -700.0))


def test_varignon_egal_au_produit_vectoriel():
    F, M, P, Q = np.array([3.0, -5, 2]), np.array([1.0, 4, -2]), np.array([7.0, 3, -1]), np.array([1.0, 1, 2])
    assert np.allclose(Torseur(*F, *M, *P).en(*Q)[3:6], M + np.cross(P - Q, F))


def test_meme_bilan_dans_deux_reperes():
    """Additionner dans les axes de l'appendice puis tourner, ou tourner puis additionner : même torseur."""
    r = repere_bateau(0.09, 0.25, 0.02, 0.1).placer((7.0, 3.0, -0.8), 0.3, 0.05, 0.02)
    forces = [((10.0, -300.0, 0.0), (-0.2, 0.0, -1.1)), ((-40.0, 20.0, 5.0), (-0.3, 0.0, -0.4))]
    direct = somme([torseur_dans_route(r, F, point=p) for F, p in forces], *r.origine)
    local = somme([Torseur(*F, x=p[0], y=p[1], z=p[2]) for F, p in forces])
    tourne = torseur_dans_route(r, local[:3], local[3:6])
    assert np.allclose(direct, tourne, atol=1e-9)


def appendice(cant=0.0, rake=0.0, calage=0.0, **dimensions):
    return Appendice("foil", ((7.0, 0.0, -0.8), cant, rake, calage), "foil", c_haut=0.5, c_bas=0.5, b=2.0, CD0=0.008, **dimensions)


def effort(a, derive=0.0, gite=0.0, assiette=0.0, V=6.0):
    """Torseur et détails ; incidence rendue en radians."""
    ((_, (t,), d),) = a.efforts(Etat(vitesse=V, derive=derive, gite=gite), repere_bateau(derive, gite, assiette))
    return t, dict(d, incidence=d["incidence"] * DEG)


def test_derive_verticale_pousse_vers_le_vent():
    t, d = effort(appendice(), derive=4 * DEG)
    assert d["incidence"] == pytest.approx(4 * DEG)
    assert t.Fy == pytest.approx(-d["portance"]) and t.Fx == pytest.approx(-d["trainee"]) and abs(t.Fz) < 1e-9


def test_foil_horizontal_souleve():
    """Cant de 90° : le bas du foil est au vent, la portance va vers le haut ; assiette ou calage positif l'augmentent."""
    for reglage in (dict(a=appendice(cant=90 * DEG), assiette=3 * DEG), dict(a=appendice(cant=90 * DEG, calage=3 * DEG))):
        t, d = effort(**reglage)
        assert d["incidence"] == pytest.approx(3 * DEG) and t.Fz == pytest.approx(d["portance"]) and abs(t.Fy) < 1e-9


def test_foil_horizontal_cote_sous_le_vent():
    """Même foil, bout sous le vent (cant de -90°) : calage, CL0 et portance restent comptés positifs vers le haut."""
    t, d = effort(appendice(cant=-90 * DEG, calage=3 * DEG))
    assert d["incidence"] == pytest.approx(3 * DEG) and t.Fz == pytest.approx(d["portance"]) and t.Fz > 0
    assert effort(appendice(cant=-90 * DEG, CL0=0.3))[0].Fz > 0 > effort(appendice(cant=-90 * DEG, CL0=-0.3))[0].Fz


def test_foils_en_v():
    """Foil sous le vent dont le bout remonte vers l'extérieur : la dérive du bateau le charge vers le haut.
    S'il descend vers l'extérieur, elle le décharge."""
    monte, _ = effort(appendice(cant=-130 * DEG), derive=4 * DEG)
    descend, _ = effort(appendice(cant=-50 * DEG), derive=4 * DEG)
    assert monte.Fz > 0 > descend.Fz


def test_formules_aux_petits_angles():
    """incidence = derive.cos(cant + gite) + assiette.sin(cant + gite) + calage, et projection de la portance."""
    cant, gite, derive, assiette, calage = (radians(v) for v in (20, 8, 3, 1, 0.5))
    t, d = effort(appendice(cant=cant, calage=calage), derive=derive, gite=gite, assiette=assiette)
    attendu = derive * cos(cant + gite) + assiette * sin(cant + gite) + calage
    assert d["incidence"] == pytest.approx(attendu, rel=0.01)
    assert t.Fy == pytest.approx(-d["portance"] * cos(cant + gite), rel=0.02)
    assert t.Fz == pytest.approx(d["portance"] * sin(cant + gite), rel=0.02)


def test_force_dans_le_plan_perpendiculaire_a_l_envergure():
    a = appendice(cant=0.4, rake=0.1, calage=0.05)
    e = Etat(vitesse=6.0, derive=0.07, gite=0.2)
    b = repere_bateau(0.07, 0.2, 0.02)
    ((_, (t,), d),) = a.efforts(e, b)
    envergure = a.repere(e, b).vecteur((0, 0, 1))
    assert np.dot(t[:3], envergure) == pytest.approx(0.0, abs=1e-6)
    ux = envergure[0]
    qs = 0.5 * RHO_EAU * 36.0 * (1 - ux**2) * a.geometrie["S"]
    assert np.linalg.norm(t[:3]) == pytest.approx(qs * np.hypot(d["CL"], d["CD"]))


def test_formule_egale_a_la_projection():
    """Les formules de VENT_APPARENT donnent la même chose que le vecteur vent projeté dans le repère du bateau, dérive et gîte comprises."""
    e = Etat(vitesse=4.0, derive=0.09, gite=0.35, TWS=8.0, TWA=0.9, gradient=False)
    r = vent_apparent(e, 10.0, e.gite)
    x, y, _ = repere_bateau(e.derive, e.gite).vecteur_local((-(e.vitesse + e.TWS * cos(e.TWA)), e.TWS * sin(e.TWA), 0.0))
    assert (r["AWS"], r["AWA"] * DEG) == pytest.approx((hypot(x, y), atan2(y, -x)), abs=1e-12)
