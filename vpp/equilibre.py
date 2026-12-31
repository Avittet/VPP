# -*- coding: utf-8 -*-
"""Équilibre : on additionne les torseurs de tous les éléments et on cherche l'état où la somme est nulle.

Comme en S1, on maximise la vitesse (ou le gain au vent) sous contraintes d'équilibre. Chaque inconnue répond à une équation :

    ΣFx = 0   vitesse
    ΣFy = 0   derive          (angle de dérive)
    ΣMz = 0   barre           (ou x_derive : position de la dérive, si la barre est imposée)
    ΣMx = 0   gite            monocoque : le redressement vient de la gîte
              redressement    multicoque : part du redressement maximal utilisée, 1 quand la coque au vent quitte l'eau
    ΣMy = 0   assiette        nulle si le rappel en assiette des coques n'est pas compté
    ΣFz = 0   résolue sans inconnue : la poussée des coques équilibre les autres forces verticales

En vol, les coques ne portent plus rien ; l'altitude et l'assiette sont choisies, et les foils doivent porter juste le poids :

    ΣFz = 0   calage_avant    incidence des foils réglables placés devant le centre de gravité
    ΣMy = 0   calage_arriere  incidence de ceux qui sont derrière
    ΣMx = 0   gite            monocoque
              calage_lateral  multicoque, dont la gîte est choisie : les foils sous le vent portent plus que ceux au vent ; sans foil au vent, ce sont les voiles qui s'aplatissent (règle de l'ORC)

Dans l'eau, ces deux calages sont libres : le VPP prend ceux qui donnent la plus grande vitesse.

Les réglages libres sont le flat (1 : voiles creuses ; en dessous : aplaties), le ris et la place de l'équipage. Imposer une inconnue retire son équation.
"""
from math import cos, sin
from typing import NamedTuple

from scipy.optimize import minimize

from .coques import EN_L_AIR, REDRESSEMENT, REDRESSEMENT_MULTICOQUE
from .frottement import RHO
from .methode import Methode
from .reperes import DEG, G, NOEUD, RHO_EAU, Torseur, couple_dans_route, repere_bateau, somme
from .sources import ORC_2026


class Etat(NamedTuple):
    """Tout ce qui décrit le bateau à un instant. Angles en rad, vitesses en m/s, longueurs en m."""
    vitesse: float = 5.0
    derive: float = 0.0
    barre: float = 0.0
    gite: float = 0.0
    assiette: float = 0.0              # positive si l'étrave monte
    redressement: float = 0.0          # multicoque seulement, de 0 à 1
    flat: float = 1.0
    ris: float = 1.0                   # 1 : pas de ris ; 0,8 : voiles réduites à 80 % de leurs dimensions
    rappel: float = 1.0                # équipage : 1 au rappel maximal, 0 dans l'axe, -1 sous le vent
    x_derive: float | None = None      # origine de la dérive ; None : celle de la fiche
    calage_avant: float | None = None  # foils réglables devant le centre de gravité ; None : calage de la fiche
    calage_arriere: float | None = None
    calage_lateral: float = 0.0        # multicoque en vol : en plus pour les foils sous le vent, en moins pour ceux au vent
    vol: bool = False                  # True : aucune coque ne touche l'eau
    altitude: float = 0.0              # en vol, ce dont le bateau est monté
    TWS: float = 0.0                   # vent réel à 10 m
    TWA: float = 0.0                   # angle entre la route et l'endroit d'où vient le vent réel
    gradient: bool = True              # False : même vent à toutes les hauteurs


CL_MAX = 0.9
DECOLLAGE = Methode("Vitesse de décollage, ORC", "règle de jauge", f"{ORC_2026}, éq. 3.18, p. 21", "vitesse à laquelle les foils portent tout le poids au plus grand coefficient de portance permis", dict(
    masse=("kg", 108.9, "masse du bateau"), Sx=("m²", 0.18, "surface des foils vue de dessus"), CL_max=("", CL_MAX, "plus grand coefficient de portance permis par l'ORC"), g=("m/s²", G, "pesanteur"), rho=RHO), """
    V = sqrt(masse*g / (0.5*rho*CL_max*Sx))       # m/s ; vitesse de décollage
""", "foils immergés, sans effet de la surface")
LIMITES = dict(gite=30 * DEG, redressement=1.0, flat=0.5, ris=0.6)


