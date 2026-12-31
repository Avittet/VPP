# -*- coding: utf-8 -*-
"""Plan de voilure : dessiné en DXF avec les cotes d'un bateau livré, il redonne ces cotes, quels que soient le tracé, l'unité et le sens ; une voile creuse en STL aussi."""
from math import pi, sqrt

import numpy as np
import pytest

from creer_fiches import LIVREES
from test_hydrostatique import nappe, stl
from vpp import fiche
from vpp.bateau import construire
from vpp.plan_voilure import lire, mesurer, remplir
from vpp.voiles import aire_et_centre, contours

COTES = ("x", "z", "P", "E", "MQW", "MHW", "MTW", "MUW", "MHB", "quete", "I", "J", "LP", "z_foc", "z_ecoute", "avance", "x_spi", "z_spi", "z_tete_spi", "SFL", "SHW")


# ------------------------------------------------------------------------------------------------ écrire un DXF
def entite(type_, calque, *codes):
    return f"  0\n{type_}\n  8\n{calque}\n" + "".join(f"{c:3d}\n{v}\n" for c, v in codes)


def dxf(entites, unite=None, blocs=""):
    entete = f"  0\nSECTION\n  2\nHEADER\n  9\n$INSUNITS\n 70\n{unite}\n  0\nENDSEC\n" if unite else ""
    return (f"{entete}  0\nSECTION\n  2\nBLOCKS\n{blocs}  0\nENDSEC\n  0\nSECTION\n  2\nENTITIES\n{''.join(entites)}  0\nENDSEC\n  0\nEOF\n").encode()


def polyligne(p, calque="0", fermee=1, bombes=None):
    return [entite("LWPOLYLINE", calque, (90, len(p)), (70, fermee), *(c for k, (x, z) in enumerate(p) for c in ((10, x), (20, z), (42, (bombes or {}).get(k, 0)))))]


def debout(p, calque="0"):
    """Polyligne dessinée dans le plan vertical : son repère propre a la normale (0, 1, 0), donc x compté à l'envers."""
    normale = ((210, 0.0), (220, 1.0), (230, 0.0))
    return [entite("POLYLINE", calque, (70, 1), *normale), *(entite("VERTEX", calque, (10, -x), (20, z)) for x, z in p), entite("SEQEND", calque)]


def morceaux(p, calque="0"):
    """Un côté par ligne, une sur deux tracée à l'envers, le dernier côté en spline."""
    cotes = list(zip(p, [*p[1:], p[0]]))
    lignes = [entite("LINE", calque, *zip((10, 20, 11, 21), (*(a if k % 2 else b), *(b if k % 2 else a)))) for k, (a, b) in enumerate(cotes[:-1])]
    (xa, za), (xb, zb) = cotes[-1]
    points = [(xa + t * (xb - xa), za + t * (zb - za)) for t in (0, 0.3, 0.7, 1)]
    return [*lignes, entite("SPLINE", calque, (70, 8), (71, 3), *((40, u) for u in (0, 0, 0, 0, 1, 1, 1, 1)), *(c for x, z in points for c in ((10, x), (20, z), (30, 0.0))))]


def reste_du_plan(v):
    """Ce qu'un plan montre d'autre : mât, bôme, coque, flottaison, une latte, une cote, le cadre de la feuille."""
    x, z, P, E = v["x"], v["z"], v["P"], v["E"]
    rectangle = lambda a, b, c, d: [(a, b), (c, b), (c, d), (a, d)]
    return [*polyligne(rectangle(x, z - 1, x + 0.2, z + P)), *polyligne(rectangle(x - E, z - 0.3, x, z)), *polyligne([(0, -0.4), (2 * x, -0.4), (2.1 * x, 1.4), (0, 1.1)]), *polyligne(rectangle(-3, -4, 3 * x, z + P + 3)),
            *polyligne([(-1, 0), (3 * x, 0)], fermee=0), entite("LINE", "0", (10, x - 0.4 * E), (20, z + P / 2), (11, x), (21, z + P / 2)), entite("LINE", "0", (10, x), (20, z), (11, x + 3), (21, z - 2)), entite("CIRCLE", "0", (10, x), (20, z), (40, 0.1))]


