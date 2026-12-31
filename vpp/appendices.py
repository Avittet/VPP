# -*- coding: utf-8 -*-
"""Quille, dérive, safran, bulbe, foil. Formules d'abord, une par composante, puis l'élément qui les place dans le bateau."""
from math import atan2, inf, tan

from .frottement import APPENDICE_ORC, FORME_BULBE, FORME_HOERNER, FORME_ORC, METHODES, RHO, RUGOSITE
from .methode import Composante, Methode
from .reperes import DEG, G, NU_EAU, RHO_EAU, torseur_dans_route
from .sources import BEAVER, COURS, DAY, DAY_2019, EXCEL, FALTINSEN, HOERNER, JONES, KEUNING_1998, KEUNING_2003, KEUNING_2007, KEUNING_2009, ORC, WHICKER
from .tables import Courbe, colonne

_V, _S, _CL = ("m/s", 3.6, "vitesse de l'eau sur l'appendice"), ("m²", 1.69, "surface d'un côté"), ("", 0.2, "coefficient de portance")
_INCIDENCE = "degrés", 3.0, "angle entre l'eau et la corde"
_AR_EFF = lambda exemple: ("", exemple, "allongement effectif, effet miroir compris")
_FLECHE = ("degrés", 14.7, "flèche de la ligne au quart de corde")

# ------------------------------------------------------------------------------------------------ dimensions
ALLONGEMENT = Methode(
    "Allongement et effet miroir", "théorie", f"définition ; gouvernail image : {FALTINSEN}, p. 419", "si la coque ferme le haut de l'appendice, l'eau s'écoule comme autour d'une aile deux fois plus longue : l'appendice et son reflet", dict(
        b=("m", 1.90, "envergure, du haut au bas"), c_haut=("m", 1.00, "corde en haut"), c_bas=("m", 0.78, "corde en bas"),
        k_miroir=("", 2.0, "effet miroir : 2 si la coque ferme le haut ; 1 si le haut est libre, crève la surface ou est écarté de la coque")), """
    S      = b * (c_haut + c_bas)/2         # m² ; surface d'un côté
    corde  = S/b                            # m  ; corde moyenne
    AR     = b**2/S                         #    ; allongement géométrique : envergure² / surface
    AR_eff = k_miroir * AR                  #    ; allongement effectif ; celui des formules de portance
""", "2 est un maximum : la vraie valeur baisse si la coque est étroite, si un jour existe, ou près de la surface de l'eau", [("k_miroir", 1, 2, "effet miroir")])

CENTRE_KEUNING = Methode(
    "43 % du tirant d'eau, au quart de corde", "bassin de carène", f"{KEUNING_2003} ; {DAY}, p. 20", "place de la force déduite des couples mesurés en bassin sur la série de Delft", dict(
        profondeur=("m", 0.40, "profondeur du haut de l'appendice sous l'eau"), b=("m", 1.90, "envergure"), cant=("degrés", 0.0, "inclinaison"), c_haut=("m", 1.00, "corde en haut"), fleche=_FLECHE), """
    tirant = profondeur + b*cos(radians(cant))                                        # m ; profondeur du bas de l'appendice
    s_cp   = max(0, 0.43*tirant - profondeur) / max(cos(radians(cant)), 0.1)           # m ; distance du haut de l'appendice à sa force ; le long de l'envergure
    x_cp   = 0.25*c_haut + s_cp*tan(radians(fleche))                                   # m ; de son bord d'attaque en haut à sa force, vers l'arrière
""", "appendice sous une coque de monocoque, écoulement attaché", [("abs(cant)", 0, 45, "inclinaison (degrés)")])
CENTRE_MILIEU = Methode(
    "Milieu de l'envergure", "théorie", "théorie des profils minces et ligne portante (S2)", "répartition symétrique de la portance entre l'emplanture et le bout ; quart de corde pour un profil symétrique, plus en arrière s'il est cambré", dict(
        b=("m", 1.50, "envergure"), corde=("m", 0.67, "corde moyenne"), cp_corde=("", 0.40, "place de la force sur la corde, depuis le bord d'attaque : 0,25 pour un profil symétrique"), fleche=_FLECHE), """
    s_cp = b/2                                                # m ; distance du haut de l'appendice à sa force ; le long de l'envergure
    x_cp = cp_corde*corde + s_cp*tan(radians(fleche))         # m ; de son bord d'attaque en haut à sa force, vers l'arrière
""", "sans effet miroir ; avec lui, la force remonte un peu vers la coque")

