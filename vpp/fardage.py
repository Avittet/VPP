# -*- coding: utf-8 -*-
"""Fardage : traînée du vent sur tout ce qui n'est pas une voile, élément par élément."""
from math import cos, sin

from .methode import Composante, Methode
from .reperes import DEG, RHO_AIR, Torseur
from .sources import FOSSATI, ORC
from .tables import Courbe, colonne
from .vent import vent_apparent

_RHO = ("kg/m³", RHO_AIR, "masse volumique de l'air")

FARDAGE_ORC = Methode(
    "Fardage de l'ORC", "règle de jauge", f"{ORC}, table 5.11 et éq. 5.26 à 5.29, p. 50-51",
    "coefficients fixés par l'ORC, sans dire d'où ils viennent ; en soufflerie, on mesure 0,6 à 0,7 sur des coques de yacht (Fossati 2009, p. 124) et 0,3 à 1,2 sur des cylindres", dict(
        AWS=("m/s", 9.0, "vent apparent à la hauteur de l'élément"), AWA=("degrés", 27.0, "son angle depuis l'axe du bateau"), h=("m", 1.5, "hauteur de l'élément"), l_face=("m", 4.2, "largeur vue de face"),
        l_cote=("m", 12.5, "longueur vue de côté"), Cd_face=("", 0.816, "coefficient de traînée à AWA 0°"), Cd_cote=("", 0.816, "coefficient de traînée à AWA 90°"),
        c_gite=("", 0.75, "part de la demi-largeur que la coque montre en gîtant ; 0 pour les autres éléments"), gite=("degrés", 15.0, "gîte"), rho=_RHO), """
    A_face = h*l_face                       # m² ; surface vue à AWA 0°
    A_cote = h*l_cote                       # m² ; surface vue à AWA 90°
    A_gite = c_gite * l_face/2 * l_cote     # m² ; surface en plus quand la coque gîte, à multiplier par le sinus de la gîte ; éq. 5.29
    CdA = Cd_face*A_face*abs(cos(radians(AWA))) + Cd_cote*(A_cote + A_gite*abs(sin(radians(gite))))*sin(radians(abs(AWA)))   # m² ; interpolation entre les deux angles, éq. 5.27
    D   = 0.5*rho*AWS**2 * CdA                                                                                              # N  ; traînée ; dans le sens du vent apparent, éq. 5.26
""", "chaque élément est seul dans le vent, et sa force est tout entière dans le sens du vent : une coque ou une nacelle de biais porte aussi, comme une aile, et freine alors moins le bateau", [("abs(AWA)", 0, 180, "AWA (degrés)")])

TABLE_FARDAGE = Methode(
    "Table importée", "fichier importé", "ton fichier CSV", "valeurs d'un autre logiciel ou d'un essai, lues à l'AWA du bateau", dict(
        AWS=("m/s", 9.0, "vent apparent au point d'application"), CdA=("m²", 9.0, "coefficient de traînée × surface, lu dans la table"),
        ClA=("m²", 0.0, "coefficient de portance × surface, idem ; 0 si la table n'a pas de colonne ClA_m2"), rho=_RHO), """
    D = 0.5*rho*AWS**2 * CdA      # N ; traînée de tout le fardage, dans le sens du vent apparent
    L = 0.5*rho*AWS**2 * ClA      # N ; portance, perpendiculaire au vent : vers l'avant et sous le vent, comme celle des voiles
""")

CD_CYLINDRE = Courbe((3, 5.3, 5.7, 6.7, 8), (1.2, 1.2, 0.3, 0.7, 0.7), "Traînée d'un cylindre selon le logarithme du nombre de Reynolds", f"{FOSSATI}, p. 126 et fig. 5.74")
CYLINDRE = Methode(
    "Cylindre selon Reynolds", "soufflerie", f"{FOSSATI}, p. 126 et fig. 5.74",
    "mesures en soufflerie sur des cylindres lisses : la couche limite devient turbulente vers Rn = 3·10⁵ et la traînée chute, puis remonte", dict(
        AWS=("m/s", 10.0, "vent apparent"), d=("m", 0.12, "diamètre du mât ou du câble"), h=("m", 18.0, "longueur"), rho=_RHO, nu=("m²/s", 1.5e-5, "viscosité cinématique de l'air")), """
    Rn  = max(AWS*d/nu, 1)                       #    ; nombre de Reynolds
    CD  = CD_CYLINDRE(log10(Rn))                 #    ; coefficient de traînée ; lu sur la courbe
    CdA = CD * d*h                               # m² ; à comparer à celui de l'ORC
    D   = 0.5*rho*AWS**2 * CdA                   # N  ; traînée
""", "cylindre lisse, seul, perpendiculaire au vent ; rugosité, voile et inclinaison changent le résultat", [("Rn", 1e3, 1e8, "nombre de Reynolds")], CD_CYLINDRE=CD_CYLINDRE)


