# -*- coding: utf-8 -*-
"""Bateau dessiné à son attitude : la partie sous l'eau a le volume que portent les coques, et la bonne forme sur une coque dont la 3D est connue."""
from math import cos, radians, sin

import numpy as np
import pytest

from creer_fiches import LIVREES
from test_hydrostatique import B, L, T, WIGLEY, demi_wigley
from vpp import dessins
from vpp.attitude import coque_approchee, placer, poser, silhouettes, volume_immerge
from vpp.bateau import construire
from vpp.equilibre import Etat, resoudre
from vpp.hydrostatique import Coque3D
from vpp.reperes import DEG, NOEUD, RHO_EAU
from vpp.vue_3d import vue_3d

A_PLAT = "flottaison, bateau à plat"


def wigley():
    """Coque de Wigley relue depuis ses seuls contours. Ses sections ont toutes la forme du maître-couple : l'approximation y est exacte."""
    coque = Coque3D(demi_wigley(franc_bord=1.5))
    m = coque.mesurer(RHO_EAU * WIGLEY)[0]
    return coque, coque_approchee("coque", 0.0, {**coque.silhouettes(m["eau"]), **coque.carene(m)}, (0.0, L, T, B), None)


@pytest.mark.parametrize("gite", [0, 15, 30])
def test_partie_sous_l_eau_contre_la_vraie_3d(gite):
    """Même volume, même enfoncement et même flottaison que la 3D gîtée, à 1 cm près."""
    vraie, c = wigley()
    assert volume_immerge(c.sections) == pytest.approx(WIGLEY, rel=0.01)
    p = poser([c], (L / 2, 0.0, 0.0), Etat(gite=radians(gite)))
    dessous, _, eau = vraie.flotter(RHO_EAU * WIGLEY, gite)
    assert volume_immerge(placer(p.repere, c.sections)) == pytest.approx(volume_immerge(c.sections), rel=1e-3)
    assert p.enfoncement == pytest.approx(eau - T * cos(radians(gite)), abs=0.01)
    vue = np.array(silhouettes(placer(p.repere, c.sections), "dessus")[1])
    y = dessous[..., 1].ravel() + T * sin(radians(gite)) * (1 if gite else 0)                 # la 3D tourne autour de sa quille, le dessin autour de la flottaison
    assert np.ptp(vue[:, 1]) == pytest.approx(np.ptp(y), abs=0.02) and np.ptp(vue[:, 0]) == pytest.approx(L, rel=0.01)
    cote, face = (np.array(silhouettes(placer(p.repere, c.sections), v)[1])[:, 2] for v in ("côté", "face"))
    assert (cote.min(), cote.max(), face.max()) == pytest.approx((dessous[..., 2].min(), 0, 0), abs=0.01)


@pytest.mark.parametrize("bateau, TWS, TWA", [("YD-41", 14, 45), ("Laser", 12, 45), ("Gunboat 48", 16, 50), ("Gunboat 48", 8, 90)])
def test_volume_sous_l_eau_et_charge(bateau, TWS, TWA):
    """Chaque coque dessinée déplace la part du poids que le VPP lui fait porter : la gîte, l'enfoncement et les charges vont ensemble."""
    d = LIVREES[bateau]()
    b = construire(d)
    r = resoudre(b, TWS * NOEUD, TWA * DEG)
    p = dessins.pose(d, b, r)
    a_plat, volumes = sum(volume_immerge(c.sections) for c in p.coques), [volume_immerge(placer(p.repere, c.sections)) for c in p.coques]
    charges = [r.efforts[c.nom][1]["charge"] for c, _ in b.coques]
    assert sum(volumes) == pytest.approx(a_plat * sum(charges) / b.masse, rel=1e-3)
    assert volumes == pytest.approx([a_plat * w / b.masse for w in charges], abs=0.03 * a_plat)


