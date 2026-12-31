# -*- coding: utf-8 -*-
"""La fiche d'un bateau. Chaque grandeur est décrite ici, une seule fois : la page, le classeur Excel et la liste de ce qui manque s'en servent.

Une fiche est un dictionnaire ; None est une case vide :
    "bateau", "voiles", "coque" (monocoque), "coques" (multicoque) : {grandeur : valeur}
    "fardage", "appendices", "equipage", "stabilite", "charges"    : [{grandeur : valeur}], une ligne par élément
    "vagues"     : {"vitesses" : [nds], "R" : [[N], ...]}, une liste par ligne de « charges » ; None sans calcul de vagues
    "dessin"     : {(vue, partie) : [(x, y, z)]} ; "methodes" : {(élément, composante) : nom de la méthode}
    "sources"    : {feuille : {grandeur : d'où vient sa valeur}} ; dans une liste, chaque ligne porte la sienne
Longueurs en m, masses en kg, angles en degrés, x vers l'avant depuis le tableau arrière, y vers sous le vent, z vers le haut depuis la flottaison.
"""
import re
from io import BytesIO
from typing import NamedTuple

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .appendices import ROLES
from .methode import nombre
from .reperes import RHO_EAU


class ErreurFiche(ValueError):
    """Problème dans la fiche, décrit avec la feuille et la ligne."""


class Champ(NamedTuple):
    """Une case. plage : (mini, maxi) habituels, ou fonction (fiche, ligne) qui les calcule ; origine : d'où vient cette plage.

    vide : ce que fait le VPP d'une case vide ; "" : la case est à remplir. groupe : titre sous lequel la page la range.
    signe : une valeur négative ou nulle a un sens ; nul : zéro a un sens. choix : liste de textes possibles ; ("",) : texte libre.
    """
    titre: str
    unite: str = ""
    plage: object = None
    origine: str = ""
    vide: str = ""
    groupe: str = ""
    signe: bool = False
    nul: bool = False
    choix: tuple = ()
    pour: str = ""                 # « monocoque », « multicoque » ou, pour un appendice, « foil » ; "" : toujours


TYPES = ("monocoque", "multicoque")
PARTIES = ("coque", "mât", "gréement", "bôme", "équipage", "nacelle", "autre")          # éléments de fardage proposés par la page

# ------------------------------------------------------------------------------------------------ plages habituelles
def longueur(d):
    """Longueur à la flottaison (m), ou None."""
    return d["coques"]["L"] if d["bateau"]["type"] == "multicoque" else d["coque"]["Lwl"]


def _fois(a, b, de):
    """Plage de a à b fois une autre valeur de la fiche ; None tant qu'elle est vide."""
    return lambda d, l: (a * x, b * x) if (x := de(d, l)) else None


def _coef(par_partie):
    """Plage qui dépend de l'élément de fardage : le premier mot de son nom."""
    return lambda d, l: next((p for n, p in par_partie.items() if (l["nom"] or "").startswith(n)), None)


def _envergure(d, l):
    """Tirant d'eau total de 0,15 à 0,26 fois la longueur, moins la profondeur du haut de l'appendice."""
    L = longueur(d)
    return (max(0.145 * L + l["z"], 0), 0.26 * L + l["z"]) if L and l["z"] is not None and l["role"] in ("quille", "dérive") else None


_L = lambda d, l: longueur(d)
_c, _v = (lambda k: lambda d, l: d["coque"][k]), (lambda k: lambda d, l: d["voiles"][k])
_cube = lambda a, b, rho: lambda d, l: (rho * (L / b) ** 3, rho * (L / a) ** 3) if (L := longueur(d)) else None
REELS = "bateaux réels de la base de référence"
DELFT, ORC_, FICHES = "série de Delft (Fossati, table 2.3, p. 23)", "ORC, VPP Documentation 2025", "bateaux de ce VPP"

# ------------------------------------------------------------------------------------------------ toutes les cases
_GV, _FOC, _SPI, _REGLAGES = "Mât et grand-voile", "Foc", "Spi", "Réglages permis"
FACULTATIFS = (_FOC, _SPI)
SPIS = ("asymétrique", "symétrique")
_CARENE, _VISQUEUX, _PLANANTE, _GZ = "Forme de la coque, sans appendices", "Frottement, forme, culot et vagues de mer", "Coque planante", "Redressement"
_CD = "ORC, table 5.11 : coque 0,816 (0,6 à 0,7 en soufflerie, Fossati, p. 124) ; mât avec sa voile 0,4 de face et 0,6 de côté, nu 0,8, dans un fourreau 0,15 (Day 2017) ; câbles 1,0, plus 0,2 pour des barres de flèche"
_PLACE, _DIMENSIONS, _REGLAGE, _PROFIL = "Place dans le bateau", "Dimensions", "Réglage : le VPP choisit le meilleur calage dans cette plage", "Profil"
PLACE = ("x", "y", "z", "cant", "rake", "calage")
_RUGOSITE = lambda groupe="": Champ("rugosité de la surface, en grains de sable équivalents", "µm", (1, 60), "1 : métal poli ; 60 : antifouling (Faltinsen, p. 31)", "0 : surface lisse", groupe, nul=True)
_GYR = lambda groupe="": Champ("rayon de giration en tangage / longueur, pour les vagues de mer", "", (0.20, 0.32), f"{ORC_}, table 6.2, p. 76", "0,25", groupe)

