# -*- coding: utf-8 -*-
"""De la fiche au bateau prêt à calculer : chaque case trouve sa place dans un élément, et chaque case vide prend la valeur annoncée dans fiche.py."""
from .appendices import CENTRE_KEUNING, WHICKER_FEHLNER, Appendice
from .coques import REDRESSEMENT_MULTICOQUE, CoqueMonocoque, CoqueMulticoque, Equipage, Stabilite, TraineeInduite
from .equilibre import Bateau
from .fardage import Fardage
from .fiche import PLACE, REELS, SPIS, ErreurFiche, lire, longueur, manques
from .hydrostatique import volume_appendices
from .reperes import DEG, RHO_EAU
from .tables import Courbe
from .voiles import INDUITE_FERMEE, Voiles, aire_et_centre, contours

ORIGINE = (0.0, 0.0, 0.0), 0.0, 0.0, 0.0                 # élément décrit dans le repère du bateau


def _ou(v, defaut):
    return defaut if v is None else v


def monter_appendices(lignes, monocoque=None, vole=False):
    """[Appendice..., TraineeInduite] pour des lignes de la fiche. Les safrans viennent après la quille, dont ils reçoivent le sillage. monocoque : sa coque, ou None pour un multicoque.
    vole : le bateau peut voler, et ses appendices percer la surface."""
    appendices = []
    for l in sorted(lignes, key=lambda l: l["role"] == "safran"):
        x, y, z, *angles = (_ou(l[k], 0.0) for k in PLACE)
        reglage = None if l["calage_min"] is None or l["calage_max"] is None else (l["calage_min"] * DEG, l["calage_max"] * DEG)
        appendices.append(Appendice(l["nom"], ((x, y, z), *(a * DEG for a in angles)), l["role"], monocoque, reglage, vole, **{k: l[k] for k in ("c_haut", "c_bas", "b", "fleche", "epaisseur", "k_miroir", "CL0", "cp_corde", "e", "CD0", "rugosite", "moyeu", "pales", "helice")}))
    quille = max((a for a in appendices if a.role in ("quille", "dérive", "foil")), key=lambda a: a.d["b"], default=None)
    for a in appendices:
        a.amont = quille if a.role == "safran" else None
    return appendices + ([TraineeInduite(monocoque, appendices)] if monocoque else [])


def monter_monocoque(d):
    """(coque, stabilité)."""
    b, c = d["bateau"], d["coque"]
    forme = {k: c[k] for k in ("Lwl", "Bwl", "Tc", "LCB", "LCF", "Cp", "Cm", "Aw")}
    forme["volume"] = _ou(c["volume"], b["masse"] / RHO_EAU)
    coque = CoqueMonocoque("coque", ORIGINE, forme, _ou(c["x_avant"], c["Lwl"]), c["S0"], c["I0"], _ou(c["k"], 0.05), _ou(c["A_tableau"], 0.0), _ou(c["GYR"], 0.25), b["masse"], _ou(c["beta"], 10.0), c["B"], c["I_L"], (b["x_G"], b["z_G"]), _ou(c["rugosite"], 0.0))
    points = sorted((l["gite"], l["GZ"]) for l in d["stabilite"])
    courbe = Courbe(*zip(*points), "Bras de redressement", lisse=True) if len(points) > 1 else None
    ecart = 0.0 if None in (c["z_ref"], b["z_G"]) else b["z_G"] - c["z_ref"]
    return coque, Stabilite(b["masse"], courbe, coque, None if b["z_G"] is None else b["z_G"] + c["Tc"], ecart)