def test_vues_a_l_attitude():
    """De dessus, l'étrave est au vent de la route ; la flottaison du bateau à plat reste en pointillé ; en vol, plus rien n'est sous l'eau ; à plat, les deux flottaisons se confondent."""
    d = LIVREES["YD-41"]()
    b = construire(d)
    r = resoudre(b, 14 * NOEUD, 45 * DEG)
    p = dessins.pose(d, b, r)
    trace = lambda fig, nom: [t for t in fig.traces if t["name"] == nom]
    for fig in (dessins.vue_de_dessus(d, posee=p), dessins.bilan_vu_de_dessus(d, "foc", b, r, p), dessins.plan_du_bateau(d, posee=p)):
        assert trace(fig, "partie sous l'eau") and trace(fig, A_PLAT)[0]["line"]["dash"] == "dash"
    (ligne,), (coque,) = (trace(dessins.vue_de_dessus(d, posee=p), n) for n in (A_PLAT, "coque"))
    i, j = np.argmax(ligne["x"]), np.argmin(ligne["x"])
    assert ligne["y"][i] < -1 < ligne["y"][j] and max(coque["y"]) > 1.9 > -min(ligne["y"][:3])          # étrave au vent ; le pont part sous le vent avec la gîte
    a_plat = dessins.vue_de_dessus(d)
    eau, ligne = (trace(a_plat, n)[0] for n in ("partie sous l'eau", A_PLAT))
    assert (min(eau["y"]), max(eau["y"]), max(eau["x"])) == pytest.approx((min(ligne["y"]), max(ligne["y"]), max(ligne["x"])), abs=0.03)
    m = LIVREES["Moth"]()
    bm = construire(m)
    assert not trace(dessins.plan_du_bateau(m, posee=dessins.pose(m, bm, resoudre(bm, 12 * NOEUD, 60 * DEG))), "partie sous l'eau")


def test_coque_qui_effleure_l_eau():
    """Une coque enfoncée de 1 cm seulement est colorée sur les trois vues ; 1 cm au-dessus de l'eau, sur aucune."""
    c = wigley()[1]
    for z, touche in ((T - 0.01, True), (T + 0.01, False)):
        P = c.sections + [0, 0, z]
        assert [bool(silhouettes(P, v)[1]) for v in ("dessus", "côté", "face")] == [touche] * 3, z


# ------------------------------------------------------------------------------------------------ la 3D et les vues en plan
def points(fig, nom, plan=None):
    """Sommets de tous les tracés de ce nom. plan : les deux axes d'une vue, ou None pour la 3D."""
    if plan is None:
        return np.array([p for t in fig.traces if t["name"] == nom and t["type"] in ("mesh3d", "scatter3d") for p in zip(t["x"], t["y"], t["z"]) if None not in p])
    return np.array([p for t in fig.traces if t["name"] == nom and t["xaxis"] == plan.x for p in zip(t["x"], t["y"])])


@pytest.mark.parametrize("bateau, voilure, TWS, TWA", [("YD-41", "foc", 14, 45), ("YD-41", "spi", 10, 130), ("Laser", "foc", 12, 45), ("Gunboat 48", "foc", 16, 50), ("Moth", "foc", 6, 60), ("Moth", "foc", 12, 60)])
def test_la_3d_et_les_vues_en_plan_se_recoupent(bateau, voilure, TWS, TWA):
    """Chaque coque, sa partie sous l'eau, chaque voile et chaque appendice tiennent dans le même cadre en 3D et sur les vues de dessus, de côté et de l'avant, à 1 % de la longueur près."""
    d = LIVREES[bateau]()
    b = construire(d, voilure)
    r = resoudre(b, TWS * NOEUD, TWA * DEG)
    p, e = dessins.pose(d, b, r), r.etat
    volume, dessus, plan = vue_3d(d, voilure, p), dessins.vue_de_dessus(d, voilure, p), dessins.plan_du_bateau(d, voilure, p)
    longueur, c, s = b.coques[0][0].L if b.multicoque else d["coque"]["Lwl"], cos(e.derive), sin(e.derive)
    cadre = lambda P: np.concatenate([P.min(0), P.max(0)])
    noms = [x for x in ("coque", "coque sous le vent", "coque au vent", "partie sous l'eau", "grand-voile", "foc", "spi", *(l["nom"] for l in d["appendices"])) if len(points(volume, x))]
    assert len(noms) >= 4 and ("partie sous l'eau" in noms) == (not e.vol)
    for nom in noms:
        P = points(volume, nom)
        cap = np.stack([P[:, 0] * c - P[:, 1] * s, P[:, 0] * s + P[:, 1] * c, P[:, 2]], 1)          # de la route au cap : les vues de côté et de l'avant suivent l'axe du bateau
        dehors = [points(volume, "partie sous l'eau")] if nom.startswith("coque") and not e.vol else []            # en 3D, la coque s'arrête à la surface de l'eau
        for fig, vue, Q, axes in ((dessus, dessus.vues[0], P, (0, 1)), (plan, plan.vues[0], cap, (0, 2)), (plan, plan.vues[1], cap, (1, 2))):
            lu = points(fig, nom, vue)
            if len(lu) and not (axes == (1, 2) and nom in ("grand-voile", "foc", "spi")):                          # de face, les voiles ne sont pas dessinées
                ecart = np.abs(cadre(Q[:, axes]) - cadre(lu))
                if nom.startswith("coque") and not e.vol and axes != (0, 1):
                    ecart[1] = 0                                                                                 # bas de la coque : sous l'eau, donc dans l'autre tracé
                assert ecart.max() < 0.012 * longueur + (0.5 * max((l["epaisseur"] or 0) * (l["c_haut"] or 0) for l in d["appendices"] if l["nom"] == nom) if nom in [l["nom"] for l in d["appendices"]] else 0), (nom, axes, ecart)