CHAMPS = {
    "bateau": dict(
        nom=Champ("nom du bateau", vide="« Mon bateau »", choix=("",)),
        type=Champ("type de bateau", choix=TYPES),
        masse=Champ("masse en navigation, équipage compris", "kg", _cube(5.6, 8.6, RHO_EAU), f"longueur / volume^(1/3) de 5,6 à 8,6 sur 19 {REELS}"),
        z_G=Champ("hauteur du centre de gravité au-dessus de l'eau", "m", signe=True),
        x_G=Champ("x du centre de gravité", "m", vide="au-dessus du centre de carène : assiette nulle à l'arrêt", signe=True),
        gite_max=Champ("gîte à ne pas dépasser, d'un côté ou de l'autre", "°", (15, 30), f"au-delà de 30°, l'ORC pénalise la gîte ({ORC_}, éq. 6.64)", "30°", pour="monocoque"),
        altitude=Champ("altitude de vol : ce dont le bateau monte sur ses foils", "m", vide="il ne vole pas"),
        assiette_vol=Champ("assiette en vol, positive étrave haute", "°", vide="0", signe=True),
        gite_foils=Champ("gîte en vol sur ses foils, positive sous le vent", "°", vide="0", signe=True, pour="multicoque"),
        entraxe=Champ("distance entre les axes des deux coques", "m", pour="multicoque"),
        part_redressement=Champ("part du redressement que l'équipage utilise", "", None, "1 : coque au vent à fleur d'eau (S2) ; moins : l'équipage garde une marge", "1", pour="multicoque"),
        bras=Champ("bras de redressement, coque au vent à fleur d'eau", "m", vide="calculé avec l'entraxe et le centre de gravité", pour="multicoque"),
        gite_vol=Champ("gîte à ce moment-là", "°", vide="calculée avec l'entraxe et le tirant d'eau", nul=True, pour="multicoque")),
    "voiles": dict(
        x=Champ("x du mât, à l'amure de la grand-voile", "m", _fois(0.56, 0.80, _L), f"0,56 à 0,80 × la flottaison sur 5 {FICHES}", groupe=_GV, signe=True),
        z=Champ("hauteur de l'amure de la grand-voile au-dessus de l'eau", "m", _fois(0.21, 0.29, _L), f"0,21 à 0,29 × la flottaison sur 5 {FICHES}", groupe=_GV),
        P=Champ("guindant P : hauteur de la grand-voile, le long du mât", "m", _fois(1.1, 1.5, _L), f"1,1 à 1,5 × la longueur sur 7 {REELS}", groupe=_GV),
        E=Champ("bordure E : longueur du bas de la grand-voile", "m", _fois(0.32, 0.54, _v("P")), f"0,32 à 0,42 × P sur 7 {REELS} ; 0,54 sur le Laser", groupe=_GV),
        MQW=Champ("largeur de la grand-voile au quart de sa hauteur", "m", _fois(0.75, 0.95, _v("E")), f"0,75 à 0,95 × E sur 5 {FICHES}", "chute droite", _GV),
        MHW=Champ("largeur à mi-hauteur", "m", _fois(0.50, 0.85, _v("E")), f"0,50 à 0,85 × E sur 5 {FICHES}", "chute droite", _GV),
        MTW=Champ("largeur aux trois quarts", "m", _fois(0.26, 0.66, _v("E")), f"0,26 à 0,66 × E sur 5 {FICHES}", "chute droite", _GV),
        MUW=Champ("largeur aux sept huitièmes", "m", _fois(0.12, 0.21, _v("E")), f"0,12 à 0,21 × E sur 3 {FICHES}, sans têtière large", "chute droite", _GV),
        MHB=Champ("largeur de la têtière, en haut", "m", _fois(0, 0.46, _v("E")), "0 pour une voile pointue ; 0,36 × E sur le Gunboat 48, 0,46 dans S2", "0, voile pointue", _GV, nul=True),
        quete=Champ("inclinaison du mât vers l'arrière", "°", (0, 11), "0 : mât vertical ; 11° : Laser", "0", _GV, signe=True),
        S_gv=Champ("vraie surface de la grand-voile", "m²", vide="celle du contour dessiné", groupe=_GV),
        I=Champ("hauteur I du foc, de son amure à sa tête", "m", _fois(0.84, 1.05, _v("P")), f"0,84 à 1,05 × P sur 7 {REELS}", groupe=_FOC),
        J=Champ("base J : du mât à l'amure du foc", "m", _fois(0.28, 0.40, _v("I")), f"0,28 à 0,40 × I sur 7 {REELS}", groupe=_FOC),
        LP=Champ("largeur LP du foc, de son écoute à l'étai", "m", _fois(0.8, 1.5, _v("J")), f"au plus 1,5 × J ({ORC_}, éq. 5.40) ; 0,8 sur le Gunboat 48", groupe=_FOC),
        z_foc=Champ("hauteur de l'amure du foc au-dessus de l'eau", "m", _fois(0.12, 0.15, _L), f"0,12 à 0,15 × la flottaison sur 4 {FICHES}", groupe=_FOC),
        z_ecoute=Champ("hauteur de l'écoute du foc au-dessus de l'eau", "m", _fois(1.0, 1.55, _v("z_foc")), f"1 à 1,55 × celle de l'amure sur 5 {FICHES}", groupe=_FOC),
        avance=Champ("avance de la tête du foc sur le mât, à cette hauteur", "m", vide="0, contre le mât", groupe=_FOC, nul=True),
        S_foc=Champ("vraie surface du foc", "m²", vide="celle du contour dessiné", groupe=_FOC),
        type_spi=Champ("type de spi : asymétrique, amuré dans l'axe ; symétrique, sur tangon", vide="asymétrique", groupe=_SPI, choix=SPIS),
        x_spi=Champ("x de l'amure du spi : bout-dehors ou bout du tangon", "m", _fois(1.0, 1.45, _L), f"1,06 à 1,44 × la flottaison sur 3 {FICHES}, bout-dehors compris", groupe=_SPI),
        z_spi=Champ("hauteur de l'amure du spi au-dessus de l'eau", "m", groupe=_SPI),
        z_tete_spi=Champ("hauteur de la tête du spi au-dessus de l'eau", "m", groupe=_SPI),
        SFL=Champ("bordure du spi : longueur du bas", "m", groupe=_SPI),
        SHW=Champ("largeur du spi à mi-hauteur", "m", _fois(0.75, 1.3, _v("SFL")), f"0,75 × la bordure par défaut ({ORC_}, éq. 5.15) ; jusqu'à 1,3 sur 3 {FICHES}", groupe=_SPI),
        S_spi=Champ("vraie surface du spi", "m²", vide="celle du contour dessiné", groupe=_SPI),
        reglable=Champ("gréement réglable en navigation", "", (0, 1), f"0 : ni pataras ni bastaques ; 1 : gréement entièrement réglable ({ORC_}, p. 41)", "0", _REGLAGES, nul=True),
        flat_min=Champ("flat le plus petit : voiles les plus plates", "", (0.42, 0.62), f"0,42 en soufflerie, 0,62 pour les spis ({ORC_}, p. 36 et 37)", "0,6", _REGLAGES),
        ris_min=Champ("ris le plus grand : dimensions des voiles réduites à cette part", "", (0.6, 1), "1 : pas de ris possible ; 0,6 : choix de ce VPP", "0,6", _REGLAGES)),
    "coque": dict(
        Lwl=Champ("longueur à la flottaison Lwl", "m", groupe=_CARENE),
        Bwl=Champ("largeur à la flottaison Bwl", "m", _fois(1 / 5.88, 1 / 2.73, _c("Lwl")), f"Lwl / Bwl de 2,73 à 5,88, {DELFT}", groupe=_CARENE),
        Tc=Champ("tirant d'eau de la coque seule Tc", "m", _fois(1 / 19.38, 1 / 2.46, _c("Bwl")), f"Bwl / Tc de 2,46 à 19,38, {DELFT}", groupe=_CARENE),
        volume=Champ("volume sous l'eau, sans appendices", "m³", _cube(4.34, 8.5, 1), f"Lwl / volume^(1/3) de 4,34 à 8,5, {DELFT}", "masse / 1025", _CARENE),
        x_avant=Champ("x de l'avant de la flottaison", "m", vide="Lwl : flottaison jusqu'au tableau", groupe=_CARENE),
        LCB=Champ("centre de carène LCB, depuis l'avant de la flottaison", "m", _fois(0.50, 0.582, _c("Lwl")), f"0 à 8,2 % de Lwl derrière le milieu, {DELFT}", groupe=_CARENE),
        LCF=Champ("centre de la surface de flottaison LCF, idem", "m", _fois(0.54, 0.60, _c("Lwl")), f"0,54 à 0,60 × Lwl ({ORC_}, table 6.2, p. 76)", groupe=_CARENE),
        Cp=Champ("coefficient prismatique Cp : volume / (maître-couple × Lwl)", "", (0.52, 0.60), DELFT, groupe=_CARENE),
        Cm=Champ("coefficient au maître Cm : maître-couple / (Bwl × Tc)", "", (0.65, 0.79), DELFT, groupe=_CARENE),
        Aw=Champ("surface de flottaison Aw", "m²", _fois(0.68, 0.72, lambda d, l: (d["coque"]["Lwl"] or 0) * (d["coque"]["Bwl"] or 0)), f"0,68 à 0,72 × Lwl × Bwl sur 4 {FICHES}", groupe=_CARENE),
        I_L=Champ("inertie de la flottaison en longueur", "m⁴", vide="estimée avec une flottaison en parabole : Aw × Lwl² / 20", groupe=_CARENE),
        S0=Champ("surface mouillée, coque droite", "m²", vide="formule de la série de Delft", groupe=_VISQUEUX),
        k=Champ("facteur de forme k", "", (0.05, 0.45), f"0,05 ({ORC_}, p. 58) ; 0,2 à 0,45 mesurés sur des coques rapides (Molland 1996, dans Faltinsen, p. 42)", "0,05", _VISQUEUX, nul=True),
        rugosite=_RUGOSITE(_VISQUEUX),
        A_tableau=Champ("partie du tableau sous l'eau, à l'arrêt", "m²", vide="0, tableau hors de l'eau", groupe=_VISQUEUX, nul=True),
        I0=Champ("intégrale de h²·C, pour le couple de lacet", "m³", vide="estimée avec une ligne de quille parabolique", groupe=_VISQUEUX),
        GYR=_GYR(_VISQUEUX),
        B=Champ("largeur au bouchain", "m", vide="largeur à la flottaison", groupe=_PLANANTE),
        beta=Champ("relevé de varangue : pente du V de la carène", "°", (10, 15), "vedettes rapides (Faltinsen, chap. 9)", "10°", _PLANANTE, nul=True),
        z_ref=Champ("hauteur du centre de gravité pour laquelle la courbe de redressement est tracée", "m", vide="celle du bateau : la courbe est prise telle quelle", groupe=_GZ, signe=True)),
    "coques": dict(
        L=Champ("longueur à la flottaison d'une coque", "m"),
        k=Champ("facteur de forme k", "", (0.05, 0.65), "0,2 à 0,65 mesurés sur des coques rapides et des catamarans (Molland 1996, dans Faltinsen, p. 42) ; 0,30 dans S2", nul=True),
        rugosite=_RUGOSITE(),
        k_vagues=Champ("vagues : ce que leur résistance gagne par degré d'étrave enfoncée", "%", vide="l'assiette ne change pas la résistance ; calculé par la mesure d'une coque en 3D", signe=True),
        k_tableau=Champ("tableau immergé : ce que son aire perd par degré d'étrave enfoncée", "%", vide="0 ; calculé par la mesure d'une coque en 3D", signe=True),
        GYR=_GYR(),
        x_etrave=Champ("x où s'applique la portance de la coque", "m", vide="la longueur : à l'étrave (S2)"),
        z_portance=Champ("hauteur du centre de carène, négative sous l'eau", "m", vide="la moitié du tirant d'eau", signe=True)),
    "fardage": dict(
        nom=Champ("élément", choix=("",)),
        h=Champ("hauteur", "m"), l_face=Champ("largeur vue de face", "m", nul=True), l_cote=Champ("longueur vue de côté", "m", nul=True),
        Cd_face=Champ("Cd de face", "", _coef({"coque": (0.6, 0.82), "mât": (0.15, 0.8), "gréement": (1.0, 1.2), "bôme": (0.8, 0.8), "équipage": (1.08, 1.08), "nacelle": (0.79, 0.79)}), _CD),
        Cd_cote=Champ("Cd de côté", "", _coef({"coque": (0.6, 0.82), "mât": (0.15, 0.8), "gréement": (1.0, 1.2), "bôme": (0.8, 0.8), "équipage": (1.08, 1.08), "nacelle": (1.05, 1.05)}), _CD),
        c_gite=Champ("part montrée en gîtant", "", _coef({"coque": (0.68, 0.75)}), "0,75 : ORC, éq. 5.29 ; 0,68 : Laser", "0", nul=True),
        x=Champ("x du centre", "m", signe=True), z=Champ("hauteur du centre, Zce", "m")),
    "appendices": dict(
        nom=Champ("nom", choix=("",)), role=Champ("rôle", choix=ROLES),
        x=Champ("x du bord d'attaque, en haut", "m", groupe=_PLACE, signe=True), y=Champ("y, positif sous le vent", "m", vide="0, dans l'axe", groupe=_PLACE, signe=True),
        z=Champ("z du haut, négatif sous l'eau", "m", groupe=_PLACE, signe=True),
        cant=Champ("cant : le bas part vers le vent", "°", vide="0", groupe=_PLACE, signe=True), rake=Champ("rake : le bas part vers l'avant", "°", vide="0", groupe=_PLACE, signe=True),
        calage=Champ("calage : le bord d'attaque part vers le vent", "°", vide="0", groupe=_PLACE, signe=True),
        c_haut=Champ("corde en haut", "m", groupe=_DIMENSIONS), c_bas=Champ("corde en bas", "m", _fois(0.45, 1, lambda d, l: l["c_haut"]), f"0,45 à 1 × la corde du haut sur les {FICHES}", groupe=_DIMENSIONS),
        b=Champ("envergure, du haut au bas", "m", _envergure, f"tirant d'eau total de 0,15 à 0,26 × la longueur sur 12 {REELS}", groupe=_DIMENSIONS),
        fleche=Champ("flèche, prise au quart de corde", "°", vide="0, ligne droite et verticale", groupe=_DIMENSIONS, signe=True),
        calage_min=Champ("calage réglable en navigation : de", "°", vide="calage fixe", groupe=_REGLAGE, signe=True, pour="foil"),
        calage_max=Champ("à", "°", vide="calage fixe", groupe=_REGLAGE, signe=True, pour="foil"),
        epaisseur=Champ("épaisseur / corde", "", lambda d, l: (0.10, 0.15) if l["role"] == "safran" else (0.09, 0.18), "0,12 à 0,15 pour un safran (Fossati, p. 69), 0,10 dans S2 ; au plus 0,18 (ORC, p. 58)", groupe=_PROFIL),
        k_miroir=Champ("effet miroir de la coque", "", (1, 2), "2 : la coque ferme le haut ; 1 : haut libre ou écarté de la coque (Faltinsen, p. 419)", groupe=_PROFIL),
        CL0=Champ("portance à incidence nulle CL0", "", (0, 0.71), "0 : profil symétrique ; 0,24 / 0,48 / 0,71 : NACA 2412 / 4412 / 6412 (XFOIL, S2)", "0, profil symétrique", _PROFIL, signe=True),
        cp_corde=Champ("place de la force sur la corde", "", (0.25, 0.70), "0,25 : profil symétrique ; 0,40 / 0,55 / 0,70 : NACA 2412 / 4412 / 6412 à CL = 0,35 (S2, profils minces)", "0,25", _PROFIL),
        e=Champ("facteur d'Oswald", "", (0.7, 1), "1 : portance répartie en ellipse ; 0,7 : S2", "1", _PROFIL),
        CD0=Champ("CD du profil, si tu le connais", "", (0.006, 0.010), "0,008 : NACA 2412 à Rn = 4 millions (S2)", "calculé par le frottement et la forme", _PROFIL),
        rugosite=_RUGOSITE(_PROFIL),
        moyeu=Champ("diamètre du moyeu de l'hélice, à l'arrière", "m", (0.1, 0.2), f"plafond de l'ORC, selon la longueur ({ORC_}, éq. 6.30)", groupe=_PROFIL, pour="embase"),
        pales=Champ("nombre de pales", "", (2, 4), "2 à 4", "2", _PROFIL, pour="embase"),
        helice=Champ("diamètre de l'hélice", "m", vide="sert seulement si elle est fixe", groupe=_PROFIL, pour="embase")),
    "equipage": dict(
        nom=Champ("groupe", choix=("",)), masse=Champ("masse", "kg", lambda d, l: (0.0, 25.8 * L**1.4262) if (L := longueur(d)) else None, f"au plus 25,8 × longueur^1,4262 kg pour tout l'équipage ({ORC_}, éq. 4.1, p. 23)"),
        x=Champ("x", "m", signe=True), y=Champ("y au rappel, négatif au vent", "m", signe=True), z=Champ("z", "m", signe=True)),
    "stabilite": dict(gite=Champ("gîte", "°", nul=True), GZ=Champ("bras de redressement GZ", "m", signe=True)),
    "charges": dict(
        charge=Champ("charge portée par la coque", "kg"), T=Champ("tirant d'eau", "m", lambda d, l: _fois(1 / (15.1 * 2.5), 1 / (7 * 1.5), _L)(d, l) if (l["charge"] or 0) > 0.5 * (d["bateau"]["masse"] or 0) else None, "demi-coques de longueur / largeur 7 à 15,1 et largeur / tirant d'eau 1,5 à 2,5 (Faltinsen, p. 43)"), S=Champ("surface mouillée", "m²"), A_maitre=Champ("maître-couple immergé", "m²"),
        A_tableau=Champ("tableau immergé", "m²", nul=True), x_carene=Champ("x du centre de carène", "m", signe=True), I_L=Champ("inertie de la flottaison en longueur", "m⁴", vide="estimée : flottaison en parabole")),
}
BULBE = dict(c_haut="longueur", b="hauteur", epaisseur="largeur / longueur")            # un bulbe n'a que ces dimensions
EMBASE = dict(c_haut="longueur de l'embase, dans le sens de l'eau", b="hauteur de l'embase, de la coque à l'axe de l'hélice", epaisseur="épaisseur / longueur de l'embase")
DEPLACEES = {("coque", "lcg"): ("bateau", "x_G")}                                        # cases des premières fiches, rangées ailleurs depuis
RETIREES = {("voiles", "jour")}                                          # case d'une ancienne version : une fiche qui l'a encore se lit, sans elle
UNIQUES, LISTES = ("bateau", "voiles", "coque", "coques"), ("fardage", "appendices", "equipage", "stabilite", "charges")
ONGLETS = dict(bateau="Bateau", equipage="Bateau", voiles="Voiles", fardage="Fardage", appendices="Appendices", coque="Coques", coques="Coques", stabilite="Coques", charges="Coques")
CHANGE = "changé dans la page"