class Bateau:
    """coques : [(élément, côté)], côté = 0 (coque unique), +1 (sous le vent) ou -1 (au vent). elements : tous les autres.

    multicoque : dict(bras=..., gite_max=...) ; bras de redressement (m) et gîte (rad) quand la coque au vent quitte l'eau ; geometrie=..., s'ils sont calculés :
    les entrées de REDRESSEMENT_MULTICOQUE.
    gravite : centre de gravité, équipage dans l'axe. vol : dict(altitude=..., assiette=..., gite=...) (m, rad) si le bateau peut voler ; sa gîte ne sert qu'à un multicoque.
    """

    def __init__(self, nom, masse, coques, elements, multicoque=None, pivot=(0.0, 0.0, 0.0), limites=None, gravite=(0.0, 0.0, 0.0), vol=None):
        self.gravite, self.vol, self.decollages = gravite, vol, {}                            # decollages : résultats déjà calculés par « poussee_au_decollage »
        self.nom, self.masse, self.coques, self.elements, self.multicoque, self.pivot = nom, masse, coques, elements, multicoque, pivot
        self.limites = {**LIMITES, **(limites or {})}
        self.equipage = any(x.famille == "poids" and hasattr(x, "place") for x in elements)
        self.safran = any(getattr(x, "role", "") == "safran" for x in elements)
        self.foils, self.reglages = [x for x in elements if getattr(x, "role", "") == "foil"], {}
        for x in elements:
            if getattr(x, "reglage", None):                                                  # un même réglage pour tous les foils du même côté du centre de gravité
                x.avant = x.placement[0][0] >= gravite[0]
                n, (a, b) = "calage_avant" if x.avant else "calage_arriere", x.reglage
                self.reglages[n] = (max(a, self.reglages[n][0]), min(b, self.reglages[n][1])) if n in self.reglages else (a, b)
                y = repere_bateau().placer(*x.placement).point((0.0, 0.0, -x.d["b"] / 2))[1]
                x.cote = 0 if not multicoque or abs(y) < 0.05 else 1 if y > 0 else -1
        self.lateral = {1, -1} <= {x.cote for x in self.foils}                               # des foils réglables des deux côtés
        noms = [x.nom for x in self.tous]
        if len(set(noms)) < len(noms):                                                       # les efforts sont rangés par nom : un doublon en effacerait un
            raise ValueError(f"Deux éléments portent le même nom : {', '.join(sorted({n for n in noms if noms.count(n) > 1}))}.")

    @property
    def tous(self):
        return [*self.elements, *(c for c, _ in self.coques)]

    def element(self, nom):
        return next(x for x in self.tous if x.nom == nom)

    @property
    def decollage(self):
        """Entrées de la formule DECOLLAGE."""
        return dict(masse=self.masse, Sx=sum(x.geometrie["S"] * abs(sin(x.placement[1])) for x in self.foils), CL_max=CL_MAX, g=G, rho=RHO_EAU)

    @property
    def tangage(self):
        """Le rappel en assiette est-il compté ? Sinon, ΣMy n'est pas résolue et l'assiette reste nulle, comme dans S2."""
        return getattr(self.coques[0][0], "choix", {}).get("assiette") is not None

    @property
    def gradient(self):
        """Vent plus fort en hauteur ? Se choisit avec les voiles ; vaut aussi pour le fardage."""
        return self.element("voiles").choix["gradient de vent"] is not None

    def choisir(self, nom, composante, methode):
        """Choisit par son nom la méthode d'une composante ; un nom inconnu, « non comptée » par exemple, la retire du calcul. nom = « coques » : toutes les coques."""
        self.decollages.clear()
        for x in self.tous:
            if (x.nom == nom or nom == "coques" and x in [c for c, _ in self.coques]) and composante in getattr(x, "choix", {}):
                x.choix[composante] = next((m for m in x.composantes[composante].methodes if m.nom == methode), None)

    def importer(self, entete, colonnes):
        """Table CSV pour l'élément nommé dans son en-tête ; « coque » vaut pour toutes les coques."""
        nom, possibles = entete.get("element", ""), [x for x in self.tous if hasattr(x, "importer")]
        cibles = [x for x in possibles if x.nom == nom or nom == "coque" and x.nom.startswith("coque")]
        if not cibles:
            raise ValueError(f"« element = {nom} » : pas d'élément de ce nom. Noms possibles : {', '.join(x.nom for x in possibles)}.")
        self.decollages.clear()
        for x in cibles:
            x.importer(entete, colonnes)

    def bilan(self, e):
        """(somme des torseurs au point O, {nom : (torseurs, détails)}), dans le repère route.

        détails["calculs"] : toutes les formules évaluées pour cet élément, dans l'ordre, avec leurs valeurs.
        """
        if self.multicoque and not e.vol:
            e = e._replace(gite=e.redressement * self.multicoque["gite_max"])
        repere, efforts = repere_bateau(e.derive, e.gite, e.assiette, -e.altitude, self.pivot), {}
        x_G, y_G, z_G = repere.point(self.gravite)

        def ajouter(element, *charge):
            Methode.journal = calculs = []
            for nom, torseurs, details in element.efforts(e, repere, *charge):
                efforts[nom] = torseurs, dict(details, calculs=calculs)

        for element in self.elements:
            ajouter(element)
        if self.multicoque and not e.vol:
            Methode.journal = calculs = []
            if geometrie := self.multicoque.get("geometrie"):
                REDRESSEMENT_MULTICOQUE(**geometrie)                                         # pour l'affichage ; déjà calculé à la création
            Mx = REDRESSEMENT(masse=self.masse, bras=e.redressement * self.multicoque["bras"], g=G)["Mx"]
            efforts["stabilité"] = [Torseur(Mx=Mx)], dict(alertes=[], calculs=calculs, parts={"redressement": (Mx, "N·m")})
        if self.tangage and "stabilité" in efforts:                                          # ce couple suit le cap du bateau ; S2 le prend autour de la route
            (redressement,), details = efforts["stabilité"]
            efforts["stabilité"] = [couple_dans_route(e.derive, Mx=redressement.Mx)], details
        if e.vol:                                                                            # à flot, le poids est déjà compté avec la poussée, dans la stabilité
            efforts["poids"] = [Torseur(Fz=-self.masse * G, x=x_G, y=y_G, z=z_G)], dict(alertes=[], calculs=[], parts={"poids": (self.masse * G, "N")})
        vertical = 0.0 if e.vol else sum(t.Fz for ts, _ in efforts.values() for t in ts)
        poussees = []
        for coque, cote in self.coques:
            part = 1.0 if cote == 0 else (1 + cote * e.redressement) / 2                 # part du poids portée par cette coque
            charge = part * (self.masse - vertical / G)
            ajouter(coque, charge, part * self.masse)
            x, y, z = coque.centre_de_carene(repere, charge, e.assiette)
            if self.foils and not self.multicoque and not e.vol:                             # monocoque gîté : la poussée est à la distance GZ du poids ; sans foil, S2 néglige cet écart (1 %)
                y = y_G + efforts["stabilité"][1]["GZ"]
            poussees.append(Torseur(Fz=-part * vertical, x=x, y=y, z=z))
        if abs(vertical) > 1e-9:
            efforts["poussée des coques, variation"] = poussees, dict(alertes=[], calculs=[], parts={})
        Methode.journal = []                                                                # les calculs faits ensuite, pour les figures, ne s'y ajoutent pas
        return somme(t for ts, _ in efforts.values() for t in ts), efforts

    def coques_a_flot(self, e, efforts):
        """En vol, les coques ne donnent aucun effort. « a_flot » garde ce que chacune donnerait dans l'eau, à la même vitesse, pour que la page puisse encore montrer ses formules."""
        flot, part = e._replace(vol=False, altitude=0.0), self.masse / len(self.coques)
        for coque, _ in self.coques:
            Methode.journal = calculs = []
            nom, _, d = next(coque.efforts(flot, repere_bateau(e.derive, 0.0, e.assiette, 0.0, self.pivot), part, part))
            efforts[nom] = [], dict(EN_L_AIR, calculs=[], a_flot=dict(d, calculs=calculs), parts={t: (0.0, u) for t, (_, u) in d["parts"].items()})
        Methode.journal = []
        efforts.setdefault("stabilité", ([], dict(alertes=[], calculs=[], parts={"redressement": (0.0, "N·m")})))