# ------------------------------------------------------------------------------------------------ portance
WHICKER_FEHLNER = Methode(
    "Whicker-Fehlner", "soufflerie", f"{WHICKER} ; reprise par {KEUNING_2009}", "essais en soufflerie de neuf gouvernails de faible allongement, jusqu'au décrochage, à des nombres de Reynolds de 1 à 3 millions", dict(
        incidence=_INCIDENCE, AR_eff=_AR_EFF(2.8), fleche=_FLECHE), """
    pente = 5.7*AR_eff / (1.8 + cos(radians(fleche)) * sqrt(AR_eff**2/cos(radians(fleche))**4 + 4))   # par radian ; portance gagnée par radian d'incidence
    CL    = pente * radians(incidence)                                                                #            ; coefficient de portance
""", "profil symétrique, écoulement attaché ; au-delà des allongements essayés, la formule rejoint la ligne portante à 10 % près", [("AR_eff", 1, 3, "allongement effectif des gouvernails essayés"), ("abs(incidence)", 0, 12, "incidence (degrés)")])
LIGNE_PORTANTE = Methode(
    "Ligne portante", "théorie", f"Prandtl ; {FALTINSEN}, éq. 6.130, p. 196-197 (S2)", "calcul d'une aile longue et étroite dans un fluide parfait, avec une portance répartie en ellipse", dict(
        incidence=_INCIDENCE, AR_eff=_AR_EFF(8.0), CL0=("", 0.0, "portance du profil à incidence nulle : 0 s'il est symétrique")), """
    CL = (CL0 + 2*pi*radians(incidence)) / (1 + 2/AR_eff)       #  ; coefficient de portance
""", "grand allongement, écoulement attaché ; la portance est surestimée de 10 % à un allongement de 4, de 20 % à 2", [("AR_eff", 4, inf, "allongement effectif"), ("abs(incidence)", 0, 12, "incidence (degrés)")])
AILE_TRES_COURTE = Methode(
    "Aile très courte (Jones)", "théorie", JONES, "théorie des corps élancés : l'aile dévie l'eau tranche après tranche, sans bord de fuite", dict(incidence=_INCIDENCE, AR_eff=_AR_EFF(0.8)), """
    CL = pi/2 * AR_eff * radians(incidence)       #  ; coefficient de portance ; aile bien plus longue que large
""", "petits angles ; au-delà, des tourbillons ajoutent de la portance", [("AR_eff", 0, 1, "allongement effectif"), ("abs(incidence)", 0, 8, "incidence (degrés)")])

COQUE_SUR_APPENDICE = Methode(
    "Effet de la coque et de la gîte", "bassin de carène", f"{KEUNING_2009}, d'après {DAY}, éq. 11 et 12", "série de Delft : rapport entre la portance mesurée sur la maquette entière et celle de Whicker-Fehlner, avec plusieurs quilles, à plat puis gîtée", dict(
        Tc=("m", 0.40, "tirant d'eau de la coque seule"), b=("m", 1.90, "envergure de l'appendice"), Bwl=("m", 3.18, "largeur à la flottaison"), gite=("degrés", 20.0, "gîte")), """
    c_coque  = 1 + 1.80*Tc/b                               #         ; la coque porte avec l'appendice
    c_gite   = 1 - 0.382*radians(gite)                     #         ; l'appendice se rapproche de la surface
    facteur  = c_coque * c_gite / cos(radians(gite))       #         ; facteur sur la portance ; 1/cos(gîte) car l'incidence contient déjà la gîte
    derive_0 = (0.405*Bwl/Tc*radians(gite))**2             # degrés  ; angle de dérive sans portance, car la coque gîtée est dissymétrique ; retiré de l'incidence
""", "monocoque ; appendice sous la coque", [("gite", 0, 30, "gîte (degrés)")])
SILLAGE_QUILLE = Methode(
    "Sillage de la quille sur le safran", "bassin de carène", f"{KEUNING_2007}, d'après {DAY}, éq. 12 ; coefficient 0,1365 : {EXCEL}", "efforts mesurés séparément sur la quille et sur le safran d'une maquette tirée en dérapage, à Delft", dict(
        CL_quille=("", 0.20, "coefficient de portance de la quille"), AR_quille=("", 3.04, "allongement effectif de la quille")), """
    deviation = degrees(0.1365 * sqrt(max(CL_quille, 0)/AR_quille))    # degrés ; angle dont la quille dévie l'eau ; retiré de l'incidence du safran
    k_vitesse = 0.9                                                    #        ; vitesse de l'eau sur le safran / vitesse du bateau
""", "un safran derrière une quille, à la distance habituelle ; Fossati (p. 72) cite 0,8 pour la vitesse")

# ------------------------------------------------------------------------------------------------ traînée
PROFIL_DONNE = Methode("CD du profil, donné par la fiche", "valeur donnée", "ta fiche, feuille « appendices », colonne CD0", "à lire sur une polaire de profil (XFOIL, essais), au bon nombre de Reynolds", dict(V=_V, S=_S, CD_profil=("", 0.008, "coefficient de traînée du profil, frottement et forme"), rho=RHO), """
    R = 0.5*rho*V**2 * S*CD_profil        # N ; traînée de profil ; frottement et forme ensemble
""")
PORTANCE_SUR_PROFIL = Methode(
    "Effet de la portance sur le profil, ORC", "calcul d'un profil", f"{ORC}, éq. 6.7, p. 59", "calcul XFOIL du profil NACA 64-014 à Rn = 2 millions, dont l'ORC a tiré une parabole", dict(V=_V, S=_S, CL=_CL, rho=RHO), """
    CDv = 0.0016*min(abs(CL), 0.5) + 0.0032*min(abs(CL), 0.5)**2     #   ; éq. 6.7, plafonnée à CL = 0,5 par l'ORC
    R   = 0.5*rho*V**2 * S*CDv                                       # N ; traînée visqueuse due à la portance ; la couche limite s'épaissit quand le profil porte
""", "ce profil et ce nombre de Reynolds", [("abs(CL)", 0, 0.5, "coefficient de portance")])
INDUITE = Methode(
    "Ligne portante, appendice par appendice", "théorie", f"Prandtl ; {FALTINSEN}, p. 198-199 (S2) ; {DAY}, éq. 16", "l'eau passe d'une face à l'autre par le bout de l'aile : le tourbillon laissé derrière coûte de la traînée", dict(
        V=_V, S=_S, CL=_CL, AR_eff=_AR_EFF(4.27), e=("", 1.0, "facteur d'Oswald : 1 pour une répartition elliptique, moins sinon"), rho=RHO), """
    CDi = CL**2 / (pi*AR_eff*e)           #   ; coefficient de traînée induite
    Ri  = 0.5*rho*V**2 * S*CDi            # N ; traînée induite
""", "ne compte ni la coque ni les vagues que fait la portance", [("AR_eff", 2, inf, "allongement effectif")])

