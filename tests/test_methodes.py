# -*- coding: utf-8 -*-
"""Chaque formule contre sa source : Excel du DPEA (valeurs calculées), livre de Faltinsen, article de Day 2017."""
import re
from math import cos, isfinite, pi, radians, sqrt

import numpy as np
import pytest

import ligne_portante
from vpp import appendices, coques, fardage, frottement, vent, voiles
from vpp.appendices import AILE_TRES_COURTE, ALLONGEMENT, EMBASE_FIXE, EMBASE_REPLIABLE, JONCTION, LIGNE_PORTANTE, TIRANT_EFFECTIF, WHICKER_FEHLNER
from vpp.coques import COQUE_PLANANTE, GITE_DELFT, LACET_KEUNING, STABILITE_DELFT, SURFACE_DELFT, VAGUES_DE_MER, VAGUES_DELFT, VAGUES_MICHELL, integrale_estimee, integrale_sections, michell
from vpp.ecriture import symbole
from vpp.fardage import FARDAGE_ORC
from vpp.fiche import CHAMPS
from vpp.frottement import APPENDICE_ORC, FORME_HOERNER, FORME_ORC, HUGHES_1954, ITTC_1957, LOI_DU_MUR, LOI_EN_PUISSANCE, RUGOSITE
from vpp.methode import Methode
from vpp.reperes import G, NOEUD, NU_EAU
from vpp.voiles import INDUITE_FERMEE, INDUITE_ORC, INDUITE_OUVERTE, K_OUVERT, PARASITE_ORC, PORTANCE_ORC, PROPORTIONS, VISQUEUSE_ORC, contours, mesurer

METHODES = list({id(m): m for module in (vent, voiles, fardage, frottement, appendices, coques) for m in vars(module).values() if isinstance(m, Methode)}.values())
YD41 = dict(volume=6.3, Lwl=11.9, Bwl=3.18, Tc=0.4, LCB=6.468, LCF=6.812, Cp=0.56, Cm=0.715, Aw=26.34)


@pytest.mark.parametrize("m", METHODES, ids=lambda m: m.nom)
def test_methode_complete(m):
    """Origine, source, obtention et explications présentes ; l'exemple est dans le domaine ; le texte affiché redonne les valeurs calculées."""
    v = m.exemple()
    assert m.nature and len(m.source) > 1 and len(m.obtention) > 20
    assert all(explication for *_, explication in m.lignes) and all(l.respectee for l in m.limites(**v))
    r = m(**v)
    assert all(isfinite(x) for x in r.values())
    assert [(l[0], l[3]) for l in m.detail(**v) if l[3] is not None] == list(r.items())
    for ecriture in (*(symbole(n) for n in (*m.entrees, *m.resultats, *m.tables)), *(e for l in m.detail(**v) for e in l[1:3])):
        assert ecriture.count("{") == ecriture.count("}") and not re.search(r"_\{[^{}]*\}_", ecriture), ecriture          # deux indices de suite : LaTeX refuse


# ------------------------------------------------------------------------------------------------ frottement
@pytest.mark.parametrize("Rn, exact, ittc, puissance, hughes", [(1e6, .004344, .004688, .004210, .004188), (1e7, .003015, .003000, .003030, .002672), (1e8, .002169, .002083, .002181, .001852),
                                                               (1e9, .001612, .001531, .001569, .001359), (1e10, .001236, .001172, .001129, .001039)])
def test_frottement_contre_le_tableau_de_faltinsen(Rn, exact, ittc, puissance, hughes):
    """Faltinsen 2005, tableau 2.1. L'éq. 2.61, intégrée sur la longueur, passe 6 à 9 % sous la valeur que White juge exacte."""
    Cf = lambda m: m(V=1.0, L=Rn * NU_EAU, Sm=1.0, nu=NU_EAU, rho=1025.0)["Cf"]
    assert (Cf(ITTC_1957), Cf(LOI_EN_PUISSANCE), Cf(HUGHES_1954)) == pytest.approx((ittc, puissance, hughes), abs=1.1e-6)
    assert 0.91 < Cf(LOI_DU_MUR) / exact < 0.94