class Resultat(NamedTuple):
    etat: Etat
    total: Torseur                     # somme au point O
    efforts: dict
    converge: bool
    evaluations: int
    alertes: list


ECHELLES = dict(vitesse=5.0, derive=0.1, barre=0.1, gite=0.3, assiette=0.03, redressement=1.0, flat=1.0, ris=1.0, rappel=1.0, x_derive=5.0, TWA=0.5, calage_avant=0.05, calage_arriere=0.05, calage_lateral=0.05)
EQUATION = dict(derive="Fy", barre="Mz", x_derive="Mz", gite="Mx", redressement="Mx", assiette="My", calage_avant="Fz", calage_arriere="My")      # la vitesse va avec Fx ; les calages, en vol seulement
# Un départ à plat et un départ très gîté : s'ils arrivent au même point, c'est la solution ; sinon un troisième départage. Vitesse en fraction du vent.
DEPARTS = (Etat(vitesse=0.6, derive=3 * DEG, gite=0.05, redressement=0.4, flat=0.8, rappel=0.8),
           Etat(vitesse=0.4, derive=4 * DEG, gite=0.40, redressement=0.8, flat=0.9), Etat(vitesse=0.8, derive=2 * DEG, gite=0.20, redressement=0.6, flat=0.95, rappel=0.3))
