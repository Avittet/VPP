# -*- coding: utf-8 -*-
"""Foils : formules, foil d'appoint d'un monocoque en bassin, le Moth en navigation, puis l'équilibre en vol, refait à la main."""
from functools import lru_cache
from math import cos, pi, radians, sin

import numpy as np
import pytest
from scipy.special import ellipe, ellipk

from creer_fiches import LIVREES, moth
from vpp import fiche
from vpp.appendices import SURFACE_LIBRE, VAGUES_DU_FOIL_LONG
from vpp.bateau import construire
from vpp.coques import COQUE_SOULAGEE
from vpp.equilibre import DECOLLAGE, Etat, chercher, poussee_au_decollage, resoudre
from vpp.reperes import DEG, G, NOEUD, RHO_EAU

LIVRE = 4.448                       # une livre-force, en N
bateau = lru_cache(None)(lambda: construire(moth()))
navigue = lru_cache(None)(lambda vent, angle: resoudre(bateau(), vent * NOEUD, angle * DEG))


# ------------------------------------------------------------------------------------------------ formules
@pytest.mark.parametrize("h_c, cite", [(0.25, 0.67), (0.5, 0.84), (1.0, 0.95)])
def test_portance_pres_de_la_surface(h_c, cite):
    """Valeurs citées par Faltinsen, p. 202, rapportées à une profondeur de 4 cordes ; et sigma contre les intégrales elliptiques de scipy."""
    r = lambda x: SURFACE_LIBRE._calcul(V=10.0, h=x, corde=1.0, b=6.0, AR_eff=6.0, g=G)
    assert r(h_c)["k_surface"] / r(4.0)["k_surface"] == pytest.approx(cite, abs=0.01)
    lam = 2 * h_c / 6
    m = 1 / (1 + lam**2)
    assert r(h_c)["sigma"] == pytest.approx(1 - 4 / pi * lam * (1 + lam**2) ** 0.5 * (ellipk(m) - ellipe(m)), abs=2e-3)
    assert r(100.0)["sigma"] < 1e-3 and r(100.0)["k_surface"] == pytest.approx(1, abs=1e-4)


def test_vagues_d_un_foil():
    """Maximum de 0,092·c/h à un nombre de Froude de √2 sur la profondeur (Faltinsen, p. 201)."""
    CDw = lambda F: VAGUES_DU_FOIL_LONG._calcul(V=F * (G * 2.0) ** 0.5, S=1.0, CL=1.0, h=2.0, corde=1.0, g=G, rho=RHO_EAU)["CDw"]
    assert CDw(2**0.5) == pytest.approx(0.092 / 2, rel=2e-3) and CDw(2**0.5) > max(CDw(1.3), CDw(1.55))


def test_coque_soulagee():
    """Tirants d'eau et surfaces mouillées de la coque de Moth à 60, 120 et 180 livres, déduits de ceux à 240 livres (tableau 1)."""
    f = bateau().coques[0][0].f
    for part, T, S in ((0.75, 4.9, 14.49), (0.5, 3.6, 12.06), (0.25, 2.2, 9.34)):
        r = COQUE_SOULAGEE._calcul(part=part, **{n: f[n] for n in ("volume", "Bwl", "Tc", "Aw")})
        assert (r["k_T"], r["k_S"]) == (pytest.approx(T / 6.2, rel=0.10), pytest.approx(S / 16.85, rel=0.03))