_GITES_T = (-10, 0, 10, 20, 30)           # la ligne de -10° répète celle de 10° : la courbe est plate à gîte nulle
_T = ((4.4892, -4.8454, 0.0294, -0.0176, 1.4231, -1.2971), (3.7455, -3.6246, 0.0589, -0.0296, 1.2306, -0.7256), (4.4892, -4.8454, 0.0294, -0.0176, 1.4231, -1.2971),
      (3.9592, -3.9804, 0.0283, -0.0075, 1.5450, -1.5622), (3.4891, -2.9577, 0.0250, -0.0272, 1.4744, -1.3499))
TIRANT_EFFECTIF = Methode(
    "Tirant d'eau effectif de Keuning, bateau entier", "bassin de carène", f"{KEUNING_1998} ; {COURS}, voiliers, p. 10-11 ; Fossati, éq. 4.10, p. 77",
    "série de Delft avec quille et safran, tirée en dérapage à 0, 10, 20 et 30° de gîte ; la traînée due à la portance a donné la hauteur de l'aile équivalente", dict(
        V=("m/s", 4.0, "vitesse du bateau"), gite=("degrés", 20.0, "gîte"), T=("m", 2.30, "tirant d'eau total"), Tc=("m", 0.40, "tirant d'eau de la coque seule"), Bwl=("m", 3.18, "largeur à la flottaison"),
        Lwl=("m", 11.9, "longueur à la flottaison"), effilement=("", 0.78, "corde du bas / corde du haut de la quille"), F=("N", 6000.0, "force antidérive, perpendiculaire à la quille"), g=("m/s²", 9.81, "pesanteur"), rho=RHO), """
    Fn  = V / sqrt(g*Lwl)                                                                                   #   ; nombre de Froude
    p   = min(abs(gite), 30)                                                                                # degrés ; gîte retenue
    T_e = T * (t0(p)*Tc/T + t1(p)*(Tc/T)**2 + t2(p)*Bwl/Tc + t3(p)*effilement) * (t4(p) + t5(p)*Fn)         # m ; tirant d'eau effectif : hauteur de l'aile elliptique équivalente
    Ri  = F**2 / (pi * 0.5*rho*V**2 * T_e**2)                                                               # N ; traînée induite ; coque, quille et safran ensemble
""", "monocoque de la série de Delft, une quille et un safran, barre dans l'axe", [("Fn", 0, 0.6, "nombre de Froude"), ("abs(gite)", 0, 30, "gîte (degrés)")],
    **{f"t{j}": Courbe(_GITES_T, c, f"Coefficient t{j} selon la gîte", f"{COURS}, voiliers, p. 11", lisse=True) for j, c in enumerate(zip(*_T))})

