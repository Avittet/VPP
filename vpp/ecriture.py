# -*- coding: utf-8 -*-
"""Écriture mathématique (LaTeX) d'une ligne de calcul, tirée du texte que le VPP exécute. Rien n'est recopié à la main.

    equation("CDi", "S/(pi*h_eff**2)")                      ->  C_{D,i} = \\dfrac{S}{\\pi \\cdot {h_{\\text{eff}}}^{2}}
    equation("CDi", "S/(pi*h_eff**2)", {"S": 92.5, ...})    ->  la même, avec les valeurs
"""
import ast
import re

# Écriture des noms courts ; les autres suivent les règles de « symbole ».
SYMBOLES = dict(rho=r"\rho", nu=r"\nu", pi=r"\pi", theta=r"\theta", lam=r"\lambda", Rn_theta=r"R_{n\theta}", tau=r"\tau", beta=r"\beta", CL="C_L", CD="C_D", CD0="C_{D0}", CL0="C_{L0}", CDv="C_{D,v}", CDi="C_{D,i}",
                CLmax=r"C_{L,\max}", CLb=r"C_{L\beta}", lR=r"\ell_R", dR=r"\Delta R", CdA="C_D A", Cd_face=r"C_{D,\text{face}}", Cd_cote=r"C_{D,\text{côté}}", CL_quille=r"C_{L,\text{quille}}",
                CL_GV=r"C_{L,\text{GV}}", CD_GV=r"C_{D,\text{GV}}", CL_FOC=r"C_{L,\text{foc}}", CD_FOC=r"C_{D,\text{foc}}", CL_SPI=r"C_{L,\text{spi}}", CD_SPI=r"C_{D,\text{spi}}",
                CL_GV_REGLABLE=r"C_{L,\text{GV réglable}}", CD_GV_REGLABLE=r"C_{D,\text{GV réglable}}", CL_FOC_REGLABLE=r"C_{L,\text{foc réglable}}", CL_gv=r"C_{L,\text{gv}}",
                CL_foc=r"C_{L,\text{foc}}", CL_spi=r"C_{L,\text{spi}}", CD_gv=r"C_{D,\text{gv}}", cl_2D=r"c_{l,\text{2D}}", CL_table=r"C_{L,\text{table}}", CD_table=r"C_{D,\text{table}}",
                CD_profil=r"C_{D,\text{profil}}", K_HAUTEUR=r"K_{\text{hauteur}}", CD_CYLINDRE=r"C_{D,\text{cylindre}}", ENERGIE_25="E_{25}", ENERGIE_45="E_{45}", ENERGIE_75="E_{75}")
ACCENTS = dict(derive="dérive", gite="gîte", derapage="dérapage", epaisseur="épaisseur", fleche="flèche", deviation="déviation", reglable="réglable", symetrique="symétrique", cote="côté",
               maitre="maître", portance="portance", trainee="traînée", cisaillement="cisaillement")
TRIGO = {"cos": r"\cos", "sin": r"\sin", "tan": r"\tan"}


def symbole(nom):
    """Nom Python -> symbole : h_eff -> h indice eff ; Rn -> R indice n ; incidence -> le mot, en romain."""
    if nom in SYMBOLES:
        return SYMBOLES[nom]
    if "(" in nom:                                                                                           # fonction : X(theta)
        f, variable = nom.rstrip(")").split("(")
        return rf"{symbole(f)}\!\left({symbole(variable)}\right)"
    if "_" in nom:
        base, indice = nom.split("_", 1)
        base = f"{{{symbole(base)}}}" if "_" in symbole(base) else symbole(base)                             # LaTeX refuse deux indices de suite
        return f"{base}_{{{indice}}}" if len(indice) == 1 else rf"{base}_{{\text{{{ACCENTS.get(indice, indice.replace('_', ' '))}}}}}"
    if m := re.fullmatch(r"([A-Za-z])(\d+)", nom) or re.fullmatch(r"([A-Z])([a-z]{1,2})", nom):
        return f"{m[1]}_{{{m[2]}}}"
    return nom if len(nom) == 1 else rf"\text{{{ACCENTS.get(nom, nom)}}}"


def nombre_tex(v):
    """Résultat d'un calcul, à la française, 4 chiffres significatifs."""
    if v == int(v) and abs(v) < 1e5:
        return str(int(v))
    m, p = f"{v:.3e}".split("e")
    if -4 <= int(p) < 5:
        return f"{v:.{max(0, 3 - int(p))}f}".rstrip("0").rstrip(".").replace(".", "{,}")
    return _puissance(m, int(p))


def _valeur(v):
    """(écriture, priorité) d'un nombre : une puissance de dix se met entre parenthèses avant d'être élevée à une puissance."""
    t = nombre_tex(v)
    return t, 1 if v < 0 else 2 if r"\cdot" in t else 3 if "^" in t else 4


def _puissance(m, p):
    m = m.rstrip("0").rstrip(".").replace(".", "{,}") if "." in m else m
    return rf"10^{{{p}}}" if m == "1" else rf"{m} \cdot 10^{{{p}}}"


def equation(nom, expression, valeurs=None, courbes=(), locales=(), espace=None):
    """Ligne « nom = expression » en LaTeX.

    valeurs : {nom : nombre}, écrits à la place des symboles ; courbes : fonctions lues dans une table, dont on écrit alors la valeur lue ;
    locales : fonctions définies par une ligne précédente ; espace : de quoi les évaluer. Les nombres du texte gardent tous leurs chiffres.
    """
    e, arbre = _Ecriture(expression, valeurs, courbes, locales, espace or {}), ast.parse(expression, mode="eval").body
    if isinstance(arbre, ast.Call) and arbre.func.id == "solution":                                          # équation à résoudre : gauche = droite
        gauche, droite = (e.tex(n)[0] for n in arbre.args[:2])
        return rf"{symbole(nom)} \text{{ tel que }} {gauche} = {droite}"
    return f"{symbole(nom)} = {e.tex(arbre)[0]}"


