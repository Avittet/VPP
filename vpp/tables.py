# -*- coding: utf-8 -*-
"""Courbes données par points et lecture des tables CSV.

On n'extrapole jamais : hors des points donnés, la courbe garde la valeur du bord pour que le solveur puisse continuer
à chercher, et « contient » renvoie False ; le résultat final porte alors une alerte.
"""
from bisect import bisect_right


class Courbe:
    """y en fonction de x. Droite entre les points ; lisse = True : cubique qui passe par les points sans osciller (PCHIP)."""

    def __init__(self, x, y, nom="courbe", source="", lisse=False):
        self.x, self.y, self.nom, self.source = [float(v) for v in x], [float(v) for v in y], nom, source
        if len(self.x) != len(self.y) or len(self.x) < 2:
            raise ValueError(f"{nom} : il faut au moins deux points, et autant de x que de y.")
        if any(b <= a for a, b in zip(self.x, self.x[1:])):
            raise ValueError(f"{nom} : la première colonne doit être croissante, sans doublon.")
        self.pentes = None
        if lisse:
            from scipy.interpolate import PchipInterpolator
            self.pentes = [float(p) for p in PchipInterpolator(self.x, self.y).derivative()(self.x)]

    def contient(self, x):
        return self.x[0] <= x <= self.x[-1]

    def __call__(self, x):
        if x <= self.x[0]:
            return self.y[0]
        if x >= self.x[-1]:
            return self.y[-1]
        i = bisect_right(self.x, x) - 1
        h, y0, y1 = self.x[i + 1] - self.x[i], self.y[i], self.y[i + 1]
        t = (x - self.x[i]) / h
        if self.pentes is None:
            return y0 + (y1 - y0) * t
        return ((1 + 2 * t) * (1 - t) ** 2 * y0 + t * (1 - t) ** 2 * h * self.pentes[i]
                + t * t * (3 - 2 * t) * y1 + t * t * (t - 1) * h * self.pentes[i + 1])


def _nombre(texte, ligne, colonne):
    try:
        return float(texte.strip().replace(",", "."))
    except ValueError:
        raise ValueError(f"Ligne {ligne}, colonne « {colonne} » : « {texte.strip()} » n'est pas un nombre.") from None


def lire_csv(texte):
    """Renvoie (entete, colonnes) : deux dictionnaires.

    Lignes « # nom = valeur ; nom = valeur » : l'en-tête. Première autre ligne : le nom des colonnes.
    Séparateur « ; » (virgule décimale acceptée) ou « , » (point décimal obligatoire).
    """
    entete, colonnes, noms, sep = {}, {}, None, ";"
    for n, ligne in enumerate(texte.lstrip("\ufeff").splitlines(), start=1):
        ligne = ligne.strip()
        if not ligne:
            continue
        if ligne.startswith("#"):
            for morceau in ligne.lstrip("# ").split(";"):
                if "=" in morceau:
                    cle, valeur = morceau.split("=", 1)
                    entete[cle.strip()] = valeur.strip()
            continue
        if noms is None:
            sep = ";" if ";" in ligne else ","
            noms = [c.strip() for c in ligne.split(sep)]
            colonnes = {c: [] for c in noms}
            continue
        cases = ligne.split(sep)
        if len(cases) != len(noms):
            raise ValueError(f"Ligne {n} : {len(cases)} valeurs pour {len(noms)} colonnes. Séparateur lu : « {sep} ».")
        for nom, case in zip(noms, cases):
            colonnes[nom].append(_nombre(case, n, nom))
    if noms is None or not colonnes[noms[0]]:
        raise ValueError("Table vide : il faut une ligne de noms de colonnes, puis des valeurs.")
    return entete, colonnes


def colonne(colonnes, nom):
    """Colonne demandée, avec un message clair si elle manque."""
    if nom not in colonnes:
        raise ValueError(f"Colonne « {nom} » absente. Colonnes lues : {', '.join(colonnes)}.")
    return colonnes[nom]