# ------------------------------------------------------------------------------------------------ foils : la surface de l'eau est proche
_H, _CORDE, _G = ("m", 0.457, "profondeur du milieu du foil"), ("m", 0.105, "corde moyenne"), ("m/s²", G, "pesanteur")
SURFACE_LIBRE = Methode(
    "Faltinsen, grande vitesse", "théorie", f"{FALTINSEN}, éq. 6.144, 6.151 et 6.152, p. 200 à 202", "à grande vitesse, la surface laisse filer l'eau que le foil dévie : tout se passe comme si un reflet du foil, juste au-dessus, déviait l'eau dans le même sens que lui", dict(
        V=("m/s", 6.1, "vitesse du bateau"), h=_H, corde=_CORDE, b=("m", 0.986, "envergure"), AR_eff=_AR_EFF(9.43), g=_G), """
    k_surface  = (1 + 16*(h/corde)**2) / (2 + 16*(h/corde)**2)                                #  ; part de la portance que garde le profil ; 1 en profondeur, 1/2 à la surface, éq. 6.144
    lam        = 2*h/b                                                                        #  ; profondeur / demi-envergure
    m          = 1/(1 + lam**2)                                                               #  ; carré du module des intégrales elliptiques K et E de l'éq. 6.152
    w(theta)   = m*sin(theta)**2/sqrt(1 - m*sin(theta)**2)                                    #  ; K − E, écrite comme une seule intégrale
    sigma      = 1 - 4/pi*lam*sqrt(1 + lam**2) * integrale(w(theta), theta, 0, pi/2)          #  ; traînée induite en plus, éq. 6.151 : 0 en profondeur, 1 à la surface
    AR_surface = AR_eff/(1 + sigma)                                                           #  ; allongement effectif qui reste au foil
""", "foil horizontal, portance répartie en ellipse, ni air aspiré ni cavitation ; vérifié sur les foils de Moth de Beaver et Zseleczky", [("V/sqrt(g*corde)", 5, inf, "V / √(g·corde) ; plus de 10 pour Faltinsen"), ("h/corde", 0.5, inf, "profondeur / corde")])
VAGUES_DU_FOIL = Methode(
    "Hoerner, coefficient mesuré sur des foils de Moth", "bassin de carène", f"{BEAVER}, p. 9, d'après {HOERNER}", "cinq foils en T tirés à quatre profondeurs : ce que la traînée perd quand le foil descend ; 0,022 à 0,039 selon le foil, la moitié de la valeur de Hoerner", dict(
        V=_V, S=_S, CL=_CL, h=_H, corde=_CORDE, rho=RHO), """
    CDw = 0.027 * CL**2 * corde/h      #   ; coefficient de traînée de vagues
    R   = 0.5*rho*V**2 * S*CDw         # N ; traînée des vagues que fait le foil
""", "foils de Moth à 12 nds ; la mesure contient aussi un peu de la traînée induite due à la surface", [("h/corde", 1.4, 6, "profondeur / corde")])
VAGUES_DU_FOIL_LONG = Methode(
    "Faltinsen, foil infiniment long", "théorie", f"{FALTINSEN}, éq. 6.148, p. 201", "énergie des vagues que laisse un tourbillon avançant sous la surface", dict(V=_V, S=_S, CL=_CL, h=_H, corde=_CORDE, g=_G, rho=RHO), """
    Fnh = V/sqrt(g*h)                                        #   ; nombre de Froude sur la profondeur
    CDw = 0.5*CL**2/Fnh**2 * corde/h * exp(-2/Fnh**2)        #   ; coefficient de traînée de vagues
    R   = 0.5*rho*V**2 * S*CDw                               # N ; traînée des vagues que fait le foil
""", "foil horizontal, bien plus long que profond ; deux fois la mesure sur un Moth", [("h/corde", 0.5, inf, "profondeur / corde")])
GERBE = Methode(
    "Gerbe mesurée sur des mâts de foil", "bassin de carène", f"{BEAVER}, p. 8, d'après {HOERNER}", "mâts de foil tirés à deux profondeurs : la traînée qui reste quand la partie sous l'eau s'annule ; 0,26 à 0,38 selon le mât, 0,24 pour Hoerner", dict(
        V=_V, t=("m", 0.0165, "épaisseur maximale"), rho=RHO), """
    R = 0.32 * 0.5*rho*V**2 * t**2        # N ; gerbe et vagues d'un appendice qui perce la surface
""", "appendice à peu près vertical, dans le sens de l'eau")

JONCTION = Methode(
    "Jonction de deux ailes, Hoerner", "soufflerie", f"{DAY_2019}, éq. 5, p. 10, d'après {HOERNER}, p. 8-11", "traînée mesurée en plus là où deux ailes se croisent : l'eau ralentie contre chacune s'y rencontre et décolle. Elle sert ici pour un appendice qui sort de la coque", dict(
        V=_V, epaisseur=("", 0.13, "épaisseur / corde"), t_haut=("m", 0.13, "épaisseur maximale en haut"), rho=RHO), """
    CDt = max(17*epaisseur**2 - 0.05, 0)        #   ; coefficient de traînée rapporté à l'épaisseur au carré
    R   = 0.5*rho*V**2 * t_haut**2 * CDt        # N ; traînée de jonction
""", "deux ailes qui se croisent à angle droit, sans raccord arrondi ; contre une coque, ordre de grandeur", [("epaisseur", 0.054, 0.4, "épaisseur / corde")])

_EMBASE = dict(V=_V, e_embase=("m", 0.06, "épaisseur de l'embase ; ST1 dans la jauge"), b=("m", 0.35, "hauteur de l'embase, de la coque à l'axe de l'hélice ; ST5"), moyeu=("m", 0.14, "diamètre du moyeu, à l'arrière ; ST4"),
               pales=("", 2.0, "nombre de pales"), helice=("m", 0.45, "diamètre de l'hélice ; PRD"), part=("", 1.0, "part de l'embase sous l'eau"), rho=RHO)
_JAUGE = "surfaces équivalentes fixées par la jauge pour chaque type d'installation, sans dire d'où viennent les coefficients"
EMBASE_REPLIABLE = Methode("Embase et hélice repliable, ORC", "règle de jauge", f"{ORC}, éq. 6.16 et 6.24 à 6.26, p. 61-63", _JAUGE, {k: v for k, v in _EMBASE.items() if k != "helice"}, """
    PIPA = 0.06*e_embase*(b - 0.5*moyeu) + (0.36 + 0.02*pales)*(0.8*moyeu)**2        # m² ; surface équivalente ; 0,40, 0,42 ou 0,44 pour 2, 3 ou 4 pales
    R    = 0.5*rho*V**2 * 0.81*PIPA * part                                           # N  ; traînée de l'embase et de son hélice, éq. 6.16
""", "embase sous la coque, hélice repliable ou en drapeau, qui ne pousse pas", [("moyeu", 0.1, 0.2, "diamètre du moyeu (m), éq. 6.30"), ("pales", 2, 4, "nombre de pales")])
EMBASE_FIXE = Methode("Embase et hélice fixe, ORC", "règle de jauge", f"{ORC}, éq. 6.16 et 6.27 à 6.29, p. 61-63", _JAUGE, _EMBASE, """
    PIPA = 0.06*e_embase*(b - 0.5*moyeu) + K_PALES(pales)*helice**2                  # m² ; surface équivalente
    R    = 0.5*rho*V**2 * 0.81*PIPA * part                                           # N  ; traînée de l'embase et de son hélice, éq. 6.16
""", "embase sous la coque, hélice fixe, bloquée", [("pales", 2, 4, "nombre de pales")], K_PALES=Courbe((2, 3, 4), (0.10, 0.12, 0.144), "Coefficient selon le nombre de pales", f"{ORC}, éq. 6.27 à 6.29"))