def champs(feuille, d, ligne=None):
    """{grandeur : Champ} utiles : selon le type du bateau et, pour un appendice, selon son rôle."""
    tous, b = {k: c for k, c in CHAMPS[feuille].items() if c.pour in ("", d["bateau"]["type"], ligne and ligne.get("role"))}, d["bateau"]
    if feuille == "bateau" and (b["bras"] is not None if b["type"] == "multicoque" else len(d["stabilite"]) > 1 and d["coque"]["z_ref"] is None):
        tous["z_G"] = tous["z_G"]._replace(vide="sans effet, le redressement est donné dans l'onglet Coques" if b["type"] != "multicoque" else "sans effet, le bras de redressement est donné")
    if feuille == "voiles":                                                                 # un foc ou un spi dont aucune case n'est remplie n'existe pas
        tous = {k: c._replace(vide="pas de foc" if c.groupe == _FOC else "pas de spi") if c.groupe in FACULTATIFS and not c.vide and not commence(d, c.groupe) else c for k, c in tous.items()}
    if ligne and ligne.get("role") == "foil":
        tous["cant"] = tous["cant"]._replace(origine="90 : foil horizontal, son haut au bout sous le vent ; 0 : foil vertical")
        tous["calage"] = tous["calage"]._replace(titre="calage : positif, le foil porte plus vers le haut")
        tous["b"] = tous["b"]._replace(titre="envergure, d'un bout à l'autre", origine="")
    if ligne and ligne.get("role") == "bulbe":
        return {k: c._replace(titre=BULBE.get(k, c.titre), plage=(0.1, 0.25) if k == "epaisseur" else c.plage if k == "rugosite" else None, origine="au plus 0,25 (ORC, éq. 6.6)" if k == "epaisseur" else c.origine if k == "rugosite" else "") for k, c in tous.items() if k in ("nom", "role", *PLACE, *BULBE, "rugosite")}
    if ligne and ligne.get("role") == "embase":
        return {k: c._replace(titre=EMBASE.get(k, c.titre), plage=None if k in EMBASE else c.plage, origine="" if k in EMBASE else c.origine) for k, c in tous.items() if k in ("nom", "role", "x", "y", "z", *EMBASE, "moyeu", "pales", "helice")}
    return tous