DEPARTS_EN_VOL = tuple(Etat(vitesse=v, derive=1.5 * DEG, gite=g * DEG, flat=0.8, calage_avant=2 * DEG, calage_arriere=0.0) for v, g in ((1.5, -5), (1.0, -10)))


def resoudre(bateau, TWS, TWA, gradient=None, impose=None, objectif="vitesse", depart=None):
    """Meilleur équilibre pour un vent réel, coques dans l'eau ou en vol : mêmes arguments que « chercher »."""
    chercher_ = lambda vol: chercher(bateau, TWS, TWA, gradient, impose, objectif, depart if depart and depart.vol == vol else None, vol)
    if not bateau.vol:
        return chercher_(False)
    V, reste = poussee_au_decollage(bateau, TWS, gradient, impose)
    if reste >= 0 and (r := chercher_(True)).converge:
        return r
    r = chercher_(False)
    r.alertes.append(phrase_decollage(V, reste) if reste < 0 else "Pas d'équilibre en vol à cet angle du vent : le VPP le garde dans l'eau.")
    return r


def phrase_decollage(V, reste):
    """Ce que dit « poussee_au_decollage », en clair."""
    debut = f"ses foils le portent à partir de {V / NOEUD:.1f} nds".replace(".", ",")
    if reste >= 0:
        return f"Il décolle : {debut}, et à cette vitesse, coque dans l'eau, il lui reste {reste:.0f} N de poussée à l'angle de vent le plus favorable."
    return f"Il ne décolle pas : {debut} ; coque dans l'eau, " + (f"il lui manque {-reste:.0f} N de poussée pour les atteindre, même à l'angle de vent le plus favorable." if reste > -1e9 else "il n'a pas d'équilibre à cette vitesse.")