@pytest.mark.parametrize("bateau, TWS, TWA", [("YD-41", 14, 45), ("Gunboat 48", 16, 50), ("Moth", 12, 60)])
def test_attitude_lue_sur_la_3d(bateau, TWS, TWA):
    """Gîte, assiette et dérive mesurées sur la 3D : celles de l'équilibre. Volume bleu : celui que portent les coques. Les repères sont directs, comme dans S2 : sous le vent en haut de la vue de dessus, à droite de la vue de l'avant."""
    d = LIVREES[bateau]()
    b = construire(d)
    r = resoudre(b, TWS * NOEUD, TWA * DEG)
    p, e = dessins.pose(d, b, r), r.etat
    fig = vue_3d(d, "foc", p, dessins.forces_du_bateau(b, r))
    ligne = points(fig, A_PLAT)[:len(p.coques[0].flottaison)]                                 # flottaison du bateau à plat : un plan attaché au bateau
    centre = ligne.mean(0)
    u, _, v = np.linalg.svd(ligne - centre)
    avant, haut = v[0] * np.sign(v[0][0]), v[2] * np.sign(v[2][2])
    travers = np.cross(haut, avant)
    assert (np.arcsin(avant[2]), -np.arctan2(avant[1], avant[0]), np.arctan2(-travers[2], haut[2])) == pytest.approx((e.assiette, e.derive, e.gite), abs=0.4 * DEG)
    if not e.vol:
        V = 0.0
        for t in (t for t in fig.traces if t["name"] == "partie sous l'eau"):
            F = np.stack([np.array([t["x"], t["y"], t["z"]]).T[t[k]] for k in "ijk"], 1)
            V += abs((np.cross(F[:, 1] - F[:, 0], F[:, 2] - F[:, 0])[:, 2] / 2 * F[..., 2].mean(1)).sum())
        assert V == pytest.approx(sum(volume_immerge(placer(p.repere, c.sections)) for c in p.coques), rel=0.03)
    vue, plan = dessins.bilan_vu_de_dessus(d, "foc", b, r, p), dessins.plan_du_bateau(d, posee=p)
    assert all(a["range"][0] < a["range"][1] for a in (vue.vues[0].axe_x, vue.vues[0].axe_y, plan.vues[1].axe_x, plan.vues[1].axe_y))
    fleche = np.array([[t[k][0] for k in "xyz"] for t in fig.traces if t["name"] == "voiles" and t["type"] == "scatter3d" and t["mode"] == "lines"][0])
    marque = next(t for t in vue.traces if t["name"] == "voiles : point d'application")
    assert fleche[:2] == pytest.approx((marque["x"][0], marque["y"][0]), abs=0.02)