def _entre(t, niveau, minimum):
    """Parenthèses si l'opération est moins prioritaire que « minimum » (1 : somme, 2 : produit, 3 : fraction, 4 : terme seul)."""
    return rf"\left({t}\right)" if niveau < minimum else t


class _Ecriture:
    def __init__(self, texte, valeurs, courbes, locales, espace):
        self.texte, self.valeurs, self.courbes, self.locales, self.espace = texte, valeurs, courbes, locales, espace

    def tex(self, n, petit=False):
        """(écriture, priorité). petit : dans une fraction."""
        return getattr(self, "_" + type(n).__name__)(n, petit)

    def _Constant(self, n, petit):
        texte = ast.get_source_segment(self.texte, n)
        return (_puissance(*(lambda m, p: (m, int(p)))(*texte.split("e"))) if "e" in texte else texte.replace(".", "{,}")), 4

    def _Name(self, n, petit):
        if self.valeurs is None or n.id not in self.valeurs:
            return symbole(n.id), 4
        return _valeur(self.valeurs[n.id])

    def _UnaryOp(self, n, petit):
        return "-" + _entre(*self.tex(n.operand, petit), 2), 1

    def _BinOp(self, n, petit):
        if isinstance(n.op, ast.Div):
            return rf"{chr(92)}{'frac' if petit else 'dfrac'}{{{self.tex(n.left, True)[0]}}}{{{self.tex(n.right, True)[0]}}}", 3
        if isinstance(n.op, ast.Pow):
            negatif = isinstance(n.right, ast.UnaryOp)
            fraction = n.right.operand if negatif else n.right
            fraction = fraction if isinstance(fraction, ast.BinOp) and isinstance(fraction.op, ast.Div) else None
            exposant = "-" * negatif + "/".join(self.tex(x)[0] for x in (fraction.left, fraction.right)) if fraction else self.tex(n.right, True)[0]
            if isinstance(n.left, ast.Call) and n.left.func.id in TRIGO:                                     # cos(x)**2 -> cos² x
                f = TRIGO[n.left.func.id]
                return self.tex(n.left, petit)[0].replace(f, f + f"^{{{exposant}}}", 1), 4
            return f"{{{_entre(*self.tex(n.left, petit), 4)}}}^{{{exposant}}}", 4
        gauche, (droite, niveau) = self.tex(n.left, petit), self.tex(n.right, petit)
        if isinstance(n.op, ast.Mult):
            return rf"{gauche[0] if isinstance(n.left, ast.UnaryOp) else _entre(*gauche, 2)} \cdot {_entre(droite, niveau, 2)}", 2
        plus, somme = isinstance(n.op, ast.Add), isinstance(n.right, ast.BinOp) and isinstance(n.right.op, (ast.Add, ast.Sub))
        return f"{gauche[0]} {'+' if plus else '-'} {rf'{chr(92)}left({droite}{chr(92)}right)' if droite.startswith('-') or somme and not plus else droite}", 1

    def _Call(self, n, petit):
        f, args = n.func.id, n.args
        dedans = lambda x: self.tex(x, petit)
        if f in self.courbes:                                                                                # courbe : son nom, ou la valeur lue
            if self.valeurs is None:
                return rf"{symbole(f)}\!\left({dedans(args[0])[0]}\right)", 4
            return _valeur(eval(ast.get_source_segment(self.texte, n), {**self.espace, **self.valeurs}))
        if f in self.locales:
            return rf"{symbole(f)}\!\left({dedans(args[0])[0]}\right)", 4
        if f == "integrale":
            return rf"\int_{{{self.tex(args[2], True)[0]}}}^{{{self.tex(args[3], True)[0]}}} {_entre(*dedans(args[0]), 2)} \; d{symbole(args[1].id)}", 2
        if f in TRIGO:                                                                                       # angle en degrés dans le texte
            degres = isinstance(args[0], ast.Call) and args[0].func.id == "radians"
            angle = dedans(args[0].args[0] if degres else args[0])[0]
            return rf"{TRIGO[f]}\!\left({angle}{'^{'+chr(92)+'circ}' if degres and self.valeurs is not None else ''}\right)", 4
        if f == "sqrt":
            return rf"\sqrt{{{dedans(args[0])[0]}}}", 4
        if f == "abs":
            return rf"\left|{dedans(args[0])[0]}\right|", 4
        if f == "radians":
            return rf"{_entre(*dedans(args[0]), 2)} \cdot \tfrac{{\pi}}{{180}}", 2
        if f == "degrees" and isinstance(args[0], ast.Call) and args[0].func.id == "atan2":
            y, x = args[0].args
            return rf"\arctan \dfrac{{{self.tex(y, True)[0]}}}{{{self.tex(x, True)[0]}}}", 3
        if f == "degrees":
            return rf"\tfrac{{180}}{{\pi}} \cdot {_entre(*dedans(args[0]), 2)}", 2
        nom = {"log10": r"\log_{10}", "log": r"\ln", "exp": r"\exp", "min": r"\min", "max": r"\max"}[f]
        return rf"{nom}\!\left({(chr(92) + ',;' + chr(92) + '; ').join(dedans(a)[0] for a in args)}\right)", 4