@pytest.mark.parametrize("bateau, voilure", [("YD-41", "foc"), ("YD-41", "spi"), ("Laser", "foc"), ("Gunboat 48", "foc"), ("Moth", "foc")])
@pytest.mark.parametrize("tracer, unite, sens", [(polyligne, 6, 1), (debout, 4, 1), (morceaux, None, -1)], ids=["polylignes en m", "plan vertical en mm", "lignes et splines, avant à gauche"])
def test_plan_aux_cotes_d_un_bateau(bateau, voilure, tracer, unite, sens):
    """Mât, bôme, coque, cadre et cotes sont écartés ; chaque voile est reconnue ; ses cotes, sa surface et sa place sont celles du bateau."""
    d = LIVREES[bateau]()
    v, echelle = d["voiles"], 1000 if unite == 4 else 1
    dessinees = contours(v, voilure)
    transformer = lambda p: [(sens * echelle * x, echelle * z) for x, z in p]
    reste = reste_du_plan({**v, "x": sens * echelle * v["x"], "E": sens * echelle * v["E"], "z": echelle * v["z"], "P": echelle * v["P"]}) if sens == 1 and echelle == 1 else []
    p = lire([("plan.dxf", dxf([e for c in dessinees.values() for e in tracer(transformer(c))] + reste, unite))])
    assert len(p.voiles) == len(dessinees) and set(p.roles) == set(dessinees) and (p.unite, p.avant) == ("mm" if unite == 4 else "m", "+x" if sens == 1 else "−x")
    n = remplir(d, p, p.roles, "plan.dxf", True)[0]
    lues = [k for k in COTES if v[k] is not None and (k in ("x", "z", "P", "E", "MQW", "MHW", "MTW", "MUW", "MHB", "quete") or fiche.CHAMPS["voiles"][k].groupe != fiche.FACULTATIFS[voilure == "foc"])]
    assert len(lues) > 6 and {k: n["voiles"][k] for k in lues} == pytest.approx({k: v[k] for k in lues}, abs=0.012)
    for k, c in dessinees.items():
        assert p.voiles[p.roles[k]].aire == pytest.approx(aire_et_centre(c)[0], rel=1e-4)
        assert n["voiles"][k] == pytest.approx(aire_et_centre(c)[0], rel=1e-3) and n["sources"]["voiles"][k] == "mesuré dans plan.dxf"
    assert not fiche.manques(n) and construire(n, voilure)


def test_place_gardee_ou_demandee():
    """Sans « prendre aussi la place », l'amure de la grand-voile reste où la fiche la met et le foc la suit ; dans une fiche vide, la place reste à donner."""
    d = LIVREES["YD-41"]()
    ailleurs = lambda p: [(x - 20, z + 5) for x, z in p]
    p = lire([("plan.dxf", dxf([e for c in contours(d["voiles"]).values() for e in polyligne(ailleurs(c))], 6))])
    n, notes = remplir(d, p, p.roles, "plan.dxf", False)
    assert {k: n["voiles"][k] for k in ("x", "z", "z_foc", "z_ecoute")} == pytest.approx({k: d["voiles"][k] for k in ("x", "z", "z_foc", "z_ecoute")}, abs=0.01) and "n'a pas changé" in notes[1]
    vide = {**fiche.vierge(), "bateau": d["bateau"]}
    n, notes = remplir(vide, p, p.roles, "plan.dxf", False)
    assert n["voiles"]["P"] == pytest.approx(16.6, abs=0.01) and n["voiles"]["x"] is n["voiles"]["z_foc"] is None and "x du mât" in notes[1]
    with pytest.raises(ValueError, match="même contour"):
        remplir(d, p, {"S_gv": 0, "S_foc": 0}, "plan.dxf", True)
    with pytest.raises(ValueError, match="la grand-voile"):
        remplir(d, p, {"S_gv": None, "S_foc": 0}, "plan.dxf", True)