def test_equation_2_61_integree_pas_a_pas():
    """La primitive écrite dans la formule égale l'intégrale numérique de l'éq. 2.57 : Rn = ∫ λ² dRnθ, à partir de Rnθ = 0."""
    Rn_theta = lambda lam: lam * (3.75 / lam - 24.778 / lam**2) * np.exp(0.4 * (lam - 8))
    lam = np.linspace(24.778 / 3.75, 30, 200001)
    integrale = np.sum((lam[1:] ** 2 + lam[:-1] ** 2) / 2 * np.diff(Rn_theta(lam)))
    r = LOI_DU_MUR(V=1.0, L=integrale * NU_EAU, Sm=1.0, nu=NU_EAU, rho=1025.0)
    assert r["lam"] == pytest.approx(30, abs=1e-4) and r["Cf"] == pytest.approx(2 * Rn_theta(30) / integrale, rel=1e-4)


@pytest.mark.parametrize("L, schlichting", [(50, 0.00259), (100, 0.00232), (150, 0.00218)])
def test_rugosite_contre_le_tableau_de_faltinsen(L, schlichting):
    """Faltinsen 2005, tableau 2.3 : plaque rugueuse de Schlichting, grains de 150 µm, 20 m/s. White passe 4 à 5 % dessous. Une paroi lisse ou un bateau arrêté n'ajoute rien."""
    v = dict(V=20.0, L=L, nu=1e-6, Rf=1.0)
    assert RUGOSITE(ks=150.0, **v)["Cf_r"] == pytest.approx(schlichting, rel=0.05)
    assert RUGOSITE(ks=0.0, **v)["R"] == 0 and RUGOSITE(ks=150.0, **{**v, "V": 0.0})["R"] == 0
    assert 0 < RUGOSITE(ks=60.0, **v)["R"] < RUGOSITE(ks=150.0, **v)["R"]


# ------------------------------------------------------------------------------------------------ série de Delft
def test_vagues_delft_contre_excel():
    excel = {.15: 1.089954, .2: 27.036052, .25: 86.066406, .3: 204.215071, .35: 415.751141, .4: 908.784361, .45: 1838.857189, .55: 3721.225211, .6: 4400.457226, .65: 4840.300564, .7: 5245.534669, .75: 5385.985882}
    for Fn, R in excel.items():
        assert VAGUES_DELFT(V=Fn * sqrt(G * 11.9), **YD41, g=G, rho=1025)["R"] == pytest.approx(R, abs=1e-3)


def test_surface_gitee_contre_excel():
    excel = {5: 27.1038, 10: 26.19437, 15: 25.30511, 20: 24.40264, 25: 23.64244, 30: 22.97156, 35: 22.52764}
    k = {n: YD41[n] for n in ("volume", "Lwl", "Bwl", "Tc", "LCB", "Cm")}
    for gite, S in excel.items():
        assert GITE_DELFT(V=4, gite=gite, S0=27.34, **k, g=G, rho=1025)["Sm"] == pytest.approx(S, abs=1e-4)


def test_delft_contre_le_laser_en_bassin():
    """Aire de traînée de la coque nue (m²), Day 2017, fig. 2, lue sur le graphique : calcul de l'article à 5 %, bassin à 10 %."""
    rho, nu, vol = 1000.0, 1.14e-6, 0.160
    L = vol ** (1 / 3) / 0.143
    f = dict(volume=vol, Lwl=L, Bwl=0.291 * L, Tc=0.291 * L / 11.755, LCB=0.532 * L, LCF=0.532 * L / 0.941, Cp=0.552, Cm=0.757, Aw=vol ** (2 / 3) / 0.103)
    S = SURFACE_DELFT(**{n: f[n] for n in ("volume", "Lwl", "Bwl", "Tc", "Cm")})["S0"]
    article = {2: .0123, 3: .01305, 4: .01435, 5: .01975, 6: .0241, 7: .02385, 8: .0224}
    bassin = {2: .01255, 3: .0132, 4: .01565, 5: .0207, 6: .0241, 7: .02435, 8: .0221}
    for v in article:
        V = v * NOEUD
        aire = (ITTC_1957(V=V, L=0.7 * L, Sm=S, nu=nu, rho=rho)["R"] + VAGUES_DELFT(V=V, **f, g=G, rho=rho)["R"]) / (0.5 * rho * V**2)
        assert aire == pytest.approx(article[v], rel=0.05)
        assert aire == pytest.approx(bassin[v], rel=0.10)


