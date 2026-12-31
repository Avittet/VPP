# -*- coding: utf-8 -*-
"""Repères et torseurs.

Trois niveaux de repères, chacun placé dans le précédent :

    route      x le long de la vitesse du bateau, y horizontal vers sous le vent, z vers le haut, eau en z = 0.
               C'est le repère route de S2. Tous les efforts y sont additionnés, au point O.
    bateau     attaché au bateau : O au tableau arrière, dans l'axe, à la flottaison ; x avant, y sous le vent, z haut.
               Placé dans le repère route par la dérive, l'assiette, la gîte et l'enfoncement.
    élément    attaché à chaque élément (appendice, voiles, coque...), placé dans le bateau par une origine et trois angles.
               Appendice : origine au bord d'attaque de la cale basse, là où il sort de la coque.

Angles nuls, tous les repères ont les mêmes axes : x vers l'avant, y vers sous le vent, z vers le haut.
Sens positif des angles, vus sur un appendice vertical qui descend :

    cant       le bas part vers le vent       une gîte sous le vent est un cant positif de tout le bateau
    rake       le bas part vers l'avant       une étrave qui monte est un rake positif de tout le bateau
    calage     le bord d'attaque part vers le vent, autour de l'axe de l'appendice (c'est l'angle de barre d'un safran)
    derive     l'étrave part vers le vent par rapport à la route (le bateau dérape sous le vent)

Le bateau est vu amures à tribord (sous le vent = bâbord) : (x, y, z) est alors un repère direct.

Signe des moments :
    Mx < 0  fait gîter sous le vent     Mx > 0  redresse
    My > 0  enfonce l'étrave            My < 0  la soulève
    Mz > 0  fait abattre                Mz < 0  fait lofer
"""
from math import asin, atan2, cos, pi, sin
from typing import NamedTuple

DEG = pi / 180                 # 1 degré en radians
NOEUD = 1852 / 3600            # 1 nœud en m/s
G = 9.81                       # pesanteur (m/s²)
RHO_EAU, RHO_AIR = 1025.0, 1.225   # masses volumiques (kg/m³)
NU_EAU = 1.1892e-6             # viscosité cinématique de l'eau de mer à 15 °C (m²/s)

IDENTITE = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


def rotation(cant=0.0, rake=0.0, lacet=0.0):
    """Matrice de passage du repère tourné vers son parent (angles en rad). Ses colonnes sont les axes du repère tourné.

    Rotations faites dans l'ordre cant (autour de x), rake (autour de y), lacet (autour de z) :
    R = Rz(-lacet) · Ry(-rake) · Rx(-cant). Les signes moins donnent les sens positifs décrits en tête de fichier.
    """
    c1, s1, c2, s2, c3, s3 = cos(cant), sin(cant), cos(rake), sin(rake), cos(lacet), sin(lacet)
    return ((c3 * c2, c3 * s1 * s2 + s3 * c1, -c3 * c1 * s2 + s3 * s1),
            (-s3 * c2, -s3 * s1 * s2 + c3 * c1, s3 * c1 * s2 + c3 * s1),
            (s2, -s1 * c2, c1 * c2))


def produit(A, B):
    """Produit de deux matrices 3 x 3."""
    return tuple(tuple(a[0] * B[0][j] + a[1] * B[1][j] + a[2] * B[2][j] for j in range(3)) for a in A)