def test_noms_blocs_et_arcs():
    """Le nom du calque l'emporte sur la forme ; un bloc est posé, tourné et mis à l'échelle ; un arc de polyligne compte dans l'aire."""
    c = contours(LIVREES["YD-41"]()["voiles"])
    p = lire([("plan.dxf", dxf([*polyligne(c["S_gv"], "GV"), *polyligne([(x + 30, 0.6 * z) for x, z in c["S_foc"]], "tourmentin"), *polyligne(c["S_foc"], "Foc de route")], 6))])
    assert [p.voiles[p.roles[k]].nom for k in ("S_gv", "S_foc")] == ["GV", "Foc de route"]
    bloc = entite("BLOCK", "0", (2, "voiles"), (10, 0.0), (20, 0.0)) + "".join(e for q in c.values() for e in polyligne([(1000 * z, -1000 * x) for x, z in q])) + "  0\nENDBLK\n"          # couché, en mm
    b = lire([("plan.dxf", dxf([entite("INSERT", "0", (2, "voiles"), (10, 4.0), (20, 1.0), (41, 0.001), (42, 0.001), (50, 90.0))], 6, bloc))])
    lues, voulues = (mesurer(q.voiles[q.roles["S_gv"]], q.voiles[q.roles["S_foc"]]) for q in (b, lire([("plan.dxf", dxf([e for q in c.values() for e in polyligne(q)], 6))])))
    assert (lues.pop("x") - voulues.pop("x"), lues["z_foc"] - voulues["z_foc"], lues.pop("z") - voulues.pop("z")) == pytest.approx((4, 1, 1), abs=1e-3)
    assert {k: lues[k] for k in ("P", "E", "I", "J", "LP", "S_gv")} == pytest.approx({k: voulues[k] for k in ("P", "E", "I", "J", "LP", "S_gv")}, abs=1e-3)
    triangle = [(0.0, 0.0), (-4.0, 0.0), (0.0, 12.0)]
    corde, bombe = sqrt(16 + 144), 0.1                                                      # chute arrondie : bombe = 2 × flèche / corde ; aire du segment à moins de 1 % près : 2/3 × corde × flèche
    r = lire([("plan.dxf", dxf(polyligne(triangle, bombes={1: -bombe}), 6))])
    assert r.voiles[0].aire == pytest.approx(24 + 2 / 3 * corde * bombe * corde / 2, rel=2e-3)


def test_plans_refuses():
    """Chaque refus dit quoi faire."""
    triangle = [(0.0, 0.0), (-4.0, 0.0), (0.0, 12.0)]
    for fichiers, message in (([("a.dxf", b"AutoCAD Binary DXF\r\n")], "DXF texte"), ([("a.dxf", b"%PDF-1.7 rien")], "pas un DXF|aucune ligne"), ([("a.dxf", dxf(polyligne(triangle, fermee=0), 6))], "polyligne fermée"),
                              ([("a.dxf", dxf(polyligne([(0, 0), (30, 0), (30, 20), (0, 20)]), 6))], "aucun contour"), ([("a.dxf", b""), ("b.dxf", b"")], "un seul DXF")):
        with pytest.raises(ValueError, match=message):
            lire(fichiers)


# ------------------------------------------------------------------------------------------------ STL
@pytest.mark.parametrize("epaisse", [False, True])
@pytest.mark.parametrize("unite, sens", [(1.0, 1), (0.001, -1)])
def test_voiles_en_3d(unite, sens, epaisse):
    """Voiles creuses, en arc de cercle : les largeurs sont celles de la toile, et l'aire est exacte. Une voile dessinée avec ses deux faces donne le même résultat."""
    v = LIVREES["YD-41"]()["voiles"]
    arc = 0.8                                                                                # demi-angle de l'arc (rad) : corde / toile = sin(0,8) / 0,8
    fichiers, aires = [], {}
    for nom, c in contours(v).items():
        amure, ecoute, tete = np.array(c[0]), np.array(c[1]), np.array(c[-1])
        t, s = np.linspace(0, 1, 41)[:, None], np.linspace(-1, 1, 61)
        largeur, avant = (1 - t) * (amure[0] - ecoute[0]), amure[0] + t * (tete[0] - amure[0])
        rayon = largeur / 2 / arc
        x, y = avant - rayon * (np.sin(arc * s) + np.sin(arc)), rayon * (np.cos(arc * s) - np.cos(arc))
        z = np.broadcast_to(amure[1] + t * (tete[1] - amure[1]), x.shape)
        F = nappe(np.stack([sens * x, sens * y, z], -1)) / unite
        fichiers.append(({"S_gv": "GV.stl", "S_foc": "genois.stl"}[nom], stl(np.concatenate([F, F + [0, 0.004 / unite, 0]]) if epaisse else F)))
        aires[nom] = np.linalg.norm(np.cross(F[:, 1] - F[:, 0], F[:, 2] - F[:, 0]), axis=1).sum() / 2 * unite**2
    p = lire(fichiers)
    assert (p.unite, p.avant) == ("m" if unite == 1 else "mm", "+x" if sens == 1 else "−x") and set(p.roles) == {"S_gv", "S_foc"}
    r = mesurer(p.voiles[p.roles["S_gv"]], p.voiles[p.roles["S_foc"]])
    assert (r["P"], r["E"], r["MHW"], r["x"], r["z"]) == pytest.approx((16.6, 5.6, 2.8, 6.9, 2.5), rel=0.01)
    assert (r["I"], r["J"]) == pytest.approx((16.2, 5.1), rel=0.01) and {k: r[k] for k in aires} == pytest.approx(aires, rel=1e-3)