def poussee_au_decollage(bateau, TWS, gradient=None, impose=None):
    """(vitesse de décollage en m/s, poussée qui reste alors en N, à l'angle de vent le plus favorable). Négative, le bateau n'atteint pas cette vitesse coque dans l'eau : il ne vole pas.

    C'est la règle de l'ORC (2026, § 3.5.3) : dans un vent donné, un bateau vole s'il peut décoller à au moins un angle ; il garde ensuite son vol en changeant de cap.
    """
    cle = TWS, gradient, tuple((impose or {}).items())
    if cle not in bateau.decollages:
        V = DECOLLAGE._calcul(**bateau.decollage)["V"]
        r = chercher(bateau, TWS, 90 * DEG, gradient, {**(impose or {}), "vitesse": V}, "poussee")
        bateau.decollages[cle] = V, r.total.Fx if r.converge else float("-inf")
    return bateau.decollages[cle]


def chercher(bateau, TWS, TWA, gradient=None, impose=None, objectif="vitesse", depart=None, vol=False):
    """Meilleur équilibre pour un vent réel : TWS en m/s à 10 m, TWA en rad.

    impose   : inconnues fixées, par exemple dict(barre=0.0) ; imposer la barre et x_derive=None cherche où placer la dérive.
    gradient : None, celui du bateau ; False, même vent à toutes les hauteurs, comme dans S2.
    objectif : « vitesse », « pres » ou « portant » (meilleur gain au vent ou sous le vent) ou « poussee » (à vitesse imposée, plus grande force vers l'avant qui reste) ;
               pour ces trois-là, le TWA est libre.
    vol      : True, coques hors de l'eau.
    """
    impose, lim = dict(impose or {}), bateau.limites
    sans_safran = not bateau.safran and "barre" not in impose
    if sans_safran:
        impose["barre"] = 0.0
    if vol:
        impose = {"altitude": bateau.vol["altitude"], "assiette": bateau.vol["assiette"], **({"gite": bateau.vol["gite"]} if bateau.multicoque else {}), **impose}
    elif not bateau.tangage:
        impose["assiette"] = 0.0
    placer = "x_derive" in impose and impose["x_derive"] is None
    if placer:
        del impose["x_derive"]
    noms = ["vitesse", "derive", "x_derive" if placer else "barre", "redressement" if bateau.multicoque and not vol else "gite", "assiette", "flat", "ris", *bateau.reglages]
    noms += ["calage_lateral"] * (vol and bateau.lateral) + ["rappel"] * bateau.equipage + ["TWA"] * (objectif != "vitesse")
    noms = [n for n in noms if n not in impose]
    # assiette : avec des foils réglables, piquer du nez pour les charger ne coûterait rien, car l'assiette ne change pas la résistance des coques ; d'où la borne de −3°
    lente = 0.95 * DECOLLAGE._calcul(**bateau.decollage)["V"] if vol else 0.5               # plus lent, les foils ne portent plus le bateau
    bornes = dict(bateau.reglages, vitesse=(lente, 30.0), derive=(-0.1, 0.35), barre=(-0.45, 0.45), gite=(-lim["gite"], lim["gite"]), calage_lateral=(-0.2, 0.2), assiette=(-3 * DEG if bateau.reglages else -0.2, 0.2), redressement=(-0.5, lim["redressement"]),
                  flat=(lim["flat"], 1.0), ris=(lim["ris"], 1.0), rappel=(-1.0, 1.0), x_derive=(-5.0, 40.0),
                  TWA=dict(pres=(25 * DEG, 85 * DEG), poussee=(50 * DEG, 140 * DEG)).get(objectif, (95 * DEG, 180 * DEG)))
    equations = ["Fx"] * (objectif != "poussee") + [EQUATION[n] for n in noms if n in EQUATION and (vol or n not in bateau.reglages)] + ["Mx"] * (vol and bateau.multicoque is not None)
    unite = bateau.masse * G                                                               # forces en fraction du poids, moments en poids x 1 m
    base = Etat(TWS=TWS, TWA=TWA, gradient=bateau.gradient if gradient is None else gradient, vol=vol)._replace(**impose)
    recents, compte = {}, 0

    def etat(u):
        return base._replace(**{n: float(v) * ECHELLES[n] for n, v in zip(noms, u)})

    def bilan(u):
        nonlocal compte
        cle = tuple(u)
        if cle not in recents:                                                             # l'optimiseur redemande les mêmes états pour le gain, les équations et les marges
            compte += 1
            if len(recents) > 3 * len(noms):
                del recents[next(iter(recents))]
            recents[cle] = bateau.bilan(etat(u))
        return recents[cle]

    def residus(u):
        return [100 * getattr(bilan(u)[0], q) / unite for q in equations]

    def marges(u):
        """Ce qui doit rester positif quand des foils se règlent : CL permis par l'ORC ; dans l'eau, ce que portent les coques ; en vol, l'écart du calage de chaque foil aux bouts de sa plage."""
        efforts, e = bilan(u)[1], etat(u)
        if vol and bateau.lateral:
            return [CL_MAX - abs(efforts[x.nom][1]["CL"]) for x in bateau.foils] + [m for x in bateau.foils if x.reglage for m in (x.reglage[1] - x.calage_choisi(e), x.calage_choisi(e) - x.reglage[0])]
        return [CL_MAX - abs(efforts[x.nom][1]["CL"]) for x in bateau.foils] + ([] if vol else [sum(efforts[c.nom][1]["charge"] for c, _ in bateau.coques) / bateau.masse])

    def gain(u):
        if objectif == "poussee":
            return -10 * bilan(u)[0].Fx / unite
        e = etat(u)
        return -e.vitesse / 5 * (1.0 if objectif == "vitesse" else abs(cos(e.TWA)))

    meilleur = None                                                                         # (équilibre trouvé, résultat) ; on arrête quand deux départs s'accordent
    contraintes = [dict(type="eq", fun=residus)] + [dict(type="ineq", fun=marges)] * bool(bateau.reglages)
    for d in [*([depart] if depart else []), *(d._replace(vitesse=d.vitesse * TWS, TWA=TWA) for d in (DEPARTS_EN_VOL if vol else DEPARTS))]:
        u0 = [min(max(v if (v := getattr(d, n)) is not None else 0.0 if n in bateau.reglages else 7.0, bornes[n][0]), bornes[n][1]) / ECHELLES[n] for n in noms]
        s = minimize(gain, u0, method="SLSQP", bounds=[tuple(b / ECHELLES[n] for b in bornes[n]) for n in noms],
                     constraints=contraintes, options=dict(maxiter=40 if vol else 60, ftol=1e-4 if objectif == "poussee" else 1e-7 if bateau.reglages else 1e-9))
        ok = max(abs(r) for r in residus(s.x)) < 1e-2 and (not bateau.reglages or min(marges(s.x)) > -1e-3)          # résidus sous 0,01 % du poids
        accord = ok and (d is depart or objectif == "poussee" and s.fun <= 0 or meilleur is not None and meilleur[0] and abs(s.fun - meilleur[1].fun) < 1e-4)
        if meilleur is None or (ok, -s.fun) > (meilleur[0], -meilleur[1].fun):
            meilleur = ok, s
        if accord:
            break
    ok, s = meilleur
    e = etat(s.x)
    total, efforts = bateau.bilan(e)
    if vol:
        bateau.coques_a_flot(e, efforts)
    elif bateau.multicoque:
        e = e._replace(gite=e.redressement * bateau.multicoque["gite_max"])
    alertes = [] if ok else ["Pas d'équilibre trouvé : les valeurs affichées ne sont pas une solution."]
    alertes += ["Pas de safran : le lacet n'est pas équilibré, le bateau tournerait."] if sans_safran else []
    alertes += [a for _, d in efforts.values() for a in d["alertes"]]
    if "gite" in noms and abs(e.gite) > 0.999 * lim["gite"]:
        alertes.append(f"{'Gîte' if e.gite > 0 else 'Contre-gîte, bateau penché au vent,'} à sa limite de {lim['gite'] / DEG:.0f}°.")
    if "assiette" in noms and abs(e.assiette) > 3 * DEG:
        alertes.append(f"Assiette de {e.assiette / DEG:.1f}° : la résistance des coques n'en tient pas compte et n'est plus sûre.".replace(".", ",", 1))
    if "flat" in noms and e.flat < 1.001 * lim["flat"]:
        alertes.append(f"Voiles aplaties au maximum : flat = {lim['flat']:.2f}".replace(".", ",") + ".")
    if "ris" in noms and lim["ris"] < 1 and e.ris < 1.001 * lim["ris"]:
        alertes.append("Voilure réduite au maximum permis.")
    return Resultat(e, total, efforts, ok, compte, alertes)