SURFACE_BULBE = Methode("Surface d'un bulbe", "règle de jauge", f"{ORC}, § 4.2.6, p. 27", "surface d'un corps allongé de même longueur, largeur et hauteur", dict(
    longueur=("m", 2.0, "longueur"), largeur=("m", 0.36, "largeur"), hauteur=("m", 0.36, "hauteur")), """
    S = 1.10 * (largeur + hauteur) * longueur        # m² ; surface mouillée
""")

TABLE_APPENDICE = Methode("Table importée", "fichier importé", "ton fichier CSV", "valeurs d'un autre logiciel, lues à l'incidence de l'appendice", dict(
    V=_V, S=_S, CL_table=("", 0.3, "portance lue dans la table"), CD_table=("", 0.02, "traînée lue dans la table, profil et induite"), rho=RHO), """
    CL = CL_table                         #   ; coefficient de portance
    D  = 0.5*rho*V**2 * S*CD_table        # N ; traînée
""")
FORCES_APPENDICE = Methode("Forces d'un appendice", "théorie", "définition de CL (S2)", "la portance est perpendiculaire à l'eau, la traînée est dans son sens ; on les projette sur l'appendice", dict(
    V=_V, angle=("degrés", 3.0, "angle entre l'eau et la corde, sans correction"), S=_S, CL=_CL, D=("N", 120.0, "traînée, toutes composantes"), rho=RHO), """
    L       = 0.5*rho*V**2 * S*CL                                       # N ; portance
    F_avant = L*sin(radians(angle)) - D*cos(radians(angle))             # N ; force le long de la corde, vers l'avant
    F_cote  = L*cos(radians(angle)) + D*sin(radians(angle))             # N ; force perpendiculaire à l'appendice ; vers le vent
""")

DEFAUTS = dict(fleche=0.0, epaisseur=0.12, k_miroir=2.0, CL0=0.0, cp_corde=0.25, e=1.0, CD0=0.0, rugosite=0.0, moyeu=0.0, pales=2.0, helice=0.0)          # dimensions non données ; dans la fiche, épaisseur et effet miroir sont à remplir
ROLES = ("quille", "dérive", "safran", "bulbe", "foil", "embase")
SANS_PORTANCE = ("bulbe", "embase")