def plage(champ, d, ligne=None):
    """(mini, maxi) habituels de cette case pour ce bateau, ou None."""
    return champ.plage(d, ligne) if callable(champ.plage) else champ.plage


def defaut(champ, v):
    """Ce qui ne va pas dans une case, en quelques mots ; vide si tout va bien."""
    if v is None or v == "":
        return "" if champ.vide else "à remplir"
    if champ.choix or champ.signe:
        return ""
    return "ne peut pas être négatif" if v < 0 else "ne peut pas être nul" if v == 0 and not champ.nul else ""


def hors_plage(champ, v, d, ligne=None):
    """True si la valeur sort de la plage habituelle, à 2 % près."""
    p = plage(champ, d, ligne) if isinstance(v, (int, float)) else None
    return bool(p) and not p[0] - 0.02 * abs(p[0]) <= v <= p[1] + 0.02 * abs(p[1])


def texte_plage(champ, d, ligne=None):
    """« 2,0 à 4,4 » ; vide sans plage."""
    p = plage(champ, d, ligne)
    a, b = ((nombre(float(f"{x:.2g}")) if x < 1000 else nombre(float(f"{x:.3g}"))) for x in p) if p else ("", "")
    return a if a == b else f"{a} à {b}"


def vierge():
    """Une fiche dont toutes les cases sont vides."""
    return {**{f: dict.fromkeys(CHAMPS[f]) for f in UNIQUES}, **{f: [] for f in LISTES}, "vagues": None, "dessin": {}, "methodes": {}, "sources": {f: {} for f in UNIQUES}}