# ------------------------------------------------------------------------------------------------ contrôle 9 : foil d'appoint
def test_foil_d_appoint_DSS():
    """Dewavrin et Souppez 2018 : voilier de 50 pieds au 1/10, 20° de gîte et 4° de dérive ; foil horizontal sous le vent. Traînées lues sur la planche du cours (voiliers, p. 16), à 200 N près.

    Ni le volume ni les coefficients de forme ne sont publiés : ils sont supposés. On compare donc ce que le foil change, à l'assiette mesurée. Les deux autres foils essayés n'ont pas d'angles publiés.
    """
    Lwl, essais = 14.3, ((0.410, 0.5, 0), (0.463, 1.7, 0), (0.517, 2.8, 0), (0.619, 4.1, -1270), (0.716, 4.5, -2220))        # Froude, assiette (degrés), écart de traînée (N)
    ligne = lambda **k: fiche.ligne_vierge("appendices", **k)
    d = fiche.vierge()
    d["bateau"].update(nom="essai", type="monocoque", masse=12.8 * 1025, z_G=0.0)
    d["voiles"].update(x=8.0, z=2.0, P=18.0, E=6.0)
    d["coque"].update(Lwl=Lwl, Bwl=3.4, Tc=0.6, volume=12.8, LCB=0.535 * Lwl, LCF=0.565 * Lwl, Cp=0.58, Cm=0.75, Aw=0.70 * Lwl * 3.4, S0=39.0)
    d["appendices"] = [ligne(nom="quille", role="quille", x=7.94, z=-0.6, c_haut=0.72, c_bas=0.64, b=2.66, fleche=3.0, epaisseur=0.12, k_miroir=2.0)]
    sans = construire(d)
    avec = construire({**d, "appendices": [*d["appendices"], ligne(nom="DSS", role="foil", x=6.88, y=1.35, z=-0.16, cant=-90.0, c_haut=0.70, c_bas=0.70, b=2.32, epaisseur=0.12, k_miroir=2.0, CL0=0.33)]})
    for Fn, assiette, ecart in essais:
        e = Etat(vitesse=Fn * (G * Lwl) ** 0.5, derive=4 * DEG, gite=20 * DEG, assiette=assiette * DEG, TWS=0.01, TWA=1.0)
        trainee = [-sum(t.Fx for x in b.tous if x.famille == "eau" for t in b.bilan(e)[1].get(x.nom, ((), 0))[0]) for b in (sans, avec)]
        assert trainee[1] - trainee[0] == pytest.approx(ecart, abs=500)


# ------------------------------------------------------------------------------------------------ contrôle 10 : le Moth en navigation
def test_decollage():
    """Beaver et Zseleczky, p. 2 : « environ 8 nœuds de vent » pour décoller. Le VPP : non à 7 nds, oui à 8 nds."""
    reste = {vent: poussee_au_decollage(bateau(), vent * NOEUD)[1] for vent in (7, 8, 10)}
    assert reste[7] < 0 < reste[8] < reste[10]
    assert not navigue(7, 48).etat.vol and navigue(8, 48).etat.vol
    assert 6 * NOEUD < DECOLLAGE._calcul(**bateau().decollage)["V"] < 8 * NOEUD                       # p. 2 : « au-dessus de 8 nœuds, le bateau devrait voler »


def test_pres():
    """Leur condition type au près (p. 12, fig. 28) : 12 nds de vitesse dans 12 nds de vent réel, à 48° ; p. 15 : de 10 à 14 nds pour un bon équipage. Contre-gîte de 15 à 30°."""
    r = navigue(12, 48)
    assert r.converge and r.etat.vol and r.etat.vitesse / NOEUD == pytest.approx(12, rel=0.10) and -30.1 < r.etat.gite / DEG < -15
    assert r.efforts["voiles"][1]["AWS"] / NOEUD == pytest.approx(21.9, rel=0.08)
    assert -sum(t.Fx for t in r.efforts["fardage"][0]) == pytest.approx(11.0 * LIVRE, rel=0.25)       # leur tableau 3 : 11 livres de fardage


# ------------------------------------------------------------------------------------------------ l'équilibre en vol
@pytest.mark.parametrize("vent, angle", [(12, 48), (14, 120)])
def test_equilibre_en_vol_a_la_main(vent, angle):
    """Six sommes nulles, refaites sans le module des repères ; les foils portent le poids moins ce que soulèvent les voiles ; la coque ne compte plus."""
    r, b = navigue(vent, angle), bateau()
    W, F, M = b.masse * G, np.zeros(3), np.zeros(3)
    assert r.converge and r.etat.vol and r.etat.altitude == pytest.approx(b.vol["altitude"]) and not r.efforts["coque"][0]
    for torseurs, _ in r.efforts.values():
        for t in torseurs:
            f = np.array((t.Fx, t.Fy, t.Fz))
            F, M = F + f, M + np.array((t.Mx, t.My, t.Mz)) + np.cross((t.x, t.y, t.z), f)
    assert np.abs(F).max() < 2e-4 * W and np.abs(M).max() < 2e-4 * W
    vertical = {n: sum(t.Fz for t in ts) for n, (ts, _) in r.efforts.items()}
    assert vertical["poids"] == -W and vertical["foil avant"] > 0.6 * W
    # redressement : le barreur au rappel et la contre-gîte équilibrent les voiles
    g, z = r.etat.gite, 0.55 + r.etat.altitude
    assert r.etat.rappel == pytest.approx(1) and g < 0 and sum(t.y for t in r.efforts["barreur"][0][:1]) == pytest.approx(-1.35 * cos(g) + (z - r.etat.altitude) * sin(g), abs=0.05)