def polaire(bateau, TWS, TWA, gradient=None):
    """{(TWS en m/s, TWA en rad) : Resultat} pour toutes les valeurs des deux listes. Chaque point part de la solution du point précédent."""
    points = {}
    for v in TWS:
        precedent = None
        for a in TWA:
            points[v, a] = r = resoudre(bateau, v, a, gradient=gradient, depart=precedent)
            precedent = r.etat if r.converge else None
    return points


def sorties(bateau, r):
    """{« nom (unité) » : valeur} : tout ce que le VPP calcule pour un point, dans l'ordre où la page les propose."""
    e, voiles = r.etat, r.efforts["voiles"][1]
    s = {"vitesse (nds)": e.vitesse / NOEUD, "gain au vent ou sous le vent, VMG (nds)": abs(e.vitesse * cos(e.TWA)) / NOEUD, "gîte (degrés)": e.gite / DEG, "assiette, positive étrave haute (degrés)": e.assiette / DEG, "angle de dérive (degrés)": e.derive / DEG,
         "angle de barre (degrés)": e.barre / DEG, "flat": e.flat, "ris": e.ris}
    s.update({"part du redressement utilisée": 0.0 if e.vol else e.redressement} if bateau.multicoque else {})
    portent = sum(t.Fz for x in bateau.foils for t in r.efforts[x.nom][0]) / (bateau.masse * G)
    s.update({"part du poids portée par les foils": portent} if bateau.foils else {})
    s.update({"en vol : 1, dans l'eau : 0": float(e.vol)} if bateau.vol else {})
    s.update({f"calage du foil {n} (degrés)": getattr(e, c) / DEG for c, n in (("calage_avant", "avant"), ("calage_arriere", "arrière")) if c in bateau.reglages})
    s.update({"écart de calage, foils sous le vent moins foils au vent (degrés)": 2 * e.calage_lateral / DEG} if bateau.vol and bateau.lateral else {})
    s.update({"rappel de l'équipage": e.rappel} if bateau.equipage else {})
    s.update({"AWA (degrés)": voiles["AWA"], "AWS (nds)": voiles["AWS"] / NOEUD})
    total = lambda famille, q: sum(getattr(t.en(), q) for x in bateau.tous if x.famille == famille for t in r.efforts.get(x.nom, ((), {}))[0])
    s.update({"poussée du vent vers l'avant (N)": total("vent", "Fx"), "force latérale du vent (N)": total("vent", "Fy"), "résistance totale de l'eau (N)": -total("eau", "Fx"), "moment de gîte du vent (N·m)": -total("vent", "Mx")})
    for nom, (_, d) in ((n, x) for n, x in r.efforts.items() if n != "poids"):
        s.update({f"{nom} : {n}": d[c] for n, c in (("incidence (degrés)", "incidence"), ("CL", "CL"), ("CD", "CD")) if c in d and (nom == "voiles" or c in d)})
        s.update({f"{nom} : {t} ({u})" if t != nom else f"{nom} ({u})": v for t, (v, u) in d["parts"].items()})
    return s