def test_lacet_de_la_coque():
    """Intégrale des sections : cas calculé à la main, puis estimation sans plan de formes contre la valeur de l'article pour le Laser."""
    assert integrale_sections([0, 10], [0.4, 0.4], [0.7, 0.7]) == pytest.approx(10 * 0.16 * (3.33 * 0.49 - 3.05 * 0.7 + 1.39))
    article = 0.0002164 * 160 - 0.014572
    assert integrale_estimee(3.80, 0.094, 0.757) == pytest.approx(article, rel=0.15)
    N = LACET_KEUNING(V=2.0, derive=5.0, gite=0.0, I0=article, rho=1025)["N"]
    assert N == pytest.approx(pi / 2 * 1025 * 4 * radians(5) * article)


def test_michell_formule_et_grille():
    """La formule affichée, pour une coque de Wigley, et le calcul sur une grille quelconque de demi-largeurs donnent la même résistance de vagues."""
    L, B, T = 14.0, 1.4, 0.7
    x, z = np.linspace(-L / 2, L / 2, 121), np.linspace(-T, 0, 41)
    y = B / 2 * (1 - (2 * x[:, None] / L) ** 2) * (1 - (z / T) ** 2)
    for Fn in (0.3, 0.4, 0.5, 0.8):
        V = Fn * sqrt(G * L)
        assert VAGUES_MICHELL(V=V, Lwl=L, Bwl=B, Tc=T, g=G, rho=1025.0)["R"] == pytest.approx(michell(x, z, y, V), rel=0.005)


# ------------------------------------------------------------------------------------------------ voiles
def test_proportions_mesurees_sur_le_contour():
    """Une grand-voile triangulaire a un rond nul ; un foc dessiné avec I, J et LP redonne I, J et LP ; sans foc, fraction 1 et recouvrement 0."""
    triangle = [(0.0, 2.0), (-4.0, 2.0), (0.0, 14.0)]
    assert PROPORTIONS(**mesurer(triangle)) == pytest.approx(dict(fraction=1.0, recouvrement=0.0, rond=0.0))
    v = contours({**dict.fromkeys(CHAMPS["voiles"]), **dict(x=0.0, z=2.0, P=12.0, E=4.0, I=11.0, J=4.0, LP=4.4, z_foc=1.0, z_ecoute=1.5)})
    assert v["S_gv"] == triangle
    m = mesurer(triangle, v["S_foc"])
    assert (m["P"], m["BAS"], m["I"], m["J"], m["LP"], m["MQW"]) == pytest.approx((12.0, 1.0, 11.0, 4.0, 4.4, 3.0))
    assert PROPORTIONS(**m)["fraction"] == pytest.approx(11 / 13) and PROPORTIONS(**m)["recouvrement"] == pytest.approx(1.1)
    ronde = [(0.0, 0.0), (-4.0, 0.0), (-3.2, 3.0), (-2.4, 6.0), (-1.4, 9.0), (0.0, 12.0)]      # largeurs au quart, à la moitié, aux trois quarts
    haut = 12 / 8 * (3.2 + 2 * 2.4 + 1.5 * 1.4 + 0.7)                                              # ORC, éq. 5.4 : largeur aux 7/8 = 0,7, pas de têtière
    assert PROPORTIONS(**mesurer(ronde))["rond"] == pytest.approx((haut / (0.375 * 12 * 3.2) - 1) / 0.844)