def test_calages_dans_l_eau():
    """Coque dans l'eau, le VPP règle les foils pour aller le plus vite : un calage fixé d'avance ne fait jamais mieux, et la coque garde une part du poids."""
    b, libre = bateau(), chercher(bateau(), 6 * NOEUD, 70 * DEG)
    assert libre.converge and not libre.etat.vol and libre.efforts["coque"][1]["charge"] > 0
    for avant, arriere in ((0.0, 0.0), (3.0, 0.0)):
        fixe = chercher(b, 6 * NOEUD, 70 * DEG, impose=dict(calage_avant=avant * DEG, calage_arriere=arriere * DEG))
        assert fixe.converge and fixe.etat.vitesse <= libre.etat.vitesse * 1.002


def test_il_ne_decolle_pas():
    """Trop peu de vent : le VPP reste dans l'eau et dit ce qui manque. Une méthode changée refait le test de décollage."""
    r = navigue(7, 90)
    assert r.converge and not r.etat.vol and any("Il ne décolle pas" in a for a in r.alertes)
    b = construire(moth())
    poussee_au_decollage(b, 8 * NOEUD)
    b.choisir("coque", "frottement", "non comptée")
    assert not b.decollages and poussee_au_decollage(b, 7 * NOEUD)[1] > poussee_au_decollage(bateau(), 7 * NOEUD)[1]


def test_pas_de_vol_possible():
    """« Pas d'équilibre en vol » : c'est vrai à toutes les vitesses. Vitesse et angle du vent imposés, il manque toujours de la poussée."""
    r = navigue(8, 130)
    assert not r.etat.vol and any("Pas d'équilibre en vol" in a for a in r.alertes)
    for nds in (9.5, 11, 13):
        r = chercher(bateau(), 8 * NOEUD, 130 * DEG, impose=dict(vitesse=nds * NOEUD, TWA=130 * DEG), objectif="poussee", vol=True)
        assert r.converge and r.total.Fx < -10


@pytest.mark.parametrize("cotes", [(1,), (1, -1)])
def test_catamaran_en_vol(cotes):
    """Le Gunboat 48 allégé, sur des foils inventés, avec la gîte choisie, nulle ici. Foils sous le vent seulement : les voiles s'aplatissent (ORC 2026, § 3.5.3). Des deux côtés : ceux sous le vent portent plus."""
    d = LIVREES["Gunboat 48"]()
    d["bateau"].update(masse=5500.0, x_G=6.0, z_G=1.6, altitude=0.9)
    d["appendices"] += [fiche.ligne_vierge("appendices", nom=f"foil {nom} {c}", role="foil", x=x, y=2.79 * c + envergure / 2, z=z, cant=90.0, c_haut=corde, c_bas=corde, b=envergure, epaisseur=0.12, k_miroir=1.0, CL0=0.33, calage_min=-6.0, calage_max=8.0)
                        for nom, x, envergure, corde, z in (("avant", 6.6, 2.6, 0.45, -1.9), ("arrière", 1.0, 1.4, 0.25, -1.4)) for c in cotes]
    b = construire(d)
    r, W = resoudre(b, 22 * NOEUD, 120 * DEG), b.masse * G
    assert r.converge and r.etat.vol and r.etat.gite == 0 and r.etat.flat < 0.95 and all(abs(getattr(r.total, q)) < 2e-4 * W for q in ("Fx", "Fy", "Fz", "Mx", "My", "Mz"))
    porte = [sum(t.Fz for x in b.foils if x.cote == c for t in r.efforts[x.nom][0]) for c in (1, -1)]
    assert sum(porte) == pytest.approx(W, rel=0.01) and (porte[1] == 0 if len(cotes) == 1 else porte[0] > porte[1] and r.etat.calage_lateral > 0)
    assert all(x.reglage[0] - 1e-4 <= x.calage_choisi(r.etat) <= x.reglage[1] + 1e-4 for x in b.foils)


def test_ce_qui_manque_pour_voler():
    """Une altitude de vol demande deux foils réglables, de part et d'autre du centre de gravité, et la hauteur de celui-ci."""
    d = LIVREES["Moth"]()
    assert not fiche.manques(d)
    d["appendices"][-1]["calage_max"] = d["bateau"]["z_G"] = None
    m = fiche.manques(d)
    assert "deux foils" in m["Appendices"][0] and "hauteur du centre de gravité" in " ".join(m["Bateau"])
