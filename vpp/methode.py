# -*- coding: utf-8 -*-
"""Une méthode de calcul : ses formules, d'où elles viennent, comment on les a obtenues et jusqu'où elles valent.

Les formules ne sont écrites qu'une fois, sous forme de texte. Ce texte est le code exécuté par le VPP et c'est aussi
ce que l'interface affiche avec les valeurs : ce qu'on lit est exactement ce qui est calculé.

Trois écritures en plus des opérations courantes :
    lam = solution(gauche, droite, 0.1, 9)          lam est la valeur, entre 0,1 et 9, pour laquelle gauche = droite
    f(theta) = expression                           fonction utilisée dans les lignes suivantes
    R = integrale(f(theta), theta, 0, pi/2)         intégrale
"""
import ast
import math
from typing import NamedTuple

import numpy as np
from scipy.optimize import brentq

from .ecriture import equation

_NOEUDS = [((1 + float(x)) / 2, float(w) / 2) for x, w in zip(*np.polynomial.legendre.leggauss(120))]


def solution(ecart, mini, maxi):
    """Valeur où « ecart » s'annule. S'il ne change pas de signe entre les bornes, on rend la borne la plus proche de l'équilibre."""
    a, b = ecart(mini), ecart(maxi)
    return brentq(ecart, mini, maxi, xtol=1e-10) if a * b < 0 else mini if abs(a) < abs(b) else maxi


def integrale(f, a, b):
    """Intégrale par la méthode de Gauss, 120 points."""
    return (b - a) * sum(w * f(a + (b - a) * x) for x, w in _NOEUDS)


FONCTIONS = dict(pi=math.pi, sqrt=math.sqrt, sin=math.sin, cos=math.cos, tan=math.tan, atan2=math.atan2, log10=math.log10, log=math.log,
                 exp=math.exp, radians=math.radians, degrees=math.degrees, abs=abs, min=min, max=max, solution=solution, integrale=integrale)


def nombre(v):
    """Nombre lisible, à la française : 4 chiffres significatifs, puissance de dix si besoin."""
    if abs(v) < 1e-12:
        return "0"
    if 1e-3 <= abs(v) < 1e5:
        texte = f"{v:.{max(0, 3 - math.floor(math.log10(abs(v))))}f}"
        texte = texte.rstrip("0").rstrip(".") if "." in texte else texte
    else:
        m, p = f"{v:.3e}".split("e")
        puissance = "10" + str(int(p)).translate(str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹"))
        m = m.rstrip("0").rstrip(".")
        texte = puissance if m == "1" else f"{m} × {puissance}"
    return texte.replace(".", ",").replace("-", "−")


class _EnPython(ast.NodeTransformer):
    """solution(g, d, a, b) devient solution(lambda nom: g - d, a, b) ; integrale(f, x, a, b) devient integrale(lambda x: f, a, b)."""

    def __init__(self, nom):
        self.nom = nom

    def visit_Call(self, n):
        self.generic_visit(n)
        fonction = lambda variable, corps: ast.Lambda(ast.arguments([], [ast.arg(variable)], None, [], [], None, []), corps)
        if n.func.id == "solution":
            n.args = [fonction(self.nom, ast.BinOp(n.args[0], ast.Sub(), n.args[1])), *n.args[2:]]
        elif n.func.id == "integrale":
            n.args = [fonction(n.args[1].id, n.args[0]), *n.args[2:]]
        return n


class Limite(NamedTuple):
    """Une limite de validité, avec la valeur du bateau."""
    explication: str
    mini: float
    maxi: float
    valeur: float

    @property
    def respectee(self):
        return self.mini <= self.valeur <= self.maxi


class Methode:
    """nature     : « théorie », « bassin de carène », « soufflerie », « règle de jauge »... : l'origine en un mot
    source     : référence complète, avec la page
    obtention  : comment la formule a été obtenue, en une phrase
    entrees    : {nom : (unité, valeur d'exemple, explication)}
    formules   : une ligne par étape, « nom = expression   # unité ; explication »
    hypotheses : ce que la formule suppose, en une phrase
    domaine    : limites chiffrées, [(expression, minimum, maximum, explication)]
    tables     : courbes utilisées dans les formules (voir tables.py)
    """
    journal = []                  # chaque calcul y est noté : (méthode, valeurs, pour quoi) ; Bateau.bilan en ouvre un neuf pour chaque élément

    def __init__(self, nom, nature, source, obtention, entrees, formules, hypotheses="", domaine=(), **tables):
        self.nom, self.nature, self.source, self.obtention, self.entrees, self.hypotheses, self.domaine, self.tables = nom, nature, source, obtention, entrees, hypotheses, domaine, tables
        self.lignes = []
        for ligne in filter(None, map(str.strip, formules.splitlines())):
            calcul, _, note = ligne.partition("#")
            resultat, expression = (m.strip() for m in calcul.split("=", 1))
            unite, _, explication = (m.strip() for m in note.partition(";"))
            self.lignes.append((resultat, expression, unite, explication))
        corps = ""
        for nom_ligne, expression, *_ in self.lignes:
            python = ast.unparse(_EnPython(nom_ligne).visit(ast.parse(expression, mode="eval")))
            fonction, _, variable = nom_ligne.rstrip(")").partition("(")
            corps += f"    {fonction} = {f'lambda {variable}: ' if variable else ''}{python}\n"
        self.resultats = [l[0] for l in self.lignes if "(" not in l[0]]
        espace = {**FONCTIONS, **tables}
        exec(f"def calcul({', '.join(entrees)}):\n{corps}    return dict({', '.join(f'{n}={n}' for n in self.resultats)})", espace)
        self._calcul = espace["calcul"]

    def __call__(self, pour="", **valeurs):
        """Résultat de chaque ligne, dans un dictionnaire. Toutes les entrées sont obligatoires : aucune valeur cachée. pour : objet du calcul, « mât » par exemple."""
        Methode.journal.append((self, valeurs, pour))
        return self._calcul(**valeurs)

    def exemple(self):
        return {n: v for n, (_, v, _) in self.entrees.items()}

    def detail(self, **valeurs):
        """[(nom, équation en LaTeX, la même avec les valeurs, résultat ou None pour une fonction, unité, explication)], pour l'affichage."""
        connus, lignes, resultats, espace = dict(valeurs), [], self._calcul(**valeurs), {**FONCTIONS, **self.tables}
        locales = [l[0].split("(")[0] for l in self.lignes if "(" in l[0]]
        for nom, expression, unite, explication in self.lignes:
            lignes.append((nom, equation(nom, expression, None, self.tables, locales), equation(nom, expression, connus, self.tables, locales, espace), resultats.get(nom), unite, explication))
            if nom in resultats:
                connus[nom] = resultats[nom]
        return lignes

    def limites(self, **valeurs):
        """Limites chiffrées, avec la valeur calculée pour ces entrées."""
        espace = {**FONCTIONS, **self.tables, **valeurs, **self._calcul(**valeurs)}
        return [Limite(explication, mini, maxi, eval(expression, espace)) for expression, mini, maxi, explication in self.domaine]


class Composante(NamedTuple):
    """Une part de l'effort d'un élément, et les méthodes qui savent la calculer. Le choix se fait dans « element.choix[type] » ; None : non comptée.

    sortie : résultat comparé d'une méthode à l'autre ; axe : entrée selon laquelle on le trace ; autres : méthodes montrées pour comparer, que le
    VPP ne peut pas utiliser ; facultative = False : toujours comptée.
    """
    methodes: tuple
    sortie: str
    axe: str
    autres: tuple = ()
    facultative: bool = True