class Repere(NamedTuple):
    """Un repère : son origine (m) et sa matrice, exprimées dans le repère parent."""
    origine: tuple = (0.0, 0.0, 0.0)
    R: tuple = IDENTITE

    def vecteur(self, v):
        """Vecteur (force, vitesse, direction) donné dans ce repère -> ses composantes dans le parent."""
        return tuple(r[0] * v[0] + r[1] * v[1] + r[2] * v[2] for r in self.R)

    def point(self, p):
        """Point donné dans ce repère -> ses coordonnées dans le parent."""
        v = self.vecteur(p)
        return self.origine[0] + v[0], self.origine[1] + v[1], self.origine[2] + v[2]

    def vecteur_local(self, v):
        """Vecteur donné dans le parent -> ses composantes dans ce repère."""
        R = self.R
        return tuple(R[0][j] * v[0] + R[1][j] * v[1] + R[2][j] * v[2] for j in range(3))

    def placer(self, origine, cant=0.0, rake=0.0, calage=0.0):
        """Repère d'un élément posé dans celui-ci, exprimé dans le même parent que celui-ci.

        Le calage tourne l'élément autour de son propre axe z, avant le cant et le rake.
        """
        R = self.R
        if cant or rake:
            R = produit(R, rotation(cant, rake))
        if calage:
            R = produit(R, rotation(lacet=calage))
        return Repere(self.point(origine), R)

    def angles(self):
        """(cant, rake, lacet) de ce repère par rapport au parent, en rad."""
        R = self.R
        return atan2(-R[2][1], R[2][2]), asin(max(-1.0, min(1.0, R[2][0]))), atan2(-R[1][0], R[0][0])


def repere_bateau(derive=0.0, gite=0.0, assiette=0.0, enfoncement=0.0, pivot=(0.0, 0.0, 0.0)):
    """Repère du bateau dans le repère route.

    pivot : point du bateau (m, bateau droit) qui ne bouge pas quand le bateau gîte ou change d'assiette ;
    enfoncement (m) positif quand le bateau descend.
    """
    incline = Repere((0.0, 0.0, 0.0), rotation(gite, assiette))
    px, py, pz = incline.point(pivot)
    route = Repere((0.0, 0.0, 0.0), rotation(lacet=derive))
    origine = route.point((pivot[0] - px, pivot[1] - py, pivot[2] - pz - enfoncement))
    return Repere(origine, produit(route.R, incline.R))


class Torseur(NamedTuple):
    """Force (N), moment (N.m) et point où ce moment est donné (m), dans le repère route.

    Une force appliquée en un point est le cas simple : moment nul en ce point.
    """
    Fx: float = 0.0
    Fy: float = 0.0
    Fz: float = 0.0
    Mx: float = 0.0
    My: float = 0.0
    Mz: float = 0.0
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0

    def en(self, x=0.0, y=0.0, z=0.0):
        """Même torseur, moment donné au point Q = (x, y, z). Formule de Varignon (S1) : M_Q = M_P + QP ∧ F."""
        rx, ry, rz = self.x - x, self.y - y, self.z - z
        return Torseur(self.Fx, self.Fy, self.Fz,
                       self.Mx + ry * self.Fz - rz * self.Fy,
                       self.My + rz * self.Fx - rx * self.Fz,
                       self.Mz + rx * self.Fy - ry * self.Fx,
                       x, y, z)


def somme(torseurs, x=0.0, y=0.0, z=0.0):
    """Somme de plusieurs torseurs, moment donné en (x, y, z)."""
    total = [0.0] * 6
    for t in torseurs:
        for i, valeur in enumerate(t.en(x, y, z)[:6]):
            total[i] += valeur
    return Torseur(*total, x, y, z)


def couple_dans_route(derive, Mx=0.0, My=0.0):
    """Couple du poids et de la poussée, donné autour des axes horizontaux du bateau (longueur, largeur) -> le même dans le repère route."""
    x, y, _ = Repere(R=rotation(lacet=derive)).vecteur((Mx, My, 0.0))
    return Torseur(Mx=x, My=y)


def torseur_dans_route(repere, F, M=(0.0, 0.0, 0.0), point=(0.0, 0.0, 0.0)):
    """Torseur donné dans les axes d'un élément, en un point de cet élément -> le même dans le repère route."""
    return Torseur(*repere.vecteur(F), *repere.vecteur(M), *repere.point(point))