def monter_multicoque(d):
    """([coque sous le vent, coque au vent], redressement)."""
    b, c, y = d["bateau"], d["coques"], d["bateau"]["entraxe"] / 2
    ordre = sorted(range(len(d["charges"])), key=lambda i: d["charges"][i]["charge"])
    # sans inertie de flottaison donnée : celle d'une flottaison en parabole, comme la coque de Wigley de même maître-couple
    charges, vagues = [{**l, "I_L": l["I_L"] or l["A_maitre"] / l["T"] * c["L"] ** 3 / 20} for l in (d["charges"][i] for i in ordre)], None
    if d["vagues"]:
        vagues = {charges[k]["charge"]: Courbe(d["vagues"]["vitesses"], d["vagues"]["R"][i], f"Vagues, {charges[k]['charge']:g} kg") for k, i in enumerate(ordre)}
    essai = CoqueMulticoque("", ORIGINE, c["L"], c["k"], 0, 0, charges)
    T = essai.forme(b["masse"])[0]["T"]                                                                     # tirant d'eau quand une coque porte tout
    gravite = _ou(b["x_G"], essai.forme(b["masse"] / 2)[0]["x_carene"]), _ou(b["z_G"], 0.0)                 # à défaut, au-dessus du centre de carène à l'arrêt
    z_B = _ou(c["z_portance"], -T / 2)
    coques = [CoqueMulticoque(nom, ((0.0, cote * y, 0.0), 0.0, 0.0, 0.0), c["L"], c["k"], _ou(c["x_etrave"], c["L"]), z_B, charges, vagues, gravite, _ou(c["rugosite"], 0.0), _ou(c["GYR"], 0.25), c["k_vagues"], c["k_tableau"]) for nom, cote in (("coque sous le vent", 1), ("coque au vent", -1))]
    geometrie = dict(entraxe=b["entraxe"], T=T, z_G=b["z_G"], z_B=z_B) if b["z_G"] is not None and T < b["entraxe"] else None
    calcul = REDRESSEMENT_MULTICOQUE._calcul(**geometrie) if geometrie else dict(bras=b["bras"], gite_vol=0.0)
    return coques, dict(bras=_ou(b["bras"], calcul["bras"]), gite_max=_ou(b["gite_vol"], calcul["gite_vol"]) * DEG, geometrie=geometrie if b["bras"] is None and b["gite_vol"] is None else None)


def construire(d, voilure="foc"):
    """Fiche complète -> Bateau. voilure : « foc » ou « spi »."""
    if manque := manques(d, voilure):
        raise ErreurFiche("Il manque : " + " ; ".join(f"{onglet}, {t}" for onglet, textes in manque.items() for t in textes) + ".")
    b, v = d["bateau"], d["voiles"]
    voiles = Voiles(ORIGINE, contours(v, voilure), dict(reglable=_ou(v["reglable"], 0.0), symetrique=float(v["type_spi"] == SPIS[1])))
    if b["type"] == "multicoque" and voilure == "foc":
        voiles.choix["traînée induite"] = INDUITE_FERMEE                                     # au près, la valeur de l'ORC y dépasse le maximum théorique
    for nom, (_, *reste) in voiles.parts.items():
        if v[nom]:                                                                          # vraie surface donnée
            voiles.parts[nom] = (v[nom], *reste)
    elements = [voiles, Fardage(ORIGINE, {l["nom"]: {k: _ou(l[k], 0.0) for k in ("h", "l_face", "l_cote", "Cd_face", "Cd_cote", "c_gite", "x", "z")} for l in d["fardage"]})]
    monocoque = multicoque = None
    if b["type"] == "monocoque":
        monocoque, stabilite = monter_monocoque(d)
        coques, pivot = [(monocoque, 0)], (monocoque.x_avant - monocoque.f["LCF"], 0.0, 0.0)
        elements.append(stabilite)
    else:
        (sous_le_vent, au_vent), multicoque = monter_multicoque(d)
        coques, pivot = [(sous_le_vent, 1), (au_vent, -1)], (sous_le_vent.forme(b["masse"])[0]["x_carene"], b["entraxe"] / 2, 0.0)       # le bateau tourne autour de la coque sous le vent
    vol = dict(altitude=b["altitude"], assiette=_ou(b["assiette_vol"], 0.0) * DEG, gite=_ou(b["gite_foils"], 0.0) * DEG) if b["altitude"] else None
    elements += monter_appendices(d["appendices"], monocoque, bool(vol))
    elements += [Equipage(l["nom"], l["masse"], (l["x"], l["y"], l["z"])) for l in d["equipage"]]
    limites = dict(gite=_ou(b["gite_max"], 30.0) * DEG, redressement=_ou(b["part_redressement"], 1.0), flat=_ou(v["flat_min"], 0.6), ris=_ou(v["ris_min"], 0.6))
    bateau = Bateau(b["nom"] or "Mon bateau", b["masse"], coques, elements, multicoque, pivot, limites, (coques[0][0].gravite[0], 0.0, coques[0][0].gravite[1]), vol)
    bateau.dessin = d["dessin"]
    for (nom, composante), methode in d["methodes"].items():
        bateau.choisir(nom, composante, methode)
    return bateau


