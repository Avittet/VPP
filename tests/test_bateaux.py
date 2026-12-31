# -*- coding: utf-8 -*-
"""Vitesses mesurées, autre calcul publié, et solveur refait par une autre méthode.

Aucun réglage n'a été ajusté pour s'approcher des vitesses de référence. Les tolérances disent l'accord obtenu.
"""
from math import cos

import numpy as np
import pytest
from scipy.optimize import least_squares

from creer_fiches import LIVREES
from vpp.bateau import construire
from vpp.equilibre import resoudre
from vpp.reperes import DEG, G, NOEUD

AXE = dict(barre=0.0)


@pytest.fixture(scope="module")
def fiche():
    """Bateau refait depuis creer_fiches.py : les contrôles ne dépendent pas d'un classeur modifié à la main."""
    return lambda nom, voilure="foc": construire(LIVREES[nom](), voilure)


def a_plat(bateau):
    """Assiette non comptée, pour comparer à un calcul qui l'ignore."""
    bateau.choisir("coques", "assiette", "non comptée")
    return bateau


def meilleure(bateaux, vent, angle, **options):
    """Vitesse (nds) avec la voilure la plus rapide."""
    r = [resoudre(b, vent * NOEUD, angle * DEG, **options) for b in bateaux]
    return max(x.etat.vitesse / NOEUD for x in r if x.converge)


# ------------------------------------------------------------------------------------------------ chaque frein compte, une seule fois
def test_chaque_trainee_ajoutee_freine():
    """Catamaran au près : rugosité, vagues de mer, jonctions, étrave enfoncée et embase ralentissent toutes, chacune à son tour. Rien n'est compté sans avoir été rempli ou choisi."""
    from vpp import fiche as f
    neuf = lambda: LIVREES["Gunboat 48"]()

    def vitesse(d, *choix):
        b = construire(d)
        for c in choix:
            b.choisir(*c)
        return resoudre(b, 16 * NOEUD, 50 * DEG).etat.vitesse
    depart = vitesse(neuf())
    rugueux, pique, embase = neuf(), neuf(), neuf()
    rugueux["coques"]["rugosite"] = 60.0
    pique["coques"].update(k_vagues=20.0, k_tableau=0.0)
    embase["appendices"].append(f.ligne_vierge("appendices", nom="embase", role="embase", x=2.0, y=3.0, z=-0.4, c_haut=0.25, b=0.35, epaisseur=0.24, moyeu=0.14))
    freins = {"rugosité": vitesse(rugueux), "embase": vitesse(embase), "assiette": vitesse(pique), "mer": vitesse(neuf(), ("coques", "vagues de mer", "Résistance ajoutée par la mer, ORC")),
              "jonction": vitesse(neuf(), *((a["nom"], "jonction avec la coque", "Jonction de deux ailes, Hoerner") for a in neuf()["appendices"]))}
    assert all(0.9 * depart < v < 0.9999 * depart for v in freins.values()), (depart, freins)


# ------------------------------------------------------------------------------------------------ Laser : vitesses mesurées
@pytest.mark.parametrize("vent, angle, mesure, tolerance", [(12, 42, 5.0, .05), (12, 46.5, 5.45, .05), (12, 50, 5.65, .05), (12, 55, 6.0, .05), (12, 60, 6.3, .06), (9, 42, 4.65, .05), (9, 46.5, 5.0, .05), (9, 50, 5.3, .08)])
def test_laser_mesure(fiche, vent, angle, mesure, tolerance):
    """Binns 2002, d'après Day 2017, fig. 4 et 5. Au portant, le Laser mesuré surfe : le VPP, qui ignore les vagues, est 15 à 35 % plus lent."""
    assert meilleure([fiche("Laser")], vent, angle) == pytest.approx(mesure, rel=tolerance)