class Fardage:
    """Éléments exposés au vent, chacun avec sa hauteur, son vent, ses deux surfaces et ses deux coefficients."""
    nom, famille = "fardage", "vent"
    depuis_route = False                   # True : AWA mesuré depuis la route, comme dans S2

    def __init__(self, placement, elements):
        """elements : {nom : dict(h, l_face, l_cote, Cd_face, Cd_cote, c_gite, x, z)}."""
        self.placement, self.elements, self.table = placement, elements, None
        self.composantes = {n: Composante((FARDAGE_ORC,), "D", "AWA") for n in elements}
        self.choix = dict.fromkeys(elements, FARDAGE_ORC)

    def importer(self, entete, colonnes):
        """Remplace tous les éléments par une table : AWA_deg ; CdA_m2, et ClA_m2 si on la connaît. x_m et z_m (point d'application, repère du bateau) dans l'en-tête."""
        if not {"x_m", "z_m"} <= set(entete):
            raise ValueError("L'en-tête doit donner x_m et z_m, le point où la traînée s'applique.")
        self.table = Courbe(colonne(colonnes, "AWA_deg"), colonne(colonnes, "CdA_m2"), "Fardage"), *(float(entete[c].replace(",", ".")) for c in ("x_m", "z_m"))
        self.portance = Courbe(colonnes["AWA_deg"], colonnes["ClA_m2"], "Portance du fardage") if "ClA_m2" in colonnes else None

    def efforts(self, e, bateau):
        repere = bateau.placer(*self.placement)
        torseurs, lignes, route = [], {}, e.derive / DEG * (not self.depuis_route)
        exposes = {"table importée": dict(x=self.table[1], z=self.table[2])} if self.table else {n: v for n, v in self.elements.items() if self.choix[n]}
        for nom, v in exposes.items():
            x, y, z = repere.point((v["x"], 0.0, v["z"]))
            a = vent_apparent(e, z, depuis_route=self.depuis_route, pour=nom)
            if self.table:
                r = TABLE_FARDAGE(AWS=a["AWS"], CdA=self.table[0](abs(a["AWA"])), ClA=self.portance(abs(a["AWA"])) if self.portance else 0.0, rho=RHO_AIR)
            else:
                r = FARDAGE_ORC(nom, AWS=a["AWS"], AWA=a["AWA"], gite=e.gite / DEG, rho=RHO_AIR, **{c: v[c] for c in ("h", "l_face", "l_cote", "Cd_face", "Cd_cote", "c_gite")})
            sens = (a["AWA"] + route) * DEG                                    # la traînée pousse dans le sens du vent apparent
            L = r.get("L", 0.0)
            t = Torseur(-r["D"] * cos(sens) + L * sin(sens), r["D"] * sin(sens) + L * cos(sens), x=x, y=y, z=z)
            torseurs.append(t)
            lignes[nom] = dict(z=z, AWS=a["AWS"], AWA=a["AWA"], CdA=r.get("CdA", 2 * r["D"] / (RHO_AIR * a["AWS"] ** 2)), D=r["D"], Fx=t.Fx, Fy=t.Fy, Mx=t.en().Mx)
        yield "fardage", torseurs, dict(trainee=sum(l["D"] for l in lignes.values()), lignes=lignes, alertes=[], connus={"AWS": lignes["mât"]["AWS"]} if "mât" in lignes else {}, parts={n: (l["D"], "N") for n, l in lignes.items()})
