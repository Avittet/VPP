# -*- coding: utf-8 -*-
"""Tables CSV : lecture, erreurs claires, et même résultat que la formule quand la table contient la formule."""
from math import pi

import pytest

from creer_fiches import LIVREES, VPP
from vpp.appendices import LIGNE_PORTANTE
from vpp.bateau import construire, lire_fiche
from vpp.fiche import ErreurFiche, ligne_vierge
from vpp.equilibre import Etat, resoudre
from vpp.reperes import DEG, NOEUD
from vpp.tables import Courbe, lire_csv

catamaran = lambda: lire_fiche(VPP / "public" / "Gunboat 48.xlsx")


def test_separateurs():
    e, c = lire_csv("# element = voiles ; source = essai\nangle_vent_deg ; CL ; CD\n20 ; 1,2 ; 0,05\n30 ; 1.3 ; 0.06\n")
    assert e == dict(element="voiles", source="essai") and c["CL"] == [1.2, 1.3]
    assert lire_csv("a,b\n1,2.5\n2,3.5\n")[1] == dict(a=[1, 2], b=[2.5, 3.5])


@pytest.mark.parametrize("texte, message", [
    ("a;b\n1;x\n", "Ligne 2, colonne « b »"), ("a;b\n1\n", "1 valeurs pour 2 colonnes"), ("# rien\n", "Table vide")])
def test_erreurs(texte, message):
    with pytest.raises(ValueError, match=message):
        lire_csv(texte)


def test_courbe_sans_extrapolation():
    c = Courbe([0, 10], [0, 1])
    assert c(5) == 0.5 and c(20) == 1 and not c.contient(20)
    with pytest.raises(ValueError, match="croissante"):
        Courbe([0, 0], [1, 2])


def table_appendice(a, incidences):
    g, (x_cp, s_cp) = a.geometrie, a.centre()
    lignes = [f"# element = dérive ; repere = appendice ; surface_ref_m2 = {g['S']}", "incidence_deg ; CL ; CD ; x_cp_m ; s_cp_m"]
    for i in incidences:
        CL = LIGNE_PORTANTE(incidence=i, CL0=a.d["CL0"], AR_eff=g["AR_eff"])["CL"]
        lignes.append(f"{i} ; {CL} ; {a.d['CD0'] + CL**2 / (pi * g['AR_eff'] * a.d['e'])} ; {x_cp} ; {s_cp}")
    return "\n".join(lignes)


def test_table_egale_formule():
    """Dérive et voiles remplacées par des tables écrites avec la formule : la vitesse ne doit pas bouger."""
    libre, importe = catamaran(), catamaran()
    derive, voiles = importe.element("dérive"), importe.elements[0]
    derive.importer(*lire_csv(table_appendice(derive, [i / 4 for i in range(-40, 61)])))
    surfaces, _, haut = voiles.plan(1.0)
    lignes = ["AWA_deg ; CL ; CD"]
    for a in range(5, 181):
        r = voiles.coefficients(a, 1.0, surfaces, haut)
        lignes.append(f"{a} ; {r['CL']} ; {r['CD']}")
    voiles.importer(*lire_csv("\n".join(lignes)))
    for vent, angle in ((20, 45), (12, 90)):
        a, b = (resoudre(x, vent * NOEUD, angle * DEG, gradient=False) for x in (libre, importe))
        assert b.converge and b.alertes == a.alertes
        assert b.etat.vitesse / NOEUD == pytest.approx(a.etat.vitesse / NOEUD, abs=0.01)
        assert b.etat.barre / DEG == pytest.approx(a.etat.barre / DEG, abs=0.05)


def test_alerte_hors_table():
    b = catamaran()
    b.element("dérive").importer(*lire_csv(table_appendice(b.element("dérive"), [0, 1, 2])))
    assert any("hors de la table" in a for a in resoudre(b, 20 * NOEUD, 45 * DEG, gradient=False).alertes)


def test_table_de_quille_sans_double_compte():
    """Quille du YD-41 remplacée par une table qui contient sa traînée induite : le VPP ne garde à part que celle des safrans."""
    def calcul(table):
        b = lire_fiche(VPP / "public" / "YD-41.xlsx")
        if table:
            b.importer(*lire_csv((VPP / "public" / "exemple_quille.csv").read_text(encoding="utf-8")))
        return resoudre(b, 12 * NOEUD, 45 * DEG)
    formule, table = calcul(False), calcul(True)
    induite = lambda r: r.efforts["traînée induite"][1]["trainee"]
    assert induite(table) < 0.1 * induite(formule)
    assert table.efforts["quille"][1]["trainee"] > 2 * formule.efforts["quille"][1]["trainee"] and set(table.efforts["quille"][1]["parts"]) == {"portance", "traînée, table importée"}
    # la ligne portante compte moins de traînée induite que Keuning : le bateau va un peu plus vite avec la table
    assert 1.0 < table.etat.vitesse / formule.etat.vitesse < 1.07


def test_noms_en_double_refuses():
    """Deux lignes de même nom : la seconde effacerait la première sans rien dire."""
    d = LIVREES["Laser"]()
    d["equipage"] = [{**d["equipage"][0], "nom": "équipage", "masse": m} for m in (40.0, 45.0)]
    with pytest.raises(ErreurFiche, match="équipage » est déjà pris"):
        construire(d)


def test_tout_l_equipage_compte():
    """Deux groupes d'équipage, 172 kg à 1,15 m et 178 kg à 0,87 m au vent, redressent ensemble."""
    d = LIVREES["YD-41"]()
    d["equipage"] = [ligne_vierge("equipage", nom=nom, masse=m, x=2.5, y=y, z=1.0) for nom, m, y in (("au rail", 172.0, -1.15), ("barreur", 178.0, -0.87))]
    efforts = construire(d).bilan(Etat(vitesse=3.0, TWS=6.0, TWA=0.9))[1]
    moment = sum(t.en().Mx for n in ("au rail", "barreur") for t in efforts[n][0])
    assert moment == pytest.approx(9.81 * (172 * 1.15 + 178 * 0.87), rel=1e-6)