def test_plafond_de_la_hauteur_effective():
    """Voiles posées sur l'eau : √2 × leur hauteur, centre à 4/(3π). Air libre dessous : solution exacte de deux plaques alignées, par les intégrales elliptiques. Boîte très large : elle fait miroir, on retrouve √2 au-dessus d'elle."""
    from scipy.special import ellipe, ellipk
    minimum = ligne_portante.minimum
    assert minimum(0) == pytest.approx((sqrt(2), 4 / (3 * pi)), rel=1e-4)
    for v in ligne_portante.OUVERT[1:]:
        exact = 2 * sqrt((1 + v**2) / 2 - ellipe(1 - v**2) / ellipk(1 - v**2))
        assert (minimum(v, ferme=False)[0], K_OUVERT(v)) == pytest.approx((exact, exact), rel=1e-4)
    K, Z = minimum(0.09, largeur=8.0, n=60)
    assert (K, Z) == pytest.approx((sqrt(2) * 0.91, 0.09 + 0.91 * 4 / (3 * pi)), rel=3e-3)


def test_courbes_de_la_trainee_induite_a_jour():
    """Les six courbes de vpp/voiles.py sont celles que refait tests/outils/ligne_portante.py ; la largeur du bateau compte peu."""
    for m, pieds, ferme in ((INDUITE_FERMEE, ligne_portante.FERME, True), (INDUITE_OUVERTE, ligne_portante.OUVERT, False)):
        for (nom, courbe), refaite in zip(sorted(((n, c) for n, c in m.tables.items() if n != "K_HAUTEUR"), key=lambda t: "KZC".index(t[0][0])), ligne_portante.courbes(pieds, ferme)):
            assert [courbe(p) for p in pieds] == pytest.approx(refaite, rel=1e-3), nom
    assert [ligne_portante.minimum(0.09, 0.41, largeur=l)[0] for l in (0.2, 0.5)] == pytest.approx([ligne_portante.minimum(0.09, 0.41)[0]] * 2, rel=7e-3)


def test_trainee_induite_plafonnee():
    """La formule de la page égale la ligne portante refaite pour ce pied et ce centre de voilure ; elle ne dépasse jamais la hauteur effective de l'ORC, qui décide quand on choque les voiles. L'air libre coûte plus cher."""
    v = {**INDUITE_FERMEE.exemple(), "AWA": 25.0, "h_voiles": 24.0}
    for z_pied, z_centre in ((1.2, 10.0), (2.1, 9.5), (2.1, 11.5), (4.0, 11.0)):
        w, c = {**v, "z_pied": z_pied, "z_centre": z_centre}, {}
        for m, ferme in ((INDUITE_FERMEE, True), (INDUITE_OUVERTE, False)):
            h = 24 * ligne_portante.minimum(z_pied / 24, z_centre / 24, ferme)[0]
            r = m(**w)
            assert r["h_max"] == pytest.approx(h, rel=4e-3) and r["CDi"] == pytest.approx(v["CL"] ** 2 * v["S"] / (pi * min(h, r["h_orc"]) ** 2), rel=8e-3)
            c[ferme] = r["CDi"]
        assert c[False] > c[True] >= INDUITE_ORC(**{k: w[k] for k in INDUITE_ORC.entrees})["CDi"] * (1 - 1e-9)
    choquees = {**v, "z_pied": 2.1, "z_centre": 10.0, "AWA": 120.0}
    assert INDUITE_FERMEE(**choquees)["CDi"] == pytest.approx(INDUITE_ORC(**{k: choquees[k] for k in INDUITE_ORC.entrees})["CDi"])