def ligne_vierge(feuille, **valeurs):
    return {**dict.fromkeys(CHAMPS[feuille]), **valeurs}


def nom_libre(nom, lignes):
    """« safran », puis « safran 2 », « safran 3 »... : deux éléments n'ont jamais le même nom."""
    pris = {l["nom"] for l in lignes}
    return next(n for n in (nom, *(f"{nom} {k}" for k in range(2, 99))) if n not in pris)


def appliquer(d, saisies):
    """La fiche d, avec les valeurs écrites dans la page. saisies : même forme que d, sans ce qui ne se saisit pas."""
    r, propre = {**d, "sources": {**d["sources"]}}, lambda l: {k: None if v == "" else v for k, v in l.items()}
    for f in UNIQUES:
        r[f] = {**d[f], **propre(saisies[f])}
        r["sources"][f] = {**d["sources"][f], **{k: CHANGE for k, v in r[f].items() if v != d[f][k]}}
    for f in LISTES:
        r[f] = [{**l, **s, **({"source": CHANGE} if any(l[k] != v for k, v in s.items()) else {})} for l, s in zip(d[f], map(propre, saisies[f]))]
    return r


def commence(d, groupe):
    """Une case de ce groupe facultatif (foc, spi) est-elle remplie ?"""
    return any(d["voiles"][k] is not None for k, c in CHAMPS["voiles"].items() if c.groupe == groupe)


