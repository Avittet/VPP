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