def test_spi_symetrique_et_asymetrique():
    """ORC, tables 5.7 et 5.8 : un spi seul redonne sa table ; l'asymétrique porte plus vers 75° d'AWA, le symétrique freine plus plein vent arrière, où la traînée pousse le bateau."""
    seul = dict(S_gv=0.0, S_foc=0.0, S_spi=100.0, reglable=0.0)
    lu = lambda AWA, s: (PORTANCE_ORC(AWA=AWA, flat=1.0, symetrique=s, **seul)["CL"], PARASITE_ORC(AWA=AWA, symetrique=s, **seul)["CD0"])
    assert [lu(a, 1.0) for a in (28, 75, 100, 180)] == [pytest.approx(v) for v in ((-0.0236, 0.18194), (1.0, 0.511), (0.925, 0.58824), (0.0, 0.635))]
    assert [lu(a, 0.0) for a in (28, 75, 100, 180)] == [pytest.approx(v) for v in ((0.01738, 0.15405), (1.13, 0.4), (1.035, 0.515), (0.0, 0.195))]
    visqueuse = lambda s: VISQUEUSE_ORC(S_gv=0.0, S_foc=0.0, S_spi=100.0, symetrique=s, CL_gv=1.0, CL_foc=1.0, CL_spi=1.0, CLmax=1.0, CL=1.0)["CDv"]
    assert (visqueuse(0.0), visqueuse(1.0)) == pytest.approx((0.02648, 0.02639))


# ------------------------------------------------------------------------------------------------ appendices
def test_jonction_et_embase_a_la_main():
    """Hoerner d'après Day 2019 : (17 · 0,13² − 0,05) · t² ; rien pour un profil très mince. ORC, éq. 6.16 et 6.24 à 6.29, pour une embase de 6 × 35 cm et un moyeu de 14 cm."""
    q = 0.5 * 1025 * 4.0**2
    assert JONCTION(V=4.0, epaisseur=0.13, t_haut=0.10, rho=1025.0)["R"] == pytest.approx(q * 0.01 * 0.2373) and JONCTION(V=4.0, epaisseur=0.05, t_haut=0.10, rho=1025.0)["R"] == 0
    embase = dict(V=4.0, e_embase=0.06, b=0.35, moyeu=0.14, part=1.0, rho=1025.0)
    support = 0.06 * 0.06 * 0.28
    assert [EMBASE_REPLIABLE(pales=n, **embase)["R"] for n in (2, 3, 4)] == pytest.approx([q * 0.81 * (support + k * 0.112**2) for k in (0.40, 0.42, 0.44)])
    assert [EMBASE_FIXE(pales=n, helice=0.45, **embase)["R"] for n in (2, 3, 4)] == pytest.approx([q * 0.81 * (support + k * 0.45**2) for k in (0.10, 0.12, 0.144)])


def test_portances_se_rejoignent():
    """Whicker-Fehlner rejoint la ligne portante aux grands allongements et l'aile très courte aux petits, à 10 % près."""
    wf = lambda A: WHICKER_FEHLNER(incidence=3, AR_eff=A, fleche=0)["CL"]
    assert wf(20) == pytest.approx(LIGNE_PORTANTE(incidence=3, CL0=0, AR_eff=20)["CL"], rel=0.10)
    assert wf(0.5) == pytest.approx(AILE_TRES_COURTE(incidence=3, AR_eff=0.5)["CL"], rel=0.10)


def test_allongement():
    """AR = envergure² / surface, qui vaut aussi envergure / corde moyenne ; la coque le double."""
    r = ALLONGEMENT(b=1.9, c_haut=1.0, c_bas=0.78, k_miroir=2)
    assert r["AR"] == pytest.approx(1.9**2 / (1.9 * 0.89)) == pytest.approx(1.9 / 0.89) and r["AR_eff"] == pytest.approx(2 * r["AR"])