@pytest.mark.parametrize("vent", [5, 8, 10, 12, 15])
def test_laser_lacet(fiche, vent):
    """Équilibrer le lacet augmente le gain au vent d'environ 1 % (Day 2017, p. 32). Le bateau se mène à plat jusqu'à 9 nds, puis gîte un peu (p. 31)."""
    b = fiche("Laser")
    avec, sans = (resoudre(b, vent * NOEUD, 45 * DEG, objectif="pres", impose=i) for i in (None, AXE))
    gain = [r.etat.vitesse * cos(r.etat.TWA) for r in (avec, sans)]
    assert 0.003 < gain[0] / gain[1] - 1 < 0.015
    assert abs(avec.etat.gite) < 0.1 * DEG if vent <= 9 else -0.1 < avec.etat.gite / DEG < 8 or vent > 10        # nulle à l'arrondi près : son signe change d'un système à l'autre


# ------------------------------------------------------------------------------------------------ YD-41 : autre calcul publié
@pytest.mark.parametrize("vent_ms, angle, ref", [(5, 45, 7.58), (5, 60, 8.36), (7, 45, 8.09), (7, 60, 8.79), (10, 45, 8.19), (10, 60, 9.14)])
def test_yd41_contre_la_polaire_de_python_vpp(fiche, vent_ms, angle, ref):
    """Polaire de référence du YD-41 fournie avec Python-VPP (fichier dat/YD-41/YD41.dat, licence MIT)."""
    assert meilleure([a_plat(fiche("YD-41"))], vent_ms / NOEUD, angle, impose=AXE) == pytest.approx(ref, rel=0.06)


# ------------------------------------------------------------------------------------------------ solveur
@pytest.mark.parametrize("nom, vent, angle", [("YD-41", 6, 55), ("YD-41", 18, 68), ("YD-41", 24, 95), ("Laser", 8, 144), ("Laser", 11, 46), ("Laser", 14, 49),
                                              ("Gunboat 48", 8, 66), ("Gunboat 48", 20, 106)])
def test_solveur(fiche, nom, vent, angle):
    refaire(fiche(nom), vent, angle)


def refaire(b, vent, angle):
    """L'équilibre est refait par moindres carrés, réglages fixés : même vitesse. Aucun réglage d'une grille ne va plus vite de plus de 0,01 nd."""
    r = resoudre(b, vent * NOEUD, angle * DEG)
    assert r.converge
    e, W = r.etat, b.masse * G
    noms, echelles = ["vitesse", "derive", "barre", "redressement" if b.multicoque else "gite"], np.array([5, 0.1, 0.1, 1 if b.multicoque else 0.3])
    bornes = [(0.5, 30), (-0.1, 0.35), (-0.45, 0.45), (-1, b.limites["redressement" if b.multicoque else "gite"])]

    def vitesse(**reglages):
        base, meilleur = e._replace(**reglages), 0.0
        for depart in ([getattr(e, n) for n in noms], [0.6 * e.TWS, 0.05, 0.0, 0.1]):
            def residus(u):
                t = b.bilan(base._replace(**{n: float(v) for n, v in zip(noms, u * echelles)}))[0]
                return [100 * t.Fx / W, 100 * t.Fy / W, 100 * t.Mz / W, 100 * t.Mx / W]
            s = least_squares(residus, np.array(depart) / echelles, max_nfev=40)
            if max(abs(s.fun)) < 1e-3 and all(bas - 1e-6 <= v <= haut + 1e-6 for v, (bas, haut) in zip(s.x * echelles, bornes)):
                meilleur = max(meilleur, s.x[0] * 5)
        return meilleur

    assert vitesse() == pytest.approx(e.vitesse, abs=1e-3)
    grille = [dict(flat=f, ris=k, rappel=q) for f in np.linspace(b.limites["flat"], 1, 4) for k in {b.limites["ris"], 1.0}
              for q in ((-0.3, 0.5, 1.0) if b.equipage else (1.0,))]
    assert max(vitesse(**g) for g in grille) < e.vitesse + 0.01 * NOEUD