def centre_de_derive(bateau):
    """x (m) du centre de dérive d'un monocoque, méthode de Gerritsma (Fossati 2009, éq. 7.9, p. 159) : point à 43 % du tirant d'eau de chaque aileron, pondéré par surface × pente de portance ;
    le safran ne reçoit que 90 % de la vitesse et la moitié de la dérive."""
    poids = []
    for a in (x for x in bateau.elements if getattr(x, "role", "bulbe") not in ("bulbe", "foil", "embase")):
        c = CENTRE_KEUNING._calcul(profondeur=max(-a.placement[0][2], 0.0), b=a.d["b"], cant=a.placement[1] / DEG, c_haut=a.d["c_haut"], fleche=a.d["fleche"])
        pente = WHICKER_FEHLNER._calcul(incidence=0.0, AR_eff=a.geometrie["AR_eff"], fleche=a.d["fleche"])["pente"]
        poids.append((a.geometrie["S"] * pente * (0.9**2 * 0.5 if a.amont else 1), a.placement[0][0] - c["x_cp"]))
    return sum(p * x for p, x in poids) / sum(p for p, _ in poids)


def ordres_de_grandeur(d, bateau=None, voilure="foc"):
    """[(rapport, valeur, (mini, maxi) habituels, d'où vient cette plage)], pour ce que la fiche permet déjà de calculer."""
    b, c, L, lignes = d["bateau"], d["coque"], longueur(d), []
    mono, volume = b["type"] == "monocoque", b["masse"] and b["masse"] / RHO_EAU
    if L and volume:
        lignes.append(("longueur / volume^(1/3) : grand pour un bateau long et léger", L / volume ** (1 / 3), (5.6, 8.6), f"19 {REELS}"))
    voiles = contours(d["voiles"], voilure)
    if volume and "S_gv" in voiles and voilure == "foc":
        S = sum(d["voiles"][n] or aire_et_centre(p)[0] for n, p in voiles.items())
        lignes.append(("surface de voiles au près / volume^(2/3) : la puissance", S / volume ** (2 / 3), (23, 46), f"12 {REELS}, plutôt rapides"))
    if mono and volume and c["volume"]:
        lignes.append(("volume de la coque et des appendices × 1025 / masse : doit valoir 1", (c["volume"] + volume_appendices(d)) / volume, (0.95, 1.05), "Archimède ; à 5 % près, car le volume des appendices est estimé"))
    if mono and bateau and voilure == "foc":
        x = bateau.element("voiles").plan(1.0)[1][0]
        lignes.append(("avance du centre de voilure sur le centre de dérive / longueur : l'équilibre de la barre", (x - centre_de_derive(bateau)) / L, (0.10, 0.18), "voiliers bien équilibrés (Fossati, fig. 7.12, p. 160)"))
    return lignes


def lire_fiche(source, voilure="foc"):
    """Classeur Excel (chemin ou contenu) -> Bateau."""
    return construire(lire(source), voilure)