def manques(d, voilure="foc"):
    """{onglet : [ce qu'il reste à remplir ou à corriger]}. Vide : le VPP peut calculer."""
    r, b = {}, d["bateau"]
    multi = b["type"] == "multicoque"

    def noter(feuille, texte):
        r.setdefault(ONGLETS[feuille], []).append(texte)

    if not b["type"]:                                                                       # on ne sait pas encore quelles cases de coque demander
        noter("coque", "ses dimensions, une fois le type de bateau choisi")
    for f in ("bateau", "voiles", *(["coques" if multi else "coque"] if b["type"] else [])):
        for k, c in champs(f, d).items():
            if m := defaut(c, d[f][k]):
                noter(f, c.titre if m == "à remplir" else f"{c.titre} : {m}")
    for f in ("fardage", "appendices", "equipage", "charges" if multi else "stabilite"):
        for n, l in enumerate(d[f], start=1):
            vides = [c.titre if m == "à remplir" else f"{c.titre} {m}" for k, c in champs(f, d, l).items() if (m := defaut(c, l[k]))]
            if vides:
                noter(f, f"{l.get('nom') or f'ligne {n}'} : {', '.join(vides)}")
    if voilure == "spi" and not commence(d, _SPI):
        noter("voiles", "un spi, ou choisis « grand-voile et foc »")
    if not any(a["role"] in ("quille", "dérive", "safran", "foil") for a in d["appendices"]):
        noter("appendices", "une quille, une dérive ou un safran, pour s'opposer à la force des voiles")
    if b["altitude"]:
        x_G, foils = b["x_G"], [a for a in d["appendices"] if a["role"] == "foil" and None not in (a["calage_min"], a["calage_max"], a["x"])]
        if b["z_G"] is None:
            noter("bateau", "la hauteur du centre de gravité : en vol, c'est elle et la place des foils qui tiennent le bateau droit")
        if x_G is None or not (any(a["x"] >= x_G for a in foils) and any(a["x"] < x_G for a in foils)):
            noter("appendices", "pour voler, deux foils au calage réglable, l'un devant le centre de gravité, l'autre derrière")
    if multi and not d["charges"]:
        noter("charges", "au moins une charge, avec les dimensions de la coque enfoncée")
    for f in ("fardage", "appendices", "equipage"):
        noms = [l["nom"] for l in d[f] if l["nom"]]
        for n in sorted({n for n in noms if noms.count(n) > 1}):
            noter(f, f"« {n} » est déjà pris : un nom différent pour chaque ligne")
    return {o: r[o] for o in ("Bateau", "Voiles", "Fardage", "Appendices", "Coques") if o in r}