class Appendice:
    """Une surface droite, dans son repère : origine au bord d'attaque de la cale basse, corde vers -x, envergure vers -z.

    Foil : la portance, CL0 et le calage sont comptés positifs vers le haut, que son bout soit au vent (cant positif) ou sous le vent (cant négatif).
    reglage : (mini, maxi) de son calage (rad) si l'équipage le règle ; avant : devant le centre de gravité ; cote : multicoque, 1 sous le vent, -1 au vent. perce : l'appendice peut sortir de l'eau, en vol.

    dimensions : c_haut, c_bas, b et celles de DEFAUTS ; pour un bulbe, c_haut, b et epaisseur sont sa longueur, sa hauteur et sa largeur / longueur ; pour une embase d'hélice,
    sa longueur, sa hauteur jusqu'à l'axe de l'hélice et son épaisseur / longueur. rugosite : en µm.
    L'incidence est prise dans le plan perpendiculaire à l'envergure ; une portance positive pousse vers le vent si l'appendice est vertical.
    « induite » vaut TIRANT_EFFECTIF quand la traînée induite est comptée pour tout le bateau : voir TraineeInduite dans coques.py.
    """
    famille = "eau"
    PORTANTS = {
        "portance": Composante((WHICKER_FEHLNER, LIGNE_PORTANTE, AILE_TRES_COURTE), "CL", "incidence", facultative=False),
        "effet de la coque": Composante((COQUE_SUR_APPENDICE,), "facteur", "gite"),
        "sillage de la quille": Composante((SILLAGE_QUILLE,), "deviation", "CL_quille"),
        "frottement": Composante((APPENDICE_ORC, *METHODES, PROFIL_DONNE), "R", "V"),
        "rugosité": Composante((RUGOSITE,), "R", "ks"),
        "forme": Composante((FORME_ORC, FORME_HOERNER), "R", "epaisseur"),
        "visqueuse due à la portance": Composante((PORTANCE_SUR_PROFIL,), "R", "CL"),
        "traînée induite": Composante((TIRANT_EFFECTIF, INDUITE), "Ri", "V"),
        "jonction avec la coque": Composante((JONCTION,), "R", "epaisseur"),
        "centre de poussée": Composante((CENTRE_KEUNING, CENTRE_MILIEU), "s_cp", "b", facultative=False),
    }
    BULBES = {"frottement": Composante((APPENDICE_ORC, *METHODES), "R", "V"), "rugosité": Composante((RUGOSITE,), "R", "ks"), "forme": Composante((FORME_BULBE,), "R", "epaisseur")}
    EMBASES = {"embase et hélice": Composante((EMBASE_REPLIABLE, EMBASE_FIXE), "R", "V")}

    def __init__(self, nom, placement, role, coque=None, reglage=None, perce=False, **dimensions):
        """coque : la coque de monocoque qui le porte, ou None pour un multicoque ; elle fixe les méthodes par défaut."""
        self.nom, self.placement, self.role, self.coque, self.reglage, self.avant = nom, placement, role, coque, reglage, True
        self.porte = role not in SANS_PORTANCE
        self.sens, self.cote = -1 if role == "foil" and placement[1] < 0 else 1, 0
        self.d = {**DEFAUTS, **{k: v for k, v in dimensions.items() if v is not None}}
        self.d.setdefault("c_bas", self.d["c_haut"])
        self.amont = self.table = self.dernier = None          # amont : quille dont le sillage touche ce safran ; dernier : portance du dernier calcul
        self.avertissements = []
        self.composantes = dict({"bulbe": self.BULBES, "embase": self.EMBASES}.get(role, self.PORTANTS))
        if role != "safran" or coque is None:
            self.composantes.pop("sillage de la quille", None)
        if coque is None:
            self.composantes.pop("effet de la coque", None)
            if self.porte:
                self.composantes["traînée induite"] = Composante((INDUITE,), "Ri", "V")
        if role == "foil":
            for t in ("effet de la coque", "sillage de la quille"):
                self.composantes.pop(t, None)
            self.composantes.update({"traînée induite": Composante((INDUITE,), "Ri", "V"), "surface de l'eau": Composante((SURFACE_LIBRE,), "k_surface", "h"), "vagues du foil": Composante((VAGUES_DU_FOIL, VAGUES_DU_FOIL_LONG), "R", "h")})
        if perce and self.porte:
            self.composantes["gerbe"] = Composante((GERBE,), "R", "V")
        self.choix = {t: c.methodes[0] for t, c in self.composantes.items()}
        self.choix.update({t: None for t, voulue in (("jonction avec la coque", False), ("rugosité", self.d["rugosite"])) if t in self.choix and not voulue})
        if role == "foil" and not 45 <= abs(placement[1]) / DEG <= 135:        # presque vertical : ces deux formules ne valent plus
            self.choix["surface de l'eau"] = None
        if role == "foil":
            self.choix["vagues du foil"] = None                                # sans elles, l'accord avec les foils de Moth en bassin est le meilleur
        if self.porte and (coque is None or role == "foil"):              # multicoque et foils : la méthode de S2
            self.choix.update({"portance": LIGNE_PORTANTE, "centre de poussée": CENTRE_MILIEU})
        if self.porte and self.d["CD0"]:
            self.choix.update({"frottement": PROFIL_DONNE, "rugosité": None, "forme": None, "visqueuse due à la portance": None})
        if role == "bulbe":
            self.geometrie = SURFACE_BULBE._calcul(longueur=self.d["c_haut"], largeur=self.d["epaisseur"] * self.d["c_haut"], hauteur=self.d["b"])
            self.geometrie["corde"] = self.d["c_haut"]
        elif role == "embase":
            self.geometrie = dict(S=self.d["c_haut"] * self.d["b"], corde=self.d["c_haut"])
        else:
            self.geometrie = ALLONGEMENT._calcul(**{n: self.d[n] for n in ALLONGEMENT.entrees})

    def remarques(self):
        """{composante : ce qu'il faut savoir avant de la compter ou non}, affiché à côté du menu."""
        petites = "" if self.choix.get("vagues du foil") else "petites : 1 à 2 N sur 45 pour un foil de Moth à 12 nds ; « surface de l'eau » en compte déjà une partie"
        raide = "" if self.choix.get("surface de l'eau") else "formule d'un foil horizontal ; celui-ci est plus proche de la verticale"
        rugosite = "" if self.choix.get("rugosité") else "le CD du profil la contient déjà" if self.d["CD0"] else "remplis d'abord la case « rugosité »" if not self.d["rugosite"] else ""
        jonction = "" if self.choix.get("jonction avec la coque") else "petite ; formule mesurée entre deux ailes, pas contre une coque"
        return {"vagues du foil": petites, "surface de l'eau": raide, "rugosité": rugosite, "jonction avec la coque": jonction}

    def importer(self, entete, colonnes):
        """Table dans le repère de l'appendice : incidence_deg ; CL ; CD (profil et induite) ; x_cp_m ; s_cp_m. surface_ref_m2 dans l'en-tête."""
        if entete.get("repere", "appendice") != "appendice":
            raise ValueError(f"Table en repère « {entete['repere']} » : seul « appendice » est lu pour l'instant.")
        if "surface_ref_m2" not in entete:
            raise ValueError("L'en-tête doit donner surface_ref_m2, la surface qui a servi à calculer CL et CD.")
        a = colonne(colonnes, "incidence_deg")
        self.table = {c: Courbe(a, colonne(colonnes, c), c) for c in ("CL", "CD", "x_cp_m", "s_cp_m")}
        self.geometrie["S"] = float(entete["surface_ref_m2"].replace(",", "."))
        self.avertissements = [f"{self.nom} : table calculée {texte}." for cle, texte in (
            ("miroir", "sans l'effet miroir de la coque ; portance sous-estimée, traînée induite surestimée"), ("visqueux", "sans frottement ; il manque la traînée de profil"))
            if entete.get(cle, "").lower() == "non"]

    def calage_choisi(self, e):
        """Calage que le VPP donne à ce foil (rad), None s'il n'est pas réglable."""
        regle = (e.calage_avant if self.avant else e.calage_arriere) if self.reglage else None
        return None if regle is None else regle + self.cote * e.calage_lateral

    def repere(self, e, bateau, barre=None):
        (x, y, z), cant, rake, calage = self.placement
        if self.role == "safran":
            calage += e.barre if barre is None else barre
        elif self.role in ("dérive", "quille") and e.x_derive is not None:
            x = e.x_derive
        elif (choisi := self.calage_choisi(e)) is not None:
            calage = choisi
        return bateau.placer((x, y, z), cant, rake, self.sens * calage)

    def immerge(self, repere):
        """Part de l'envergure sous l'eau (surface plane en z = 0)."""
        haut, bas = repere.origine[2], repere.point((0.0, 0.0, -self.d["b"]))[2]
        return 1.0 if haut <= 0 else 0.0 if bas >= 0 else bas / (bas - haut)

    def portance(self, e, bateau, barre=None):
        """Repère, angle géométrique et incidence (degrés), CL, vitesse de l'eau (m/s), surface immergée (m²), son allongement effectif, sa profondeur (m) et force L (N)."""
        repere = self.repere(e, bateau, barre)
        ux, uy, uz = repere.vecteur_local((-1.0, 0.0, 0.0))                            # sens de l'eau, vu par l'appendice
        angle = incidence = self.sens * atan2(-uy, -ux) / DEG
        V, CL, facteur, deviation, sous_l_eau = e.vitesse * (1 - uz**2) ** 0.5, 0.0, 1.0, 0.0, self.immerge(repere)                       # l'eau qui glisse le long de l'envergure est sans effet
        S, AR = self.geometrie["S"] * sous_l_eau, self.geometrie.get("AR_eff", 1.0) * max(sous_l_eau, 0.01)                              # à moitié sorti de l'eau, il est deux fois moins allongé
        h = -repere.point((-0.25 * self.geometrie["corde"], 0.0, -self.d["b"] / 2))[2]
        if self.table:
            CL = self.table["CL"](incidence)
        elif self.porte:
            if self.choix.get("effet de la coque"):
                c = COQUE_SUR_APPENDICE(Tc=self.coque.f["Tc"], b=self.d["b"], Bwl=self.coque.f["Bwl"], gite=abs(e.gite) / DEG)
                incidence -= c["derive_0"] * (1 if e.gite >= 0 else -1)
                facteur = c["facteur"]
            if self.choix.get("sillage de la quille") and self.amont:
                s = SILLAGE_QUILLE(CL_quille=self.amont.dernier["CL"], AR_quille=self.amont.geometrie["AR_eff"])
                deviation = s["deviation"]
                incidence, V = incidence - deviation, V * s["k_vitesse"]
            if self.choix.get("surface de l'eau"):
                s = SURFACE_LIBRE(V=V, h=max(h, 0.05 * self.geometrie["corde"]), corde=self.geometrie["corde"], b=self.d["b"], AR_eff=AR, g=G)
                facteur, AR = s["k_surface"], s["AR_surface"]
            m, connus = self.choix["portance"], dict(incidence=incidence, AR_eff=AR, fleche=self.d["fleche"], CL0=self.d["CL0"])
            CL = facteur * m(**{n: connus[n] for n in m.entrees})["CL"]
        return dict(repere=repere, angle=angle, incidence=incidence, CL=CL, V=V, S=S, AR=AR, h=h, sous_l_eau=sous_l_eau, L=0.5 * RHO_EAU * V**2 * S * CL, facteur=facteur, deviation=deviation)

    def induite(self, r):
        """Traînée induite de la ligne portante (N) pour une portance donnée par « portance »."""
        return INDUITE(V=r["V"], S=r["S"], CL=r["CL"], AR_eff=r["AR"], e=self.d["e"], rho=RHO_EAU)["Ri"]

    def trainees(self, r):
        """{composante : N} selon les méthodes choisies."""
        if self.table:
            return {"traînée, table importée": TABLE_APPENDICE(V=r["V"], S=r["S"], CL_table=r["CL"], CD_table=self.table["CD"](r["incidence"]), rho=RHO_EAU)["D"]}
        parts, g, sous_l_eau = {}, self.geometrie, r.get("sous_l_eau", 1.0)
        if self.role == "embase":
            m, connus = self.choix["embase et hélice"], dict(self.d, V=r["V"], e_embase=self.d["epaisseur"] * self.d["c_haut"], part=sous_l_eau, rho=RHO_EAU)
            return {"embase et hélice": m(**{n: connus[n] for n in m.entrees})["R"]} if m else {}
        mouillee = r["S"] * (1 if self.role == "bulbe" else 2)                         # deux faces
        if m := self.choix["frottement"]:
            parts["frottement"] = m(V=r["V"], S=r["S"], CD_profil=self.d["CD0"], rho=RHO_EAU)["R"] if m is PROFIL_DONNE else m(V=r["V"], L=g["corde"], Sm=mouillee, nu=NU_EAU, rho=RHO_EAU)["R"]
        if self.choix["rugosité"]:
            parts["rugosité"] = RUGOSITE(ks=self.d["rugosite"], V=r["V"], L=g["corde"], Rf=parts.get("frottement", 0.0), nu=NU_EAU)["R"]
        if m := self.choix["forme"]:
            parts["forme"] = m(epaisseur=self.d["epaisseur"], Rf=parts.get("frottement", 0.0))["R"]
        if self.choix.get("visqueuse due à la portance"):
            parts["visqueuse due à la portance"] = PORTANCE_SUR_PROFIL(V=r["V"], S=r["S"], CL=r["CL"], rho=RHO_EAU)["R"]
        if self.choix.get("traînée induite") is INDUITE:
            parts["traînée induite"] = self.induite(r)
        if self.choix.get("jonction avec la coque"):
            parts["jonction avec la coque"] = JONCTION(V=r["V"], epaisseur=self.d["epaisseur"], t_haut=self.d["epaisseur"] * self.d["c_haut"], rho=RHO_EAU)["R"] if sous_l_eau == 1 else 0.0
        if m := self.choix.get("vagues du foil"):
            connus = dict(V=r["V"], S=r["S"], CL=r["CL"], h=max(r["h"], 0.05 * g["corde"]), corde=g["corde"], g=G, rho=RHO_EAU)
            parts["vagues du foil"] = m(**{n: connus[n] for n in m.entrees})["R"]
        if self.choix.get("gerbe"):
            parts["gerbe"] = GERBE(V=r["V"], t=self.d["epaisseur"] * g["corde"], rho=RHO_EAU)["R"] if 0 < sous_l_eau < 1 else 0.0
        return parts

    def centre(self):
        """Point où la force s'applique, dans le repère de l'appendice (m)."""
        if self.table:
            return self.table["x_cp_m"](self.dernier["incidence"]), self.table["s_cp_m"](self.dernier["incidence"])
        if not self.porte:
            return self.d["c_haut"] / 2, 0.0 if self.role == "bulbe" else self.d["b"]
        m, connus = self.choix["centre de poussée"], dict(self.d, corde=self.geometrie["corde"], profondeur=-self.placement[0][2], cant=self.placement[1] / DEG)
        c, p = m(**{n: connus[n] for n in m.entrees}), self.dernier["sous_l_eau"] if self.dernier else 1.0
        s = c["s_cp"] if p == 1 else self.d["b"] * (1 - p) + p * c["s_cp"]               # à moitié sorti de l'eau, la force descend au milieu de ce qui y reste
        return c["x_cp"] + (s - c["s_cp"]) * tan(self.d["fleche"] * DEG), s

    def efforts(self, e, bateau):
        if self.porte:
            ALLONGEMENT(**{n: self.d[n] for n in ALLONGEMENT.entrees})                  # pour l'affichage ; déjà calculé à la création
        r = self.dernier = self.portance(e, bateau)
        parts, (x_cp, s_cp) = self.trainees(r), self.centre()
        r.update(x_cp=x_cp, s_cp=s_cp)
        D = sum(parts.values())
        f = FORCES_APPENDICE(V=r["V"], angle=r["angle"], S=r["S"], CL=r["CL"], D=D, rho=RHO_EAU)
        alertes = list(self.avertissements)
        if self.table and not self.table["CL"].contient(r["incidence"]):
            alertes.append(f"{self.nom} : incidence de {r['incidence']:.1f}°, hors de la table importée.")
        elif not self.table and self.porte and abs(r["incidence"]) > 12:
            alertes.append(f"{self.nom} : incidence de {r['incidence']:.0f}° ; au-delà d'environ 12°, la portance réelle décroche.")
        if self.role == "foil" and r["h"] < 0.5 * self.geometrie["corde"]:
            alertes.append(f"{self.nom} : à {100 * r['h']:.0f} cm sous la surface ; si près, il peut aspirer de l'air et perdre sa portance.")
        porte = {"portance": (f["L"], "N")} if self.porte else {}
        if self.choix.get("effet de la coque") and not self.table:
            porte["effet de la coque"] = r["facteur"], "× la portance"
        if self.choix.get("sillage de la quille") and not self.table:
            porte["sillage de la quille"] = -r["deviation"], "° d'incidence"
        if self.choix.get("surface de l'eau") and not self.table:
            porte["surface de l'eau"] = r["facteur"], "× la portance"
        connus = {**self.d, **self.geometrie, **(self.coque.f if self.coque else {}), **dict(
            h=max(r["h"], 0.05 * self.geometrie["corde"]), t=self.d["epaisseur"] * self.geometrie["corde"], t_haut=self.d["epaisseur"] * self.d["c_haut"], e_embase=self.d["epaisseur"] * self.d["c_haut"], ks=self.d["rugosite"], part=r["sous_l_eau"], V=r["V"], S=r["S"], CL=r["CL"], incidence=r["incidence"], gite=abs(e.gite) / DEG, profondeur=-self.placement[0][2], cant=self.placement[1] / DEG, L=self.geometrie["corde"],
            Sm=(1 if self.role == "bulbe" else 2) * r["S"], Rf=parts.get("frottement", 0.0), CD_profil=self.d["CD0"] or 0.008)}
        yield self.nom, [torseur_dans_route(r["repere"], (f["F_avant"], -self.sens * f["F_cote"], 0.0), point=(-x_cp, 0.0, -s_cp))], dict(
            incidence=r["incidence"], V=r["V"], S=r["S"], AR=r["AR"], h=r["h"], sous_l_eau=r["sous_l_eau"], facteur=r["facteur"], connus=connus, CL=r["CL"], CD=D / (0.5 * RHO_EAU * r["V"] ** 2 * r["S"]) if r["S"] else 0.0, portance=f["L"], trainee=D, alertes=alertes,
            parts={**porte, **{t: (v, "N") for t, v in parts.items()}, **({} if not self.porte or self.table else {"centre de poussée": (s_cp, "m depuis son haut" if self.role == "foil" else "m sous la coque")})})