def test_trainees_de_profil_voisines():
    """L'ORC est jusqu'à 25 % sous ITTC et Hoerner : sa loi de frottement compte une part d'écoulement laminaire, plus grande aux petites vitesses."""
    for V in (2, 4, 6):
        eau = dict(V=V, L=1.0, Sm=2.0, nu=1.19e-6, rho=1025.0)
        profil = lambda f, k: (R := f(**eau)["R"]) + k(epaisseur=0.12, Rf=R)["R"]
        assert 0.75 < profil(APPENDICE_ORC, FORME_ORC) / profil(ITTC_1957, FORME_HOERNER) < 1.05


# ------------------------------------------------------------------------------------------------ coque planante, vagues de mer, fardage
def test_savitsky_contre_l_exemple_de_faltinsen():
    """Faltinsen 2005, p. 360-361 : 27 t, 40 nds. Longueur mouillée / largeur 3,43 ; assiette 2,21° ; pression 10 222 N ; frottement sans rugosité 24,5 kN."""
    r = COQUE_PLANANTE(V=20.58, masse=27000.0, B=4.27, lcg=8.84, beta=10.0, g=9.81, nu=1.19e-6, rho=1026.0)
    assert (r["lam"], r["tau"]) == pytest.approx((3.43, 2.21), abs=0.01)
    assert r["Rp"] == pytest.approx(39825 - 29603, rel=0.01) and r["Rf"] == pytest.approx(0.5 * 1026 * 20.58**2 * 63.3 * 1.78e-3, rel=0.03)


@pytest.mark.parametrize("nds, lcg, lam, tau, calcul, bassin", [(18.01, 18.5, 1.59, 4.21, 15.12, 15.20), (20.92, 18.3, 1.56, 3.46, 16.76, 16.0)])
def test_savitsky_contre_un_essai_en_bassin(nds, lcg, lam, tau, calcul, bassin):
    """Maquette 29 de Shoemaker (1934), d'après Alourdas, SNAME, 2016, p. 5 : largeur 16 pouces, 20° de relevé, 80 livres. Traînées en livres."""
    r = COQUE_PLANANTE(V=nds * NOEUD, masse=80 * 0.4536, B=16 * 0.0254, lcg=lcg * 0.0254, beta=20.0, g=9.81, nu=1.1e-6, rho=1000.0)
    assert (r["lam"], r["tau"]) == pytest.approx((lam, tau), rel=0.03)
    assert r["R"] / 4.448 == pytest.approx(calcul, rel=0.04) and r["R"] / 4.448 == pytest.approx(bassin, rel=0.07)


def test_vagues_de_mer():
    """Bateau de base de l'ORC (table 6.2), 30 pieds, vagues à 40° : il ne reste que 0,64 · 2ρgL · énergie · 0,55 · 0,00146. Rien au portant."""
    L = 30 * 0.3048
    v = dict(V=0.325 * sqrt(G * L), TWS=12 * 0.5144, TWA=40.0, Lwl=L, Bwl=L / 3.327, Tc=L / 3.327 / 4.443, GYR=0.25, g=G, rho=1025.0)
    energie = 9.975 + 0.25 * (7.481 - 9.975)
    assert VAGUES_DE_MER(**v)["R"] == pytest.approx(0.64 * 2 * 1025 * G * L * energie * 0.3048**2 * 0.55 * 0.00146, rel=1e-6)
    assert VAGUES_DE_MER(**{**v, "TWA": 120.0})["R"] == 0


def test_fardage_aux_deux_angles():
    """À 0° et à 90°, on retrouve les deux lignes de la table de l'ORC ; vent arrière : même traînée que vent de face."""
    v = dict(AWS=10.0, h=1.0, l_face=2.0, l_cote=3.0, Cd_face=0.4, Cd_cote=0.6, c_gite=0.0, gite=0.0, rho=1.225)
    D = lambda AWA: FARDAGE_ORC(AWA=AWA, **v)["D"]
    assert (D(0), D(90), D(180)) == pytest.approx((61.25 * 0.8, 61.25 * 1.8, 61.25 * 0.8))
    assert D(40) == pytest.approx(61.25 * (0.8 * cos(radians(40)) + 1.8 * cos(radians(50))))