# ------------------------------------------------------------------------------------------------ classeur Excel
TITRES = {
    "bateau": "Données générales. Une case vide prend la valeur écrite dans la colonne « habituel, ou si vide ».",
    "voiles": "Dimensions des voiles. Le VPP dessine leurs contours et y mesure surface, centre et proportions.",
    "coque": "Monocoque : dimensions de la coque, sans appendices.", "coques": "Multicoque : deux coques identiques.",
    "charges": "Multicoque : une ligne par charge portée par une coque.",
    "vagues": "Multicoque : résistance de vagues d'une coque (N), une colonne par ligne de « charges ». Calculée par la théorie de Michell sur les vraies formes.",
    "stabilite": "Monocoque : bras de redressement. Sans lignes, il est calculé par la méthode de Delft avec la hauteur du centre de gravité.",
    "fardage": "Tout ce qui n'est pas une voile. Les surfaces sont calculées : hauteur × largeur vue de face, hauteur × longueur vue de côté.",
    "appendices": "Origine d'un appendice : son bord d'attaque, là où il sort de la coque. Bulbe : corde en haut = longueur, envergure = hauteur, épaisseur / corde = largeur / longueur. Embase d'hélice : corde en haut = longueur, envergure = hauteur jusqu'à l'axe de l'hélice.",
    "equipage": "Sa masse est déjà comptée dans la masse du bateau, équipage dans l'axe ; ici, sa place au rappel.",
    "methodes": "Méthodes choisies dans les menus de la page, quand elles diffèrent de celles que le VPP prend d'office.",
    "dessin": "Contours pour le dessin seulement. vue : côté (x, z), face (y, z) ou dessus (x, y). Donner la moitié y ≥ 0 ; le dessin fait l'autre.",
}
_TITRE = lambda k, c: f"{c.titre} ({c.unite}) [{k}]" if c.unite else f"{c.titre} [{k}]"          # le code entre crochets est ce que « lire » reconnaît : le libellé peut changer sans rendre illisibles les fiches déjà enregistrées
_code = lambda titre: m[1] if (m := re.search(r"\[(\w+)\]\s*$", str(titre))) else None
_LIGNE_DESSIN = ("partie", "vue", "x (m)", "y (m)", "z (m)")


def arrondi(v):
    """5 chiffres significatifs : assez pour le calcul, lisible dans une case."""
    return float(f"{v:.5g}") if isinstance(v, float) else v


def ecrire(d):
    """La fiche en classeur Excel : contenu du fichier."""
    feuilles = {}
    for f in UNIQUES:
        utiles = [(k, c) for k, c in CHAMPS[f].items() if c.pour in ("", d["bateau"]["type"])]
        if f not in ("coque", "coques") or any(v is not None for v in d[f].values()):
            feuilles[f] = ("grandeur", "valeur", "habituel, ou si vide", "source"), [
                (_TITRE(k, c), d[f][k], " ; ".join(filter(None, (texte_plage(c, d), c.origine, c.vide and f"vide : {c.vide}"))), d["sources"][f].get(k)) for k, c in utiles]
    for f in LISTES:
        if d[f]:
            feuilles[f] = (*(_TITRE(k, c) for k, c in CHAMPS[f].items()), "source"), [(*(l[k] for k in CHAMPS[f]), l.get("source")) for l in d[f]]
    if d["vagues"]:
        feuilles["vagues"] = ("vitesse (nds)", *(f"{l['charge']:g} kg" for l in d["charges"])), list(zip(d["vagues"]["vitesses"], *d["vagues"]["R"]))
    if d["methodes"]:
        feuilles["methodes"] = ("élément", "composante", "méthode"), [(*k, m) for k, m in d["methodes"].items()]
    if d["dessin"]:
        feuilles["dessin"] = _LIGNE_DESSIN, [(partie, vue, *p) for (vue, partie), points in d["dessin"].items() for p in points]
    police, wb, sortie = lambda **k: Font(name="Segoe UI", size=10, **k), Workbook(), BytesIO()
    wb.remove(wb.active)
    for nom, (entetes, lignes) in feuilles.items():
        ws = wb.create_sheet(nom)
        ws["A1"], ws["A1"].font = TITRES[nom], police(italic=True, color="5B6B7A")
        for j, t in enumerate(entetes, start=1):
            c = ws.cell(3, j, t)
            c.font, c.fill, c.alignment = police(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="0B2545"), Alignment(vertical="top", wrap_text=True)
            ws.column_dimensions[get_column_letter(j)].width = 60 if t in ("source", "grandeur", "habituel, ou si vide") else 22 if j == 1 else 14
        for i, ligne in enumerate(lignes, start=4):
            for j, v in enumerate(ligne, start=1):
                c = ws.cell(i, j, arrondi(v))
                c.font, c.alignment = police(color="0B1F33"), Alignment(vertical="top", wrap_text=True)
                if isinstance(v, (int, float)) or entetes[j - 1] == "valeur":
                    c.fill = PatternFill("solid", fgColor="EEF3F8")
        ws.freeze_panes = "A4"
    wb.save(sortie)
    return sortie.getvalue()


def _valeur(v, champ, ou):
    """Contenu d'une case Excel : nombre ou texte ; « 1,5 » écrit en texte est compris."""
    if v is None or v == "":
        return None
    if champ.choix:
        v = str(v).strip()
        if len(champ.choix) > 1 and v not in champ.choix:
            raise ErreurFiche(f"{ou} : « {v} » n'est pas permis. Au choix : {', '.join(champ.choix)}.")
        return v
    try:
        return float(v.replace(",", ".") if isinstance(v, str) else v)
    except ValueError:
        raise ErreurFiche(f"{ou} : nombre attendu, lu « {v} ».") from None


def lire(source):
    """La fiche écrite dans un classeur. source : chemin du fichier, ou son contenu."""
    classeur, d = load_workbook(BytesIO(source) if isinstance(source, (bytes, bytearray)) else source, data_only=True, read_only=True), vierge()
    if "bateau" not in classeur.sheetnames:
        raise ErreurFiche(f"Feuille « bateau » absente. Feuilles lues : {', '.join(classeur.sheetnames)}.")

    def lignes(feuille, premiere):
        """[(numéro, {entête : valeur})]. L'en-tête est la ligne dont la première case vaut « premiere », ou porte ce code."""
        noms, trouvees = None, []
        for n, l in enumerate(classeur[feuille].iter_rows(values_only=True), start=1):
            if noms is None:
                noms = [str(c).strip() if c is not None else "" for c in l] if l and premiere in (l[0], _code(l[0])) else None
            elif any(c is not None for c in l):
                trouvees.append((n, dict(zip(noms, l))))
        if noms is None:
            raise ErreurFiche(f"Feuille « {feuille} » : aucune ligne ne commence par « {premiere} ».")
        return trouvees

    for f in classeur.sheetnames:
        ou = lambda n, t: f"Feuille « {f} », ligne {n}, « {t} »"
        if f in UNIQUES:
            for n, l in lignes(f, "grandeur"):
                if l["grandeur"] is None:
                    continue
                if (f, _code(l["grandeur"])) in RETIREES:
                    continue
                g, k = DEPLACEES.get((f, _code(l["grandeur"])), (f, _code(l["grandeur"])))
                if k not in CHAMPS[g]:
                    raise ErreurFiche(f"{ou(n, l['grandeur'])} : grandeur inconnue. Garde le code entre crochets et ne change que la colonne « valeur ».")
                if (v := _valeur(l["valeur"], CHAMPS[g][k], ou(n, l["grandeur"]))) is not None or g == f:
                    d[g][k], d["sources"][g][k] = v, l.get("source") or ""
        elif f in LISTES:
            for n, l in lignes(f, next(iter(CHAMPS[f]))):
                if inconnues := [t for t in l if t not in ("", "source") and _code(t) not in CHAMPS[f]]:
                    raise ErreurFiche(f"Feuille « {f} » : colonne « {inconnues[0]} » inconnue. Garde les codes entre crochets de la ligne des titres.")
                d[f].append(ligne_vierge(f, source=l.get("source") or "", **{_code(t): _valeur(v, CHAMPS[f][_code(t)], ou(n, t)) for t, v in l.items() if _code(t)}))          # une colonne absente est une case vide
        elif f == "vagues":
            points = [[_valeur(v, Champ("nombre"), ou(n, t)) for t, v in l.items() if t] for n, l in lignes(f, "vitesse (nds)")]
            d["vagues"] = {"vitesses": [p[0] for p in points], "R": [list(r) for r in zip(*(p[1:] for p in points))]}
        elif f == "methodes":
            d["methodes"] = {(l["élément"], l["composante"]): l["méthode"] for _, l in lignes(f, "élément")}
        elif f == "dessin":
            for n, l in lignes(f, "partie"):
                if l["vue"] not in ("côté", "face", "dessus"):
                    raise ErreurFiche(f"{ou(n, 'vue')} : « {l['vue']} » inconnue. Vues possibles : côté, face, dessus.")
                d["dessin"].setdefault((l["vue"], l["partie"]), []).append(tuple(_valeur(l[t], Champ(t), ou(n, t)) or 0.0 for t in _LIGNE_DESSIN[2:]))
    if d["vagues"] and len(d["vagues"]["R"]) != len(d["charges"]):
        raise ErreurFiche(f"Feuille « vagues » : {len(d['vagues']['R'])} colonnes de résistance pour {len(d['charges'])} charges.")
    return d
