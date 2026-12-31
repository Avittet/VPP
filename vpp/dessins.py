# -*- coding: utf-8 -*-
"""Figures interactives de la page : glisser pour se déplacer, molette pour zoomer, double-clic pour la vue entière.

Chaque figure est une description (listes et dictionnaires) que la bibliothèque Plotly, déjà présente dans la page, dessine dans le navigateur.
Orange : vent ; bleu acier : eau ; bleu nuit : table importée ; gris : autres méthodes, pour comparer.
"""
from itertools import cycle
from math import cos, hypot, pi, sin, sqrt

import marimo as mo
import numpy as np
from marimo._plugins.core.web_component import build_stateless_plugin

from .appendices import SANS_PORTANCE
from .attitude import coque_approchee, placer, poser, silhouettes
from .fiche import longueur as longueur_de
from .reperes import DEG, G, NOEUD, RHO_EAU, produit, repere_bateau
from .voiles import aire_et_centre, contours

NUIT, ENCRE, GRIS, ACIER, ORANGE, BRUN = "#0B2545", "#0B1F33", "#5B6B7A", "#2E5A88", "#E8590C", "#9A3412"
CARTE, FILET, CLAIR = "#E3EAF1", "#C5D1DD", "#8FA3B5"
TIRET = {"-": "solid", "--": "dash", ":": "dot"}


def _voile(couleur, opacite):
    """Couleur transparente, pour remplir une forme."""
    return f"rgba({int(couleur[1:3], 16)},{int(couleur[3:5], 16)},{int(couleur[5:], 16)},{opacite})"


def _liste(valeurs):
    return [float(f"{float(v):.6g}") for v in valeurs]


def _fr(v, n=0):
    return f"{v:.{n}f}".replace(".", ",").replace("-", "−")


class Figure:
    """Une ou plusieurs vues côte à côte, ou l'une sous l'autre. hauteur : en pixels, ou liste de celles de chaque rangée ; largeurs : parts de chaque colonne ; ecart : vide entre les colonnes."""

    def __init__(self, colonnes=1, hauteur=360, largeurs=None, ecart=0.08):
        hauteurs = hauteur if isinstance(hauteur, (list, tuple)) else [hauteur]
        self.traces, self.hauteur = [], sum(hauteurs)
        self.page = dict(height=self.hauteur, margin=dict(l=52, r=12, t=34, b=44), paper_bgcolor="white", plot_bgcolor="white", showlegend=False, dragmode="pan", hovermode="closest",
                         separators=", ", font=dict(family="Segoe UI, PT Sans, sans-serif", size=12, color=ENCRE), annotations=[], shapes=[])
        parts = largeurs or [1] * colonnes
        bords, x = [], 0.0
        for p in parts:
            l = p / sum(parts) * (1 - ecart * (colonnes - 1))
            bords.append([x, x + l])
            x += l + ecart
        self.vues, utile, haut = [], self.hauteur - 78, 1.0                    # 78 : marges du haut et du bas de la figure
        for rang, h in enumerate(hauteurs):                                    # rangée, à partir du haut ; entre deux rangées, 48 pixels pour les graduations et 26 pour le titre
            bas = haut - (h - (39 if rang in (0, len(hauteurs) - 1) else 0) * (2 if len(hauteurs) == 1 else 1)) / utile
            for x in bords:
                self.vues.append(Vue(self, len(self.vues) + 1, x, [max(bas, 0.0) + (48 / utile if rang < len(hauteurs) - 1 else 0), haut - (26 / utile if rang else 0)]))
            haut = bas

    def html(self, molette=True):
        """molette : la molette zoome quand la souris est sur la figure ; sinon elle fait défiler la page."""
        reglages = dict(scrollZoom=molette, displaylogo=False, responsive=True, modeBarButtonsToRemove=["select2d", "lasso2d", "autoScale2d"])
        figure = build_stateless_plugin(component_name="marimo-plotly", args=dict(figure=dict(data=self.traces, layout=self.page), config=reglages))
        return mo.Html(f'<div style="height:{self.hauteur}px">{figure}</div>')                   # hauteur fixée : sans elle, zoomer fait remonter le texte sous la figure


class Vue:
    """Un repère de la figure : ses deux axes, ses courbes, ses textes."""

    def __init__(self, figure, k, x, y):
        n = "" if k == 1 else str(k)
        self.figure, self.x, self.y, self.pixels = figure, f"x{n}", f"y{n}", (y[1] - y[0]) * (figure.hauteur - 78)
        trait = dict(showgrid=True, gridcolor=CARTE, zeroline=False, showline=True, linecolor=FILET, ticks="", tickfont=dict(size=11, color=GRIS))
        self.axe_x = figure.page[f"xaxis{n}"] = dict(trait, domain=x, anchor=self.y, title=dict(font=dict(size=12, color=GRIS), standoff=6))
        self.axe_y = figure.page[f"yaxis{n}"] = dict(trait, domain=y, anchor=self.x, title=dict(font=dict(size=12, color=GRIS), standoff=6))

    def titres(self, titre, x="", y="", meme_echelle=False):
        self.axe_x["title"]["text"], self.axe_y["title"]["text"] = x, y
        if meme_echelle:
            self.axe_y.update(scaleanchor=self.x, scaleratio=1)
        self.figure.page["annotations"].append(dict(text=f"<b>{titre}</b>", xref=f"{self.x} domain", yref=f"{self.y} domain", x=0, y=1, yshift=17, xanchor="left", showarrow=False, font=dict(size=13, color=NUIT)))

    def cadre(self, x=None, y=None):
        """Partie montrée au départ, et au double-clic."""
        if x is not None:
            self.axe_x["range"] = _liste(x)
        if y is not None:
            self.axe_y["range"] = _liste(y)

    def trace(self, x, y, couleur, epaisseur=2.0, style="-", nom="", fond=0.0, points=False, texte=None):
        survol = dict(text=texte, hoverinfo="text") if texte else dict(hoverinfo="skip") if not nom else dict(hoverinfo="name") if fond else dict(hoverinfo="x+y+name")
        remplissage = dict(fill="toself", fillcolor=_voile(couleur, fond), hoveron="fills") if fond else {}
        self.figure.traces.append(dict(type="scatter", x=_liste(x), y=_liste(y), xaxis=self.x, yaxis=self.y, name=nom, mode="lines+markers" if points else "lines", marker=dict(size=5, color=couleur),
                                       line=dict(color=couleur, width=epaisseur, dash=TIRET[style]), hoverlabel=dict(namelength=-1), **survol, **remplissage))

    def courbes(self, courbes):
        """courbes : [(nom, x, y, couleur, style, épaisseur)]. Chaque nom est écrit au bout de sa courbe ; les noms qui se touchent sont écartés."""
        for nom, x, y, couleur, style, epaisseur in courbes:
            self.trace(x, y, couleur, epaisseur, style, nom.replace("<br>", " "), points=style == ":")
        gauche, droite = min(min(c[1]) for c in courbes), max(max(c[1]) for c in courbes)
        bas, haut = min(min(c[2]) for c in courbes), max(max(c[2]) for c in courbes)
        marge = 0.05 * (haut - bas or 1)
        self.cadre((gauche - 0.02 * (droite - gauche), droite + 0.33 * (droite - gauche)), (bas - marge, haut + 1.6 * marge))
        par_unite = self.pixels / (haut - bas + 2.6 * marge)
        bouts = sorted(([float(y[-1]) * par_unite, float(x[-1]), float(y[-1]), nom, couleur] for nom, x, y, couleur, *_ in courbes if nom), key=lambda b: b[0])
        places = [b[0] for b in bouts]
        besoin = lambda i: 8 + 7 * (bouts[i][3].count("<br>") + bouts[i - 1][3].count("<br>") + 1)
        for i in range(1, len(places)):                                       # on écarte vers le haut, puis on ramène sous le haut du cadre
            places[i] = max(places[i], places[i - 1] + besoin(i))
        for i in reversed(range(len(places))):
            places[i] = min(places[i], haut * par_unite if i == len(places) - 1 else places[i + 1] - besoin(i + 1))
        for place, (pixel, x, y, nom, couleur) in zip(places, bouts):
            self.texte(x, y, nom, GRIS if couleur in (CLAIR, FILET) else couleur, dx=6, dy=place - pixel, fond="rgba(255,255,255,0.75)")

    def texte(self, x, y, texte, couleur=ENCRE, dx=0, dy=0, ancre="left", taille=11, fond=None):
        """dx, dy : décalage en pixels, vers la droite et vers le haut."""
        self.figure.page["annotations"].append(dict(text=texte, x=float(x), y=float(y), xref=self.x, yref=self.y, xanchor=ancre, yanchor="middle", xshift=dx, yshift=dy, showarrow=False, align="left",
                                                    font=dict(size=taille, color=couleur), **(dict(bgcolor=fond, borderpad=1) if fond else {})))

    def marque(self, x, y, nom, couleur, taille=6, symbole="circle", bord=None):
        self.figure.traces.append(dict(type="scatter", mode="markers", x=[float(x)], y=[float(y)], xaxis=self.x, yaxis=self.y, name=nom, hoverinfo="x+y+name", hoverlabel=dict(namelength=-1),
                                       marker=dict(size=taille, color=couleur, symbol=symbole, line=bord or dict(width=0))))

    def point(self, x, y, texte="le bateau", ecrit=True):
        """Le bateau, à l'équilibre affiché. x : valeur de l'axe (puissance de dix sur un axe logarithmique)."""
        self.marque(10**x if self.axe_x.get("type") == "log" else x, y, texte.replace("<br>", " "), "white", 11, bord=dict(color=ENCRE, width=2))
        if ecrit:
            self.texte(x, y, texte, ENCRE, dx=10, dy=13, fond="rgba(255,255,255,0.75)")

    def fleche(self, depart, arrivee, couleur, epaisseur=2.2):
        self.figure.page["annotations"].append(dict(text="", x=float(arrivee[0]), y=float(arrivee[1]), ax=float(depart[0]), ay=float(depart[1]), xref=self.x, yref=self.y, axref=self.x, ayref=self.y,
                                                    showarrow=True, arrowhead=2, arrowsize=1, arrowwidth=epaisseur, arrowcolor=couleur))

    def ligne(self, valeur, couleur, style="-", verticale=False, epaisseur=1.2):
        bout = dict(xref=self.x, yref=f"{self.y} domain", x0=valeur, x1=valeur, y0=0, y1=1) if verticale else dict(xref=f"{self.x} domain", yref=self.y, x0=0, x1=1, y0=valeur, y1=valeur)
        self.figure.page["shapes"].append(dict(type="line", line=dict(color=couleur, width=epaisseur, dash=TIRET[style]), layer="below", **bout))


# ------------------------------------------------------------------------------------------------ comparaison des méthodes d'une composante
# entrée tracée en abscisse : (plage selon la valeur du bateau, unité affichée / unité du calcul, titre)
_AUTOUR = lambda v: (0.3 * v, 1.6 * v)
AXES = dict(V=(_AUTOUR, 1 / NOEUD, "vitesse (nds)"), TWS=(lambda v: (0.2 * v, 2.0 * v), 1 / NOEUD, "TWS (nds)"), AWS=(_AUTOUR, 1 / NOEUD, "AWS (nds)"), AWA=(lambda _: (0, 180), 1, "AWA (degrés)"),
            vitesse=(lambda v: (0, 1.6 * v), 1 / NOEUD, "vitesse du bateau (nds)"), CL=(lambda v: (0, max(1.6, 1.2 * v)) if v > 0.6 else (-0.2, 0.8), 1, "coefficient de portance C<sub>L</sub>"), flat=(lambda _: (0.42, 1), 1, "flat"),
            incidence=(lambda _: (-4, 12), 1, "incidence (degrés)"), gite=(lambda _: (0, 35), 1, "gîte (degrés)"), assiette=(lambda _: (-3, 3), 1, "assiette, étrave vers le haut (degrés)"), derive=(lambda _: (0, 10), 1, "angle de dérive (degrés)"), derapage=(lambda _: (0, 10), 1, "dérapage (degrés)"),
            k=(lambda _: (0, 0.5), 1, "facteur de forme k"), epaisseur=(lambda _: (0.02, 0.25), 1, "épaisseur / corde"), CL_quille=(lambda _: (0, 0.8), 1, "C<sub>L</sub> de la quille"), b=(_AUTOUR, 1, "envergure (m)"),
            z=(lambda _: (0.3, 30), 1, "hauteur au-dessus de l'eau (m)"), h=(lambda v: (0.2 * v, 2.5 * v), 1, "profondeur du foil (m)"), part=(lambda _: (0.05, 1.1), 1, "part du poids portée par la coque"))


def _souple(texte):
    """Coupe un nom long en deux lignes, pour l'écrire au bout d'une courbe."""
    mots, lignes = texte.split(), [""]
    for mot in mots:
        if len(lignes[-1]) + len(mot) > 22 and lignes[-1]:
            lignes.append("")
        lignes[-1] += (" " if lignes[-1] else "") + mot
    return "<br>".join(lignes[:3])


def comparer_methodes(composante, valeurs, choisie=None, tables=()):
    """Le résultat « sortie » de chaque méthode selon « axe », les autres entrées gardées. choisie : méthode comptée, en bleu.
    tables : [(nom, x, y)] en unités affichées. Renvoie None si aucune méthode ne dépend de cette entrée."""
    plage, facteur, titre = AXES[composante.axe]
    a, b = plage(valeurs[composante.axe]) if composante.axe in valeurs else (0, 1)
    xs, courbes, gris = np.linspace(a, b, 46), [], iter(((GRIS, "--"), (CLAIR, "-"), (GRIS, "-"), (CLAIR, "--"), (GRIS, "--")))
    for m in (*composante.methodes, *composante.autres):
        if composante.axe in m.entrees and composante.sortie in m.resultats:
            couleur, style = (ACIER, "-") if m is choisie else next(gris)
            ys = [m._calcul(**{n: x if n == composante.axe else valeurs[n] for n in m.entrees})[composante.sortie] for x in xs]
            courbes.append((_souple(m.nom), xs * facteur, ys, couleur, style, 2.6 if m is choisie else 1.8))
    if not courbes:
        return None
    courbes += [(_souple(nom), x, y, NUIT, ":", 1.6) for nom, x, y in tables]
    unite, explication = next((u, e) for m in (*composante.methodes, *composante.autres) for n, _, u, e in m.lignes if n == composante.sortie)
    fig = Figure(hauteur=350)
    vue = fig.vues[0]
    grandeur = explication.split(" ; ")[0]
    vue.titres(f"{grandeur[0].upper()}{grandeur[1:]}{f' ({unite})' if unite else ''}", titre)
    vue.courbes(courbes)
    if choisie and composante.axe in choisie.entrees:
        x = valeurs[composante.axe]
        vue.point(x * facteur, choisie._calcul(**{n: valeurs[n] for n in choisie.entrees})[composante.sortie])
    return fig


# ------------------------------------------------------------------------------------------------ vue d'ensemble de chaque page
def apercu(element, bateau, resultat, tables):
    """Figure en tête de page. tables : {nom d'élément : colonnes} des tables importées."""
    dessin = {"voiles": _voiles, "fardage": _fardage}.get(element.nom) or (_coque if element in [c for c, _ in bateau.coques] else _appendice)
    return dessin(element, bateau, resultat, tables.get(element.nom) or ("coque" in element.nom and tables.get("coque")) or None)


def _voiles(v, bateau, resultat, table):
    r, e = resultat.efforts["voiles"][1], resultat.etat
    fig = Figure(2)
    gauche, droite = fig.vues
    angles = list(range(10, 181, 2))
    polaire = [v.coefficients(a, 1.0, e.ris) for a in angles]
    courbes = [("C<sub>L</sub>, VPP", angles, [p["CL"] for p in polaire], ORANGE, "-", 2.4), ("C<sub>D</sub>, VPP", angles, [p["CD"] for p in polaire], ORANGE, "--", 2.4)]
    if table:
        courbes += [(f"C<sub>{c[1]}</sub>, table", table["AWA_deg"], table[c], NUIT, ":", 1.6) for c in ("CL", "CD")]
    gauche.titres("Voiles creuses (flat = 1), selon l'AWA", "AWA (degrés)")
    gauche.courbes(courbes)
    gauche.point(r["AWA"], r["CL"], "C<sub>L</sub> du bateau", False)
    gauche.point(r["AWA"], r["CD"], "C<sub>D</sub> du bateau", False)
    droite.titres(f"Quand on aplatit les voiles, AWA de {r['AWA']:.0f}°", "coefficient de traînée C<sub>D</sub>", "coefficient de portance C<sub>L</sub>")
    plat = [v.coefficients(r["AWA"], f, e.ris) for f in np.linspace(0.3, 1, 15)]
    droite.trace([p["CD"] for p in plat], [p["CL"] for p in plat], ORANGE, 2.4, nom="flat de 0,3 à 1")
    droite.texte(plat[0]["CD"], plat[0]["CL"], "flat = 0,3", BRUN, dx=8)
    droite.texte(plat[-1]["CD"], plat[-1]["CL"], "flat = 1", BRUN, dx=-10, dy=8, ancre="right")
    droite.point(r["CD"], r["CL"])
    droite.cadre((0, 1.15 * max(p["CD"] for p in (*plat, r))), (0, 1.12 * max(p["CL"] for p in (*plat, r))))
    return fig


def _fardage(f, bateau, resultat, table):
    fig = Figure(2, largeurs=(1, 1.1), ecart=0.12)
    gauche, droite = fig.vues
    efforts = sorted((l["D"], n) for n, l in resultat.efforts["fardage"][1]["lignes"].items())
    gauche.titres("Traînée de chaque élément, à l'équilibre (N)")
    fig.traces.append(dict(type="bar", orientation="h", x=_liste(v for v, _ in efforts), y=[n for _, n in efforts], xaxis=gauche.x, yaxis=gauche.y, marker=dict(color=BRUN), width=0.55,
                           text=[f"{v:.0f}" for v, _ in efforts], textposition="outside", cliponaxis=False, hoverinfo="x+y"))
    gauche.axe_y.update(showgrid=False, automargin=True)
    gauche.cadre((0, 1.25 * max((v for v, _ in efforts), default=1)))
    angles, gite = np.arange(0, 181, 3), abs(sin(resultat.etat.gite))
    CdA = lambda v: v["Cd_face"] * v["h"] * v["l_face"] * abs(np.cos(angles * DEG)) + v["Cd_cote"] * v["l_cote"] * (v["h"] + v["c_gite"] * v["l_face"] / 2 * gite) * np.sin(angles * DEG)
    total = sum((CdA(v) for n, v in f.elements.items() if f.choix[n]), 0 * angles)
    courbes = [(_souple(n), angles, CdA(v), CLAIR, "-", 1.6) for n, v in f.elements.items() if f.choix[n]] + [("total", angles, total, BRUN, "-", 2.6)]
    if table:
        courbes += [(n, table["AWA_deg"], table[c], NUIT, trait, 1.6) for n, c, trait in (("table", "CdA_m2", ":"), ("portance, table", "ClA_m2", "--")) if c in table]
    droite.titres("C<sub>D</sub> × surface (m²), selon l'AWA", "AWA (degrés)")
    droite.courbes(courbes)
    return fig


def _appendice(a, bateau, resultat, table):
    r, e = resultat.efforts[a.nom][1], resultat.etat
    r = r if r["S"] else dict(r, S=a.geometrie["S"], AR=a.geometrie.get("AR_eff"))              # hors de l'eau : ses courbes s'il y était
    fig = Figure(2 if a.porte else 1, ecart=0.1)
    gauche, droite = fig.vues[0], fig.vues[-1]
    if not a.porte:
        gauche.titres(f"{'Un bulbe' if a.role == 'bulbe' else 'Une embase'} ne porte pas : traînée selon la vitesse (N)", "vitesse (nds)")
        vitesses = np.linspace(0.3, 1.6, 30) * e.vitesse
        parts = [a.trainees(dict(V=v, S=a.geometrie["S"], CL=0.0, incidence=0.0)) for v in vitesses]
        gauche.courbes([("total", vitesses / NOEUD, [sum(p.values()) for p in parts], ACIER, "-", 2.6)] + [(k, vitesses / NOEUD, [p[k] for p in parts], CLAIR, "-", 1.8) for k in parts[0] if len(parts[0]) > 1])
        gauche.point(e.vitesse / NOEUD, r["trainee"])
        return fig
    q = 0.5 * RHO_EAU * r["V"] ** 2 * r["S"]
    m, inc = a.choix["portance"], np.linspace(-4, 12, 33)
    portance = lambda AR: np.array([m._calcul(**{n: dict(incidence=i, AR_eff=AR, fleche=a.d["fleche"], CL0=a.d["CL0"])[n] for n in m.entrees})["CL"] for i in inc])
    courbes = [(_souple(m.nom), inc, portance(r["AR"]) * r["facteur"], ACIER, "-", 2.6)] if not a.table else []
    if r["facteur"] != 1:
        courbes.append(("loin de la surface" if a.role == "foil" else "sans la coque", inc, portance(a.geometrie["AR_eff"]), GRIS, "--", 1.8))
    if table:
        courbes.append(("table", table["incidence_deg"], table["CL"], NUIT, ":", 1.6))
    gauche.titres(f"Portance, allongement effectif {_fr(r['AR'], 1)}", "incidence (degrés)", "C<sub>L</sub>")
    gauche.courbes(courbes)
    gauche.point(r["incidence"], r["CL"])
    cl = np.linspace(-0.2, max(0.9, 1.2 * r["CL"]), 40)
    traits = []
    if not a.table:
        CD = np.array([sum(a.trainees(dict(r, CL=c, incidence=0.0)).values()) for c in cl]) / q
        induite = np.array([a.induite(dict(r, CL=c)) for c in cl]) / q
        comprise = "traînée induite" in r["parts"]
        traits.append(("traînée comptée ici", cl, CD, ACIER, "-", 2.6))
        traits.append(("profil seul", cl, CD - induite, CLAIR, "-", 1.8) if comprise else ("plus l'induite de<br>la ligne portante", cl, CD + induite, GRIS, "--", 1.8))
    if table:
        traits.append(("table", table["CL"], table["CD"], NUIT, ":", 1.6))
    droite.titres("Traînée selon la portance", "C<sub>L</sub>", "C<sub>D</sub>")
    droite.courbes(traits)
    droite.point(r["CL"], r["CD"])
    return fig


def _coque(coque, bateau, resultat, table):
    e, mono, details = resultat.etat, bateau.multicoque is None, resultat.efforts[coque.nom][1]
    fig = Figure(2, ecart=0.1)
    gauche, droite = fig.vues
    vmax = max(1.35 * e.vitesse, 4.0)
    vitesses = np.linspace(0.2 * vmax, vmax, 26)
    repere, charge = repere_bateau(e.derive, e.gite, e.assiette, 0.0, bateau.pivot), bateau.masse / len(bateau.coques) if e.vol else details["charge"]
    parts = [next(coque.efforts(e._replace(vitesse=v, vol=False), repere, charge, charge))[2]["resistances"] for v in vitesses]
    teintes = cycle((CLAIR, GRIS))                                                          # le nom est écrit au bout de chaque courbe : la couleur ne sert qu'à séparer les voisines
    gauche.titres(f"Résistance de la {coque.nom} (N)" + (", si elle touchait l'eau" if e.vol else ", selon la vitesse"), "vitesse (nds)")
    gauche.courbes([("total", vitesses / NOEUD, [sum(p.values()) for p in parts], ACIER, "-", 2.6)] + [(_souple(k), vitesses / NOEUD, [p[k] for p in parts], next(teintes), "-", 1.8) for k in parts[0]])
    gauche.point(e.vitesse / NOEUD, sum(details["resistances"].values()), "en vol", ecrit=e.vol)
    if mono:
        stabilite, gites = bateau.element("stabilité"), np.linspace(0, 40, 21)
        droite.titres("Bras de redressement (m)", "gîte (degrés)")
        droite.courbes([("bateau", gites, [stabilite.bras(g) for g in gites], ACIER, "-", 2.6)])
        if not e.vol:
            droite.point(abs(e.gite) / DEG, stabilite.bras(abs(e.gite) / DEG), ecrit=False)
    else:
        part, plein = np.linspace(0, 1, 21), bateau.masse * G * bateau.multicoque["bras"] / 1e3
        droite.titres("Moment de redressement (kN·m)", "part du redressement utilisée")
        droite.courbes([("poids × bras", part, part * plein, ACIER, "-", 2.6)])
        if not e.vol:
            droite.point(e.redressement, e.redressement * plein, ecrit=False)
    return fig


# ------------------------------------------------------------------------------------------------ le bateau
_TRAITS = dict(coque=(ACIER, 0.13, "-", 1.4), carène=(ACIER, 0.25, "-", 1.4), cockpit=(GRIS, 0.0, "-", 1.0), trampoline=(GRIS, 0.0, ":", 1.2))            # les autres parties : gris, remplies
_FAMILLES = dict(voile=(ORANGE, 0.13, "-", 1.4), appendice=(ACIER, 0.13, "-", 1.4))
_AXES = {(0, 2): "côté", (1, 2): "face", (0, 1): "dessus"}
_T = np.linspace(0, 1, 81)


def _coques(d):
    """[(nom, y)] et (x arrière, x avant, tirant d'eau, largeur) de la partie sous l'eau, tirés de la fiche ; None s'il manque une dimension."""
    c, m, b = d["coque"], d["coques"], d["bateau"]
    if b["type"] == "multicoque":
        charges = sorted((l for l in d["charges"] if None not in (l["charge"], l["T"], l["A_maitre"])), key=lambda l: l["charge"])
        noms = [("coque sous le vent", b["entraxe"] / 2), ("coque au vent", -b["entraxe"] / 2)] if b["entraxe"] else []
        if not charges or not m["L"] or not b["masse"]:
            return noms, None
        T, A = (float(np.interp(b["masse"] / 2, [l["charge"] for l in charges], [l[k] for l in charges])) for k in ("T", "A_maitre"))
        return noms, (0.0, m["L"], T, A / (0.7 * T))
    if None in (c["Lwl"], c["Bwl"], c["Tc"]):
        return [("coque", 0.0)], None
    avant = c["Lwl"] if c["x_avant"] is None else c["x_avant"]
    return [("coque", 0.0)], (avant - c["Lwl"], avant, c["Tc"], c["Bwl"])


def _contours(dessin, vue, ys):
    """[(partie, points)] de la feuille « dessin », dans le repère du bateau. ys : y de chaque coque. De face et de dessus, la moitié donnée (y ≥ 0) est complétée."""
    for (v, partie), points in dessin.items():
        coque = partie in ("coque", "carène")
        if v == vue == "côté":
            for y in ys if coque else [0.0]:                                                                              # une silhouette par coque
                yield partie, [(x, y, z) for x, _, z in points]
        elif v == vue:
            if coque and len(ys) > 1:                                                                                     # à l'entraxe d'aujourd'hui, même s'il a changé depuis le dessin
                ecart = max(ys) - (min(p[1] for p in points) + max(p[1] for p in points)) / 2
                points = [(x, y + ecart, z) for x, y, z in points]
            miroir = [(x, -y, z) for x, y, z in points]
            if min(abs(y) for _, y, _ in points) < 0.01:
                yield partie, points + miroir[::-1]
            else:
                yield partie, points
                yield partie, miroir


def pose(d, bateau=None, resultat=None):
    """Le bateau de la fiche, posé comme à l'équilibre trouvé ; à plat s'il n'y en a pas."""
    b, c, (coques, dim) = d["bateau"], d["coque"], _coques(d)
    if b["type"] == "multicoque" or not dim:
        formes = lambda t: np.minimum(1.0, 2.2 * (1 - t)) ** 0.7, lambda t: (1 - (2 * t - 1) ** 4) ** 0.5, lambda p: np.sqrt(1 - p**2)
    else:                                                                                  # sans 3D : flottaison d'aire et de centre donnés, comme dans « dessin_coque »
        L, B, Cm = c["Lwl"], c["Bwl"], min(max(c["Cm"] or 0.70, 0.35), 0.97)
        flottaison = courbe_type(c["Aw"] / (L * B) if c["Aw"] else 0.70, c["LCF"] / L if c["LCF"] else 0.56)
        formes = lambda t: np.interp(t, _T, flottaison), lambda t: (1 - np.abs(2 * t - 1) ** 4) ** 0.5, lambda p: 1 - p ** (Cm / (1 - Cm))
    dessinees = [coque_approchee(nom, y, d["dessin"], dim, formes) for nom, y in coques] if dim else []
    if resultat is None:
        return poser(dessinees, (0.0, 0.0, 0.0))
    portee = 0.0 if resultat.etat.vol else sum(resultat.efforts[coque.nom][1]["charge"] for coque, _ in bateau.coques) / bateau.masse
    return poser(dessinees, bateau.pivot, resultat.etat, portee)


def _recul(a):
    """Recul du bord d'attaque en bas de l'appendice (m), d'après la flèche au quart de corde. a : ses dimensions."""
    return a["b"] * np.tan((a["fleche"] or 0) * DEG) + 0.25 * (a["c_haut"] - a["c_bas"])


def _aileron(l):
    """(repère dans le bateau, contour dans ce repère) d'un appendice de la fiche ; None s'il manque une dimension ou sa place."""
    bulbe = l["role"] == "bulbe"
    if l["role"] == "embase":
        l = {**l, "c_bas": l["c_haut"]}
    if None in (l["x"], l["z"], l["c_haut"], l["b"]) or not bulbe and l["c_bas"] is None:
        return None
    sens = -1 if l["role"] == "foil" and (l["cant"] or 0.0) < 0 else 1                       # calage d'un foil : positif, il porte vers le haut
    r = repere_bateau().placer((l["x"], l["y"] or 0.0, l["z"]), *(s * (l[k] or 0.0) * DEG for k, s in (("cant", 1), ("rake", 1), ("calage", sens))))
    if bulbe:
        return r, [(-l["c_haut"] * t, 0, l["b"] / 2 * s * sqrt(max(0, 1 - (2 * t - 1) ** 2))) for s, ts in ((1, np.linspace(0, 1, 15)), (-1, np.linspace(1, 0, 15))) for t in ts]
    recul = _recul(l)
    return r, [(0, 0, 0), (-l["c_haut"], 0, 0), (-l["c_bas"] - recul, 0, -l["b"]), (-recul, 0, -l["b"])]


def _hauteur(d, partie):
    """x -> hauteur du dessus de cette partie, d'après la vue de côté ; à défaut, celle du pont. Une vue de dessus ne la donne pas, et elle compte dès que le bateau gîte."""
    profil = d["dessin"].get(("côté", partie)) or d["dessin"].get(("côté", "coque"))
    if not profil:
        return lambda x: 0.0
    haut = [(a[0] + t * (b[0] - a[0]), a[2] + t * (b[2] - a[2])) for a, b in zip(profil, profil[1:] + profil[:1]) for t in (0, 0.5, 1)]
    xs = sorted({round(x, 3) for x, _ in haut})
    zs = [max(z for x, z in haut if abs(x - u) < 0.002) for u in xs]
    return lambda x: float(np.interp(x, xs, zs))


def _formes(d, voilure, vue, avec_coques=True):
    """[(nom, couleur, fond, trait, épaisseur, points)] : tout ce que la fiche permet déjà de dessiner sur cette vue, dans le repère du bateau. avec_coques : False si elles sont dessinées à part, à leur attitude."""
    voiles, (coques, _) = contours(d["voiles"], voilure), _coques(d)
    if vue != "face":
        for k, p in voiles.items():
            yield dict(S_gv="grand-voile", S_foc="foc", S_spi="spi")[k], *_FAMILLES["voile"], [(x, 0, z) for x, z in p]
    for l in d["appendices"]:
        if a := _aileron(l):
            yield l["nom"] or "appendice", *_FAMILLES["appendice"], [a[0].point(p) for p in a[1]]
            if vue == "dessus":                                                            # sa coupe en haut, à l'épaisseur donnée
                yield l["nom"] or "appendice", NUIT, 0.45, "-", 1.4, [a[0].point((-l["c_haut"] * (1 - cos(2 * pi * k)) / 2, (l["epaisseur"] or 0.1) / 2 * l["c_haut"] * sin(2 * pi * k), 0)) for k in np.linspace(0, 1, 33)]
    for partie, pts in _contours(d["dessin"], vue, [y for _, y in coques]):
        if avec_coques or partie not in ("coque", "carène"):
            h = _hauteur(d, partie) if vue == "dessus" and partie != "carène" else None
            yield partie, *_TRAITS.get(partie, (GRIS, 0.22, "-", 1.4)), [(x, y, h(x)) for x, y, _ in pts] if h else pts
    if gv := voiles.get("S_gv"):                                                           # mât : du pont à la tête de la grand-voile, le long de son guindant ; bôme : de l'amure à l'écoute
        (xa, za), (xe, ze), (xt, zt) = gv[0], gv[1], gv[-1]
        traversees = [z0 + (z1 - z0) * (xa - x0) / (x1 - x0) for _, p in _contours(d["dessin"], "côté", [0.0]) for (x0, _, z0), (x1, _, z1) in zip(p, p[1:]) if min(x0, x1) <= xa <= max(x0, x1) and x0 != x1]
        pied, pente = max(traversees, default=0.0), (xt - xa) / (zt - za)
        yield "mât", BRUN, 0.0, "-", 4.0, [(xa + (pied - za) * pente, 0, pied), (xt + 0.03 * (xt - xa), 0, zt + 0.03 * (zt - za))]
        if vue != "face":
            yield "bôme", BRUN, 0.0, "-", 3.2, [(xa, 0, za), (xe, 0, ze)]


def _reperes(d):
    """[(nom, repère)] des coques et des appendices déjà placés."""
    return [(nom, repere_bateau().placer((0.0, y, 0.0))) for nom, y in _coques(d)[0]] + [(l["nom"] or "appendice", a[0]) for l in d["appendices"] if (a := _aileron(l))]


def _fleches(vue, axes, forces, taille):
    """Les forces sur une vue : la plus grande a pour longueur « taille » (m) ; une force presque perpendiculaire à la vue n'y est pas dessinée."""
    i, j = axes
    vus, plus_grande = [], max(hypot(*f) for _, _, f, _ in forces)
    for nom, p, f, couleur in forces:
        if (norme := hypot(f[i], f[j])) > 0.04 * plus_grande:
            bout = p[i] + f[i] / plus_grande * taille, p[j] + f[j] / plus_grande * taille
            vue.fleche((p[i], p[j]), bout, couleur, 2.6)
            vue.marque(p[i], p[j], f"{nom} : point d'application", couleur)
            vue.texte(*bout, f"{nom} {f'{norme:.0f} N' if plus_grande < 2e4 else f'{_fr(norme / 1e3, 1)} kN'}", couleur, dx=8 if f[i] >= 0 else -8, dy=6 if f[j] >= 0 else -6, ancre="left" if f[i] >= 0 else "right", taille=12, fond="rgba(255,255,255,0.8)")
            vus.append(bout)
    return vus


def _bateau(vue, axes, d, voilure, p):
    """Le bateau sur une vue, à sa pose p : coques, partie sous l'eau, flottaison du bateau à plat en pointillé, puis le reste. axes : les deux coordonnées montrées. Renvoie les points dessinés."""
    (i, j), sorte, vus = axes, _AXES[axes], []
    repere = p.route if sorte == "dessus" else p.repere
    for coque in p.coques:
        dehors, dessous = silhouettes(placer(p.repere, coque.sections), sorte)
        if sorte == "dessus":                                                              # le contour se cherche dans l'axe du bateau ; la dérive le tourne ensuite
            lacet = repere_bateau(p.derive)
            dehors, dessous = ([lacet.vecteur(q) for q in pts] for pts in (dehors, dessous))
            ligne = placer(repere, coque.flottaison)
        else:                                                                              # de côté et de l'avant : une droite peinte sur la coque
            u, m = coque.flottaison, len(coque.flottaison) // 2
            k = int(np.abs(u[:m, 1] - u[::-1][:m, 1]).argmax())
            ligne = placer(repere, [(u[:, 0].min(), u[:, 1].mean(), 0), (u[:, 0].max(), u[:, 1].mean(), 0)] if sorte == "côté" else [u[k], u[-1 - k]])
        for nom, (couleur, fond, trait, epaisseur), pts in ((coque.nom, _TRAITS["coque"], dehors if coque.dessinee else []), ("partie sous l'eau", _TRAITS["carène"], dessous), ("flottaison, bateau à plat", (NUIT, 0.0, "--", 1.3), ligne)):
            pts = [tuple(q) for q in pts]
            if pts:
                ferme = pts + pts[:1]
                vue.trace([q[i] for q in ferme], [q[j] for q in ferme], couleur, epaisseur, trait, nom, fond)
                vus += [(q[i], q[j]) for q in pts]
    for nom, couleur, fond, trait, epaisseur, pts in _formes(d, voilure, sorte, not p.coques):
        pts = [repere.point(q) for q in pts]
        ferme = pts if nom in ("mât", "bôme") else pts + pts[:1]
        vue.trace([q[i] for q in ferme], [q[j] for q in ferme], couleur, epaisseur, trait, nom, fond)
        vus += [(q[i], q[j]) for q in pts] if (nom, axes) != ("mât", (1, 2)) else []        # de face, le mât sort du cadre : la coque reste lisible
    return vus


def _vue(vue, titre, axes, d, voilure, posee, forces=()):
    """Une vue du bateau posé : voir « pose ». axes : les deux coordonnées montrées ; de dessus, x suit la route : la dérive se voit."""
    i, j = axes
    noms = "x, vers l'avant (m)" if j == 2 else "x, le long de la route (m)", "y, vers sous le vent (m)", "z, vers le haut (m)"
    vue.titres(titre, noms[i], noms[j], True)
    repere, rappel, vus = posee.route if _AXES[axes] == "dessus" else posee.repere, posee.rappel, _bateau(vue, axes, d, voilure, posee)
    longueur = max((p[0] for p in vus), default=1.0) if i == 0 else 0.55 * (longueur_de(d) or 1.0)
    for l in d["fardage"]:
        if i == 0 and None not in (l["x"], l["z"]):
            p = repere.point((l["x"], 0.0, l["z"]))
            vue.marque(p[i], p[j], f"fardage : {l['nom'] or 'sans nom'}", GRIS, 7, "square-open")
    for l in d["equipage"]:
        if None not in (l["x"], l["y"], l["z"]):
            p = repere.point((l["x"], rappel * l["y"], l["z"]))
            vue.marque(p[i], p[j], l["nom"] or "équipage", ORANGE, 12, bord=dict(color="white", width=1))
            vue.texte(p[i], p[j], l["nom"] or "équipage", BRUN, dy=14, ancre="center")
            vus.append((p[i], p[j]))
    if forces:
        return vus + _fleches(vue, axes, [(nom, (x, y, z - posee.enfoncement), f, couleur) for nom, (x, y, z), f, couleur in forces], 0.4 * (longueur_de(d) or 1.0))
    for nom, r in _reperes(d):
        r = repere.placer(r.origine)._replace(R=produit(repere.R, r.R))
        for vecteur in ((1, 0, 0) if i == 0 else (0, 1, 0), (0, 0, 1) if j == 2 else (0, 1, 0)):
            v = r.vecteur(vecteur)
            vue.fleche((r.origine[i], r.origine[j]), (r.origine[i] + 0.075 * longueur * v[i], r.origine[j] + 0.075 * longueur * v[j]), NUIT, 1.2)
        vue.marque(r.origine[i], r.origine[j], f"origine : {nom}", NUIT)
    return vus


def _cadrer(vue, vus, marge=(0.06, 0.06)):
    if vus:
        (g, dr), (b, h) = ((min(p[k] for p in vus), max(p[k] for p in vus)) for k in (0, 1))
        largeur, hauteur = max(dr - g, 0.5), max(h - b, 0.5)
        vue.cadre((g - 0.06 * largeur, dr + 0.06 * largeur), (b - marge[0] * hauteur, h + marge[1] * hauteur))
    else:
        vue.cadre((-1, 12), (-2, 5))


def forces_du_bateau(bateau, resultat):
    """[(nom, point, force, couleur)] : une force par élément, à son point moyen, dans des axes horizontaux qui suivent le cap du bateau. Le poids est au vrai centre de gravité, équipage à sa place ; la poussée de chaque coque, à son centre de carène."""
    e, efforts, W = resultat.etat, resultat.efforts, bateau.masse * G
    c, s = cos(e.derive), sin(e.derive)
    cap = lambda v: (v[0] * c - v[1] * s, v[0] * s + v[1] * c, v[2])
    repere, forces = repere_bateau(e.derive, e.gite, e.assiette, -e.altitude, bateau.pivot), []
    for x in bateau.tous:
        ts = efforts.get(x.nom, ((),))[0] if x.famille in ("vent", "eau") else ()
        F = [sum(getattr(t, q) for t in ts) for q in ("Fx", "Fy", "Fz")]
        normes = [hypot(t.Fx, t.Fy, t.Fz) for t in ts]
        if sum(normes) > 1e-6:
            forces.append((x.nom, cap([sum(n * getattr(t, q) for n, t in zip(normes, ts)) / sum(normes) for q in "xyz"]), cap(F), {"voiles": ORANGE, "fardage": BRUN}.get(x.nom, ACIER)))
    masses = [t for x in bateau.elements if hasattr(x, "place") for t in efforts[x.nom][0]]                 # l'équipage, déplacé de l'axe à sa place
    centre = [g - sum(t.Fz * getattr(t, q) for t in masses) / W for g, q in zip(repere.point(bateau.gravite), "xyz")]
    forces.append(("poids", cap(centre), (0.0, 0.0, -W), NUIT))
    for coque, _ in bateau.coques if not e.vol else ():
        charge = efforts[coque.nom][1]["charge"]
        x, y, z = coque.centre_de_carene(repere, charge, e.assiette)
        if not bateau.multicoque:                                                                             # bras de redressement, compté depuis le poids
            y = repere.point(bateau.gravite)[1] + efforts["stabilité"][1]["GZ"]
        forces.append((f"poussée de la {coque.nom}", cap((x, y, z)), (0.0, 0.0, charge * G), ACIER))
    return forces


def plan_du_bateau(d, voilure="foc", posee=None, forces=()):
    """Vue de côté et vue de l'avant, à l'échelle, le bateau à sa pose, ou à plat. Points bleu nuit : origines des repères ; flèches : leurs axes. La fiche d peut être incomplète.

    forces : voir « forces_du_bateau » ; leurs flèches remplacent alors les axes et les noms des appendices."""
    posee = posee or pose(d)
    repere = posee.repere
    fig = Figure(2, hauteur=540, largeurs=(1.1, 1))
    cote, face = fig.vues
    vus = _vue(cote, "Forces vues de côté" if forces else "Vue de côté", (0, 2), d, voilure, posee, forces)
    cote.ligne(0, ACIER)
    voiles = contours(d["voiles"], voilure)
    if "S_gv" in voiles and not forces:
        aires = [(d["voiles"][n] or aire_et_centre(p)[0], *aire_et_centre(p)[1:]) for n, p in voiles.items()]
        S = sum(a for a, *_ in aires)
        centre = repere.point((sum(a * x for a, x, _ in aires) / S, 0.0, sum(a * z for a, _, z in aires) / S))
        cote.marque(centre[0], centre[2], "centre de voilure", BRUN, 13, "cross-thin", dict(color=BRUN, width=2.5))
        cote.texte(centre[0], centre[2], "centre de voilure", BRUN, dx=10, dy=10)
    if (G := _centre_de_gravite(d)) is not None and not forces:
        p = repere.point(G)
        cote.marque(p[0], p[2], "centre de gravité", NUIT, 13, "cross-thin", dict(color=NUIT, width=2.5))
        cote.texte(p[0], p[2], "G", NUIT, dx=9, dy=8)
    for l in d["appendices"] if not forces else ():
        if l["role"] not in SANS_PORTANCE and "au vent" not in (l["nom"] or "") and (a := _aileron(l)):
            x, _, z = repere.point(a[0].point((-_recul(l) - l["c_bas"], 0, -l["b"])))
            cote.texte(x, z, (l["nom"] or "appendice").replace(" sous le vent", ""), ACIER, dx=-6, dy=-6, ancre="right")
    _cadrer(cote, vus, (0.06, 0.04))
    vus = _vue(face, "Forces vues de l'avant" if forces else "Vue de l'avant", (1, 2), d, voilure, posee, forces)
    face.ligne(0, ACIER)
    if (G := _centre_de_gravite(d)) is not None and not forces:
        p = repere.point(G)
        face.marque(p[1], p[2], "centre de gravité", NUIT, 13, "cross-thin", dict(color=NUIT, width=2.5))
    _cadrer(face, vus, (0.06, 0.25))
    return fig


def vue_de_dessus(d, voilure="foc", posee=None):
    """Le bateau à sa pose, ou à plat, vu de dessus ; x suit sa route ; le vent vient du haut de la figure."""
    fig, posee = Figure(1, hauteur=330 if posee is None else 420), posee or pose(d)
    vue, repere = fig.vues[0], posee.route
    vus = _vue(vue, "Vue de dessus ; x suit la route, le vent vient du haut", (0, 1), d, voilure, posee)
    if (gv := contours(d["voiles"], voilure).get("S_gv")):
        x, y, _ = repere.point((gv[0][0], 0.0, gv[0][1]))
        vue.marque(x, y, "mât", BRUN, 9)
        vue.texte(x, y, "mât", BRUN, dx=8, dy=11)
    for l in d["appendices"]:
        if a := _aileron(l):
            x, y, _ = repere.point(a[0].point((-l["c_haut"] / 2, 0, 0)))
            vue.texte(x, y, l["nom"] or "appendice", NUIT, dy=-12, ancre="center")
    if (G := _centre_de_gravite(d)) is not None:
        x, y, _ = repere.point(G)
        vue.marque(x, y, "centre de gravité", NUIT, 13, "cross-thin", dict(color=NUIT, width=2.5))
        vue.texte(x, y, "G", NUIT, dx=9, dy=8)
    _cadrer(vue, vus, (0.12, 0.12))
    vue.axe_y["range"] = vue.axe_y["range"][::-1]                                          # au vent (y négatif) en haut
    return fig


def _centre_de_gravite(d):
    """Place du centre de gravité dans le bateau ; au-dessus du centre de carène si son x n'est pas donné. None sans sa hauteur."""
    c, charges = d["coque"], [l for l in d["charges"] if l["x_carene"] is not None]
    if d["bateau"]["z_G"] is None:
        return None
    if d["bateau"]["x_G"] is not None:
        return d["bateau"]["x_G"], 0.0, d["bateau"]["z_G"]
    if d["bateau"]["type"] == "multicoque":
        return (charges[len(charges) // 2]["x_carene"], 0.0, d["bateau"]["z_G"]) if charges else None
    avant = c["x_avant"] if c["x_avant"] is not None else c["Lwl"]
    return (avant - c["LCB"], 0.0, d["bateau"]["z_G"]) if None not in (avant, c["LCB"]) else None


# ------------------------------------------------------------------------------------------------ dessins à côté des cases : ils montrent ce qui est déjà donné
def _cote(vue, a, b, texte, dx=0, dy=0, couleur=GRIS):
    """Une dimension : son trait et sa valeur au milieu."""
    vue.trace([a[0], b[0]], [a[1], b[1]], couleur, 1.2, "--")
    vue.texte((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, texte, couleur, dx=dx, dy=dy, ancre="center" if not dx else "left" if dx > 0 else "right", fond="rgba(255,255,255,0.8)")


def dessin_voiles(d, voilure="foc"):
    """Le plan de voilure se construit case après case : le mât, la bordure, la chute et ses largeurs, puis le foc ou le spi."""
    v, fig = d["voiles"], Figure(1, hauteur=560)
    vue, m, vus = fig.vues[0], lambda k: _fr(v[k], 2).rstrip("0").rstrip(","), []
    place = v["x"] is not None and v["z"] is not None
    vue.titres("Plan de voilure" + ("" if place else " (mât dessiné à l'origine : sa place reste à donner)"), "x, vers l'avant (m)", "hauteur au-dessus de l'eau (m)", True)
    w = {**v, "x": v["x"] or 0.0, "z": v["z"] or 0.0}
    x, z, pente = w["x"], w["z"], np.tan((v["quete"] or 0.0) * DEG)
    for partie, pts in _contours(d["dessin"], "côté", [0.0]):
        vue.trace([p[0] for p in pts + pts[:1]], [p[2] for p in pts + pts[:1]], CLAIR, 1.0, "-", partie, 0.12)
    vue.ligne(0, ACIER)
    if place or v["P"] or v["E"]:
        vue.marque(x, z, "amure de la grand-voile", BRUN, 8)
        vus.append((x, z))
    if v["P"]:
        haut = (x - v["P"] * pente, z + v["P"])
        vue.trace([x, haut[0]], [z, haut[1]], BRUN, 4.0, nom="mât")
        _cote(vue, (x, z), haut, f"P {m('P')}", dx=8)
        vus.append(haut)
    if v["E"]:
        vue.trace([x, x - v["E"]], [z, z], BRUN, 3.2, nom="bôme")
        vue.texte(x - v["E"] / 2, z, f"E {m('E')}", GRIS, dy=-12, ancre="center")
        vus.append((x - v["E"], z))
    voiles = contours(w, voilure)
    for k, p in voiles.items():
        nom = dict(S_gv="grand-voile", S_foc="foc", S_spi="spi")[k]
        vue.trace([a for a, _ in p + p[:1]], [b for _, b in p + p[:1]], ORANGE, 1.8, nom=nom, fond=0.16)
        S, xc, zc = aire_et_centre(p)
        vue.texte(xc, zc, f"{nom}<br><b>{_fr(v[k] or S, 1)} m²</b>", BRUN, ancre="center", taille=12)
        vus += p
    if v["P"]:
        for h, k in ((0.25, "MQW"), (0.5, "MHW"), (0.75, "MTW"), (0.875, "MUW"), (1, "MHB")):                      # largeurs déjà données
            if v[k]:
                a = (x - h * v["P"] * pente, z + h * v["P"])
                _cote(vue, a, (a[0] - v[k], a[1]), m(k), dy=9)
                vus.append((a[0] - v[k], a[1]))
    if voilure == "foc" and v["J"]:
        pied = (x + v["J"], v["z_foc"] or 0.0)
        _cote(vue, (x, pied[1]), pied, f"J {m('J')}", dy=-11)
        vus.append(pied)
        if v["I"]:                                                                          # étai, puis droite sur laquelle se trouve l'écoute
            tete = (x - (pied[1] + v["I"] - z) * pente + (v["avance"] or 0.0), pied[1] + v["I"])
            vue.trace([pied[0], tete[0]], [pied[1], tete[1]], BRUN, 1.6, nom="étai")
            vue.texte((pied[0] + tete[0]) / 2, (pied[1] + tete[1]) / 2, f"I {m('I')} en hauteur", GRIS, dx=8, fond="rgba(255,255,255,0.8)")
            vus.append(tete)
            if v["LP"]:
                L = hypot(v["I"], pied[0] - tete[0])
                n, t = (-v["I"] / L, -(pied[0] - tete[0]) / L), (-(pied[0] - tete[0]) / L, v["I"] / L)
                q = (pied[0] + v["LP"] * n[0], pied[1] + v["LP"] * n[1])
                if "S_foc" in voiles:
                    e = voiles["S_foc"][1]
                    _cote(vue, e, (e[0] - v["LP"] * n[0], e[1] - v["LP"] * n[1]), f"LP {m('LP')}", dy=10)
                else:
                    vue.trace([q[0], q[0] + 0.35 * L * t[0]], [q[1], q[1] + 0.35 * L * t[1]], ORANGE, 1.4, ":", nom="l'écoute est sur cette droite")
                    vue.texte(*q, "l'écoute est sur<br>cette droite", BRUN, dx=-6, ancre="right")
                    vus.append(q)
    if voilure == "spi" and v["x_spi"] is not None:
        a = (v["x_spi"], v["z_spi"] or 0.0)
        vue.marque(*a, "amure du spi", BRUN, 8)
        vus.append(a)
        if v["z_tete_spi"]:
            vue.trace([a[0], x], [a[1], v["z_tete_spi"]], CLAIR, 1.2, "--")
            vus.append((x, v["z_tete_spi"]))
        if v["SFL"]:
            _cote(vue, a, (a[0] - v["SFL"], a[1]), f"bordure {m('SFL')}", dy=-11)
            vus.append((a[0] - v["SFL"], a[1]))
    if len(voiles) > 1:
        aires = [(v[k] or aire_et_centre(p)[0], *aire_et_centre(p)[1:]) for k, p in voiles.items()]
        S = sum(a for a, *_ in aires)
        vue.marque(sum(a * c for a, c, _ in aires) / S, sum(a * c for a, _, c in aires) / S, "centre de voilure", BRUN, 14, "cross-thin", dict(color=BRUN, width=2.5))
    _cadrer(vue, vus + ([(0.0, 0.0)] if vus else []), (0.07, 0.05))
    return fig


def _profil(epaisseur, CL0=0.0, n=41):
    """Contour d'un profil NACA à 4 chiffres, corde 1, de x = 0 (bord d'attaque) à −1. Cambrure : 2 % pour CL0 = 0,24, comme le NACA 2412."""
    x, c = (1 - np.cos(np.linspace(0, pi, n))) / 2, 0.02 * CL0 / 0.24
    y = 5 * epaisseur * (0.2969 * np.sqrt(x) - 0.1260 * x - 0.3516 * x**2 + 0.2843 * x**3 - 0.1036 * x**4)
    ligne = np.where(x < 0.4, c / 0.16 * (0.8 * x - x**2), c / 0.36 * (0.2 + 0.8 * x - x**2))
    return [*zip(-x, ligne + y), *zip(-x[::-1], (ligne - y)[::-1])]


def dessin_appendice(l):
    """L'appendice vu de côté, sorti du bateau, et sa coupe en haut. Il se construit case après case."""
    bulbe, fig, m = l["role"] == "bulbe", Figure(1, [360, 210]), lambda k: _fr(l[k], 2).rstrip("0").rstrip(",")
    haut, coupe = fig.vues
    c0, c1, b, ep = l["c_haut"], l["c_bas"], l["b"], l["epaisseur"]
    haut.titres(f"{l['nom'] or 'appendice'}, {'à plat' if l['role'] == 'foil' else 'vu de côté'}", "le long de la corde, vers l'avant (m)", "le long de l'envergure (m)" if l["role"] == "foil" else "sous la coque (m)", True)
    coupe.titres("Vu de dessus" if bulbe else "Coupe en haut", "le long de la corde, vers l'avant (m)", "épaisseur (m)", True)
    vus, vus2 = [], []
    if l["role"] == "embase":
        if c0 and b:
            moyeu, helice = l["moyeu"] or 0.12, l["helice"] or 0.0
            haut.trace([0, -c0, -c0, 0, 0], [0, 0, -b, -b, 0], ACIER, 1.8, nom="embase", fond=0.2)
            haut.trace([c0 / 4, -1.25 * c0, -1.25 * c0, c0 / 4, c0 / 4], [-b - moyeu / 2, -b - moyeu / 2, -b + moyeu / 2, -b + moyeu / 2, -b - moyeu / 2], ACIER, 1.8, nom="moyeu", fond=0.3)
            if helice:
                haut.trace([-1.3 * c0] * 2, [-b - helice / 2, -b + helice / 2], BRUN, 3.0, nom="hélice fixe")
            _cote(haut, (c0 / 2, 0), (c0 / 2, -b), f"hauteur {m('b')}", dx=6)
            vus = [(-1.4 * c0, -b - max(helice, moyeu) / 2), (1.6 * c0, 0)]
            if ep:
                p = [(x * c0, y * c0) for x, y in _profil(ep)]
                coupe.trace([x for x, _ in p + p[:1]], [y for _, y in p + p[:1]], ACIER, 1.8, nom="coupe", fond=0.2)
                coupe.texte(-0.5 * c0, max(y for _, y in p), f"épaisseur {_fr(1000 * ep * c0)} mm", GRIS, dy=12, ancre="center")
                vus2 = p
    elif bulbe:
        if c0 and b:
            t = np.linspace(0, 2 * pi, 61)
            haut.trace(-c0 / 2 + c0 / 2 * np.cos(t), b / 2 * np.sin(t), ACIER, 1.8, nom="bulbe", fond=0.2)
            _cote(haut, (0, 0), (-c0, 0), f"longueur {m('c_haut')}", dy=10)
            _cote(haut, (-c0 / 2, -b / 2), (-c0 / 2, b / 2), f"hauteur {m('b')}", dx=8)
            vus = [(-c0, -b / 2), (0, b / 2)]
            if ep:
                coupe.trace(-c0 / 2 + c0 / 2 * np.cos(t), ep * c0 / 2 * np.sin(t), ACIER, 1.8, nom="bulbe", fond=0.2)
                _cote(coupe, (-c0 / 2, -ep * c0 / 2), (-c0 / 2, ep * c0 / 2), f"largeur {_fr(ep * c0, 2)}", dx=8)
                vus2 = [(-c0, -ep * c0 / 2), (0, ep * c0 / 2)]
    else:
        if c0:
            haut.trace([0, -c0], [0, 0], NUIT, 2.4, nom="corde en haut")
            haut.texte(-c0 / 2, 0, f"corde {m('c_haut')}", GRIS, dy=10, ancre="center")
            vus += [(0, 0), (-c0, 0)]
        if b:
            _cote(haut, (0.12 * b, 0), (0.12 * b, -b), f"envergure {m('b')}", dx=6)
            vus += [(0.12 * b, 0), (0.4 * b, -b)]
        if c0 and b and c1:
            a = dict(l, fleche=l["fleche"] or 0.0)
            recul = _recul(a)
            pts = [(0, 0), (-c0, 0), (-c1 - recul, -b), (-recul, -b)]
            haut.trace([p[0] for p in pts + pts[:1]], [p[1] for p in pts + pts[:1]], ACIER, 1.8, nom=l["nom"] or "appendice", fond=0.2)
            haut.texte(-recul - c1 / 2, -b, f"corde {m('c_bas')}", GRIS, dy=-10, ancre="center")
            haut.trace([-c0 / 4, -recul - c1 / 4], [0, -b], BRUN, 1.4, "--", nom="quart de corde")
            fuite = max(c0, c1 + recul)
            haut.texte(-fuite, -0.35 * b, f"flèche {_fr(a['fleche'], 1)}°<br>au quart de corde", BRUN, dx=-8, ancre="right")
            haut.texte(-fuite, -0.65 * b, f"surface {_fr(b * (c0 + c1) / 2, 2)} m²", NUIT, dx=-8, ancre="right")
            vus += [*pts, (-fuite - 0.45 * b, 0)]
        if c0 and ep:
            p = [(x * c0, y * c0) for x, y in _profil(ep, l["CL0"] or 0.0)]
            coupe.trace([x for x, _ in p + p[:1]], [y for _, y in p + p[:1]], ACIER, 1.8, nom="coupe", fond=0.2)
            coupe.texte(-0.5 * c0, max(y for _, y in p), f"épaisseur {_fr(1000 * ep * c0)} mm ; croix : place de la force", GRIS, dy=12, ancre="center")
            cp = l["cp_corde"] if l["cp_corde"] is not None else 0.25
            coupe.marque(-cp * c0, 0, f"place de la force, à {_fr(cp, 2)} corde", BRUN, 12, "cross-thin", dict(color=BRUN, width=2.5))
            vus2 = p
    haut.ligne(0, ACIER)
    for v, points in ((haut, vus), (coupe, vus2)):
        _cadrer(v, points, (0.12, 0.12) if v is haut else (0.2, 0.45))
    return fig


def courbe_type(aire, centre, bout=None, sommet=0.55, n=81):
    """Courbe lisse de hauteur 1, de l'arrière à l'avant, dont l'aire et le centre sont donnés : flottaison ou aires des sections d'une coque dont on n'a pas le plan de formes.

    aire : part du rectangle ; centre et sommet : depuis l'avant, en part de la longueur ; bout : hauteur à l'arrière ; None : cherchée. Chaque côté du sommet suit cos(π·ξ/2) élevé à une puissance :
    on essaie toutes les puissances et on garde la courbe la plus proche.
    """
    xi, p, a, f = (np.arange(200) + 0.5) / 200, np.linspace(0.15, 5, 195), 1 - sommet, sommet
    lobes = np.cos(pi / 2 * xi) ** p[:, None]
    m0, m1 = lobes.mean(1), (lobes * xi).mean(1)
    essais = np.linspace(0, 0.97, 98) if bout is None else p                                  # second réglage : la hauteur à l'arrière, ou la puissance de l'arrière
    b0, b1 = (essais + (1 - essais) * m0[34], essais / 2 + (1 - essais) * m1[34]) if bout is None else (bout + (1 - bout) * m0, bout / 2 + (1 - bout) * m1)
    A = f * m0[:, None] + a * b0
    C = (f * f * (m0 - m1)[:, None] + a * (f * b0 + a * b1)) / A
    i, j = np.unravel_index(np.argmin((A / aire - 1) ** 2 + (C / centre - 1) ** 2), A.shape)
    t = np.linspace(0, 1, n)
    arriere = lambda q, h: h + (1 - h) * np.cos(pi / 2 * np.clip(1 - t / a, 0, 1)) ** q
    return np.where(t < a, arriere(p[34], essais[j]) if bout is None else arriere(p[j], bout), np.cos(pi / 2 * np.clip((t - a) / f, 0, 1)) ** p[i])


def dessin_coque(d):
    """La carène aux dimensions données : flottaison vue de dessus, profil, aire des sections et maître-couple. Une vue apparaît dès que ses dimensions sont là.

    Sans fichier 3D, c'est une forme type : elle a la longueur, la largeur, le tirant d'eau, les aires et les centres donnés, mais ses lignes ne sont pas celles du vrai bateau.
    """
    c, fig = d["coque"], Figure(1, [160, 135, 160, 165])
    flottaison, profil, aires, section = fig.vues
    L, B, T, vrai = c["Lwl"], c["Bwl"], c["Tc"], {v: p for (v, partie), p in d["dessin"].items() if partie == "carène"}
    avant = (c["x_avant"] if c["x_avant"] is not None else L) or 0.0
    vrai = vrai if L and "dessus" in vrai and abs(np.ptp([p[0] for p in vrai["dessus"]]) - L) < 0.03 * L else {}
    t = np.linspace(0, 1, 81)
    x, m = avant - (1 - t) * (L or 0.0), lambda v: _fr(v, 3).rstrip("0").rstrip(",")
    flottaison.titres("Flottaison, vue de dessus" + ("" if vrai else " (forme type)"), "", "m", True)
    profil.titres("Profil", "", "m", True)
    aires.titres("Aire de chaque section (m²) : sous la courbe, le volume", "x, vers l'avant (m)")
    section.titres("Maître-couple", "largeur (m)", "m", True)
    for v in (flottaison, profil):
        v.ligne(0, ACIER)
    if L:
        flottaison.trace([avant - L, avant], [0, 0], NUIT, 1.2, nom="longueur à la flottaison")
        flottaison.texte(avant - L / 2, 0, f"Lwl {m(L)}", GRIS, dy=-12, ancre="center")
        if B:
            y = B / 2 * courbe_type(c["Aw"] / (L * B) if c["Aw"] else 0.70, c["LCF"] / L if c["LCF"] else 0.56)
            pts = [(p[0], p[1]) for p in vrai["dessus"]] if vrai else [*zip(x, y), *zip(x[::-1], -y[::-1])]
            flottaison.trace([p[0] for p in pts], [p[1] for p in pts], ACIER, 1.8, nom="flottaison", fond=0.2)
            if c["LCF"]:
                flottaison.marque(avant - c["LCF"], 0, "LCF, centre de la flottaison", BRUN, 13, "cross-thin", dict(color=BRUN, width=2.5))
                flottaison.texte(avant - c["LCF"], 0, "LCF", BRUN, dx=6, dy=9)
        if T:
            pts = [(p[0], p[2]) for p in vrai["côté"]] if vrai else [*zip(x, -T * (1 - np.abs(2 * t - 1) ** 4) ** 0.5)]
            profil.trace([p[0] for p in pts + pts[:1]], [p[1] for p in pts + pts[:1]], ACIER, 1.8, nom="carène", fond=0.2)
            if c["LCB"]:
                profil.marque(avant - c["LCB"], -0.35 * T, "LCB, centre de carène", BRUN, 13, "cross-thin", dict(color=BRUN, width=2.5))
                profil.texte(avant - c["LCB"], -0.35 * T, "LCB", BRUN, dx=6)
        volume = c["volume"] or (d["bateau"]["masse"] or 0) / RHO_EAU
        if c["Cp"] and volume:
            Am = volume / (c["Cp"] * L)
            y = Am * courbe_type(c["Cp"], c["LCB"] / L if c["LCB"] else 0.53, min((c["A_tableau"] or 0.0) / Am, 0.9))
            aires.trace([x[0], *x, x[-1]], [0, *y, 0], ACIER, 1.8, nom="aire de la section", fond=0.2)
            aires.texte(avant - L / 2, 0.35 * Am, f"volume {m(volume)} m³ ; Cp {m(c['Cp'])}", NUIT, ancre="center")
            aires.cadre((avant - 1.06 * L, avant + 0.06 * L), (0, 1.15 * Am))
    if B and T:
        Cm = min(max(c["Cm"] or 0.70, 0.35), 0.97)
        z = np.linspace(-T, 0, 41)
        y = B / 2 * (1 - np.abs(z / T) ** (Cm / (1 - Cm)))
        pts = [(p[1], p[2]) for p in vrai["face"]] if vrai else [*zip(y, z), *zip(-y[::-1], z[::-1])]
        section.trace([p[0] for p in pts + pts[:1]], [p[1] for p in pts + pts[:1]], ACIER, 1.8, nom="maître-couple", fond=0.2)
        section.texte(0, -T / 2, f"Bwl {m(B)} ; Tc {m(T)}" + (f" ; Cm {m(c['Cm'])}" if c["Cm"] else ""), NUIT, ancre="center")
        _cadrer(section, [(-B / 2, -T), (B / 2, 0)], (0.15, 0.15))
    for v, haut in ((flottaison, (B or 1.0) / 2), (profil, 0.15 * (T or 1.0))):
        _cadrer(v, [(avant - (L or 10.0), -(T or 1.0) if v is profil else -haut), (avant, haut)], (0.12, 0.12))
    return fig


def dessin_coques(d):
    """Multicoque : les deux coques vues de dessus et de face, à leur entraxe, aux dimensions de la ligne choisie pour la moitié de la masse ; puis leur tirant d'eau selon la charge."""
    c, fig = d["coques"], Figure(1, [210, 190, 200])
    dessus, face, courbe = fig.vues
    coques, dim = _coques(d)
    ecart = d["bateau"]["entraxe"]
    dessus.titres("Vue de dessus" + ("" if ecart else " (l'entraxe se donne dans l'onglet Bateau)"), "x, vers l'avant (m)", "m", True)
    face.titres("Vue de l'avant, bateau à l'arrêt", "m", "m", True)
    courbe.titres("Tirant d'eau (m) selon la charge portée (t)", "charge (t)")
    ys, L, vus = [y for _, y in coques] or [0.0], c["L"], []
    vrai = {v: p for (v, partie), p in d["dessin"].items() if partie == "carène"}
    for y in ys:
        if L:
            dessus.trace([0, L], [y, y], NUIT, 1.2, nom="longueur à la flottaison")
        if dim:
            x0, x1, T, B = dim
            t = np.linspace(0, 1, 61)
            demi = B / 2 * np.minimum(1.0, 2.2 * (1 - t)) ** 0.7
            milieu = lambda pts: (min(p[1] for p in pts) + max(p[1] for p in pts)) / 2
            pts = [(p[0], p[1] - milieu(vrai["dessus"]) + y) for p in vrai["dessus"]] if "dessus" in vrai else [*zip(x0 + t * (x1 - x0), y + demi), *zip((x0 + t * (x1 - x0))[::-1], (y - demi)[::-1])]
            dessus.trace([p[0] for p in pts], [p[1] for p in pts], ACIER, 1.8, nom="flottaison", fond=0.2)
            pts = [(p[1] - milieu(vrai["face"]) + y, p[2]) for p in vrai["face"]] if "face" in vrai else [(y + B / 2 * cos(pi * k), -T * sin(pi * k)) for k in t]
            face.trace([p[0] for p in pts + pts[:1]], [p[1] for p in pts + pts[:1]], ACIER, 1.8, nom="maître-couple", fond=0.2)
            vus += [(y - B, -1.2 * T), (y + B, 0.5 * T)]
    face.ligne(0, ACIER)
    if L and ecart:
        _cote(dessus, (0.5 * L, ys[0]), (0.5 * L, ys[-1]), f"entraxe {_fr(ecart, 2)}", dx=8)
    _cadrer(dessus, [(0, min(ys) - 0.08 * (L or 10)), (L or 10, max(ys) + 0.08 * (L or 10))])
    _cadrer(face, vus)
    points = sorted((l["charge"] / 1e3, l["T"]) for l in d["charges"] if None not in (l["charge"], l["T"]))
    if points:
        courbe.trace([p[0] for p in points], [p[1] for p in points], ACIER, 2.2, nom="tirant d'eau", points=True)
        if d["bateau"]["masse"]:
            for part, nom in ((0.5, "à plat"), (1.0, "coque au vent levée")):
                w = part * d["bateau"]["masse"] / 1e3
                courbe.ligne(w, BRUN, ":", verticale=True)
                courbe.texte(w, 0, nom, BRUN, dx=4, dy=10)
        courbe.cadre((0, 1.35 * max(points[-1][0], (d["bateau"]["masse"] or 0) / 1e3)), (0, 1.15 * max(p[1] for p in points)))
    return fig


def silhouette(contours_3d, titre):
    """Vérification d'un fichier 3D : la pièce vue de côté et de dessus, l'avant à droite."""
    fig = Figure(1, hauteur=230)
    vue = fig.vues[0]
    vue.titres(titre, "x, vers l'avant (m)", "m", True)
    cote, dessus = contours_3d["côté", "coque"], contours_3d["dessus", "coque"]
    bas = min(z for *_, z in cote) - 1.6 * max(abs(y) for _, y, _ in dessus)
    vue.trace([p[0] for p in cote], [p[2] for p in cote], ACIER, 1.6, nom="de côté", fond=0.13)
    pts = [(x, bas + y) for x, y, _ in dessus] + [(x, bas - y) for x, y, _ in dessus[::-1]]
    vue.trace([p[0] for p in pts], [p[1] for p in pts], ACIER, 1.6, nom="de dessus", fond=0.13)
    _cadrer(vue, [(x, z) for x, _, z in cote] + pts)
    vue.texte(max(x for x, *_ in cote), max(z for *_, z in cote), "avant", NUIT, dx=-4, dy=12, ancre="right", taille=12)
    return fig


def contours_lus(voiles, noms, titre):
    """Vérification d'un plan de voilure : chaque contour lu, vu de côté, l'avant à droite. noms : {numéro : à quoi il sert}."""
    fig = Figure(1, hauteur=430)
    vue, vus = fig.vues[0], []
    vue.titres(titre, "x, vers l'avant (m)", "m", True)
    for k, v in enumerate(voiles):
        x, z = [*v.contour[:, 0], v.contour[0, 0]], [*v.contour[:, 1], v.contour[0, 1]]
        vue.trace(x, z, ORANGE if k in noms else GRIS, 1.8, nom=noms.get(k, f"n° {k + 1}"), fond=0.15 if k in noms else 0.0)
        _, cx, cz = aire_et_centre([tuple(p) for p in v.contour])
        vue.texte(cx, cz, f"n° {k + 1}<br>{noms.get(k, 'pas utilisé')}", NUIT, ancre="center")
        vus += list(zip(x, z))
    _cadrer(vue, vus)
    return fig


def bilan_vu_de_dessus(d, voilure, bateau, resultat, posee):
    """Forces horizontales à leur point d'application, dans les axes de la route : le long de la route, elles s'annulent ; en travers aussi. Le bateau est à sa pose, dérive comprise."""
    e = resultat.etat
    c, s = cos(e.derive), sin(e.derive)
    fig = Figure(hauteur=560)
    vue = fig.vues[0]
    vue.titres("Forces vues de dessus", "x, le long de la route (m)", "y, vers sous le vent (m)", True)
    longueur = max(coque.L if bateau.multicoque else coque.x_avant for coque, _ in bateau.coques)
    vus = _bateau(vue, (0, 1), d, voilure, posee)
    groupes = {}                                                                            # une flèche par groupe : résultante, au point moyen
    for nom, (torseurs, _) in resultat.efforts.items():
        for k, t in enumerate(torseurs):
            groupe = ("portance des coques" if k == 1 else "traînée des coques") if nom.startswith("coque ") else "coque et induite" if nom in ("coque", "traînée induite") else \
                "safrans" if nom.startswith("safran") else "quille" if nom == "bulbe" else nom
            groupes.setdefault(groupe, []).append(t)
    forces = []
    for nom, ts in groupes.items():
        normes = [hypot(t.Fx, t.Fy) for t in ts]
        if sum(normes) > 1:
            x, y = (sum(n * getattr(t, q) for n, t in zip(normes, ts)) / sum(normes) for q in "xy")
            forces.append((nom, (x, y), (sum(t.Fx for t in ts), sum(t.Fy for t in ts))))
    plus_grande = max(hypot(*f) for _, _, f in forces)
    echelle = 0.42 * longueur / plus_grande
    marge, ys = [], [-0.45 * longueur, 0.45 * longueur, *(y for _, y in vus)]               # marge : libellés écrits à gauche du bateau, reliés à leur flèche
    for nom, p, f in forces:
        couleur, bout = {"voiles": ORANGE, "fardage": BRUN}.get(nom, ACIER), (p[0] + f[0] * echelle, p[1] + f[1] * echelle)
        texte = f"{nom} {hypot(*f):.0f} N" if plus_grande < 2000 else f"{nom} {_fr(hypot(*f) / 1e3, 2)} kN"
        vue.fleche(p, bout, couleur, 2.6)
        vue.marque(*p, f"{nom} : point d'application", couleur)
        ys.append(bout[1])
        if hypot(*f) > 0.4 * plus_grande or p[0] > 0.8 * longueur:
            vue.texte(*bout, texte, couleur, dx=10, taille=12)
        else:
            marge.append((bout, texte, couleur))
    place, gauche = None, min([0.0, *(b[0] for b, *_ in marge)]) - 0.06 * longueur
    for bout, texte, couleur in sorted(marge, key=lambda m: m[0][1]):
        place = bout[1] if place is None else max(bout[1], place + 0.06 * longueur)
        fig.page["annotations"].append(dict(text=texte, x=bout[0], y=bout[1], ax=gauche, ay=place, xref=vue.x, yref=vue.y, axref=vue.x, ayref=vue.y, xanchor="right", showarrow=True, arrowhead=0,
                                            arrowwidth=0.8, arrowcolor=CLAIR, font=dict(size=12, color=couleur)))
    r = resultat.efforts["voiles"][1]
    a = r["AWA"] * DEG + e.derive                                                           # l'AWA se compte depuis l'axe du bateau
    vue.fleche((1.32 * longueur, -0.42 * longueur), (1.32 * longueur - 0.17 * longueur * cos(a), -0.42 * longueur + 0.17 * longueur * sin(a)), GRIS, 1.8)
    vue.texte(1.34 * longueur, -0.47 * longueur, f"AWS {r['AWS'] / NOEUD:.0f} nds, AWA {r['AWA']:.0f}°", GRIS, ancre="right", taille=12)
    vue.trace([0.0, 1.2 * longueur * c], [0.0, -1.2 * longueur * s], NUIT, 1.0, ":", "axe du bateau")
    vue.fleche((1.1 * longueur, 0.3 * longueur), (1.3 * longueur, 0.3 * longueur), NUIT, 1.8)
    vue.texte(1.32 * longueur, 0.3 * longueur, f"route<br>{_fr(e.vitesse / NOEUD, 1)} nds", NUIT, taille=12)
    vue.texte(1.2 * longueur * c, -1.2 * longueur * s, f"axe du bateau,<br>dérive {_fr(e.derive / DEG, 1)}°", NUIT, dy=12, taille=12)
    vue.cadre((-0.5 * longueur, 1.5 * longueur), (max(ys) + 0.08 * longueur, min(min(ys), -0.5 * longueur) - 0.08 * longueur))      # axe retourné : le vent vient du haut
    return fig


def _series(points, sortie):
    """[(TWS, [(TWA, valeur)], couleur)], du plus clair (vent faible) au plus foncé (vent fort)."""
    vents, clair, fonce = sorted({v for v, _ in points}), (0x9F, 0xBB, 0xD6), (0x0B, 0x25, 0x45)
    for i, vent in enumerate(vents):
        k = i / (len(vents) - 1) if len(vents) > 1 else 0.6
        yield vent, sorted((a, p[sortie]) for (v, a), p in points.items() if v == vent and sortie in p), "#" + "".join(f"{round(p + (q - p) * k):02X}" for p, q in zip(clair, fonce))


def polaire(points):
    """Polaire de vitesse : TWA autour, de 0° en haut (face au vent) à 180° en bas ; vitesse depuis le centre ; une courbe par TWS. points : voir « resultats »."""
    fig, series = Figure(hauteur=640), [s for s in _series(points, "vitesse (nds)") if len(s[1]) > 1]
    vue, rapide = fig.vues[0], max((v for _, s, _ in series for _, v in s), default=10.0)
    pas = next(p for p in (0.5, 1, 2, 5, 10) if rapide / p <= 8)
    bord, place = pas * np.ceil(rapide / pas), lambda a, v: (v * sin(a * DEG), v * cos(a * DEG))
    for rayon in np.arange(pas, bord + pas / 2, pas):                                       # un demi-cercle par pas de vitesse, un rayon tous les 15°
        arc = [place(a, rayon) for a in range(0, 181, 3)]
        vue.trace([x for x, _ in arc], [y for _, y in arc], FILET, 1.0)
        vue.texte(0, rayon, f"{rayon:g}".replace(".", ","), GRIS, dx=-5, ancre="right")
    for a in range(0, 181, 15):
        x, y = place(a, bord)
        vue.trace([0, x], [0, y], CARTE, 1.0)
        if a % 30 == 0:
            vue.texte(*place(a, 1.035 * bord), f"{a}°", GRIS, ancre="center" if a in (0, 180) else "left", dy=4 if a == 0 else -4 if a == 180 else 0)
    for vent, serie, couleur in series:
        nds = [f"TWS {vent:g} nds, TWA {a:g}° : {_fr(v, 2)} nds" for a, v in serie]
        vue.trace([place(a, v)[0] for a, v in serie], [place(a, v)[1] for a, v in serie], couleur, 2.4, nom=f"TWS {vent:g} nds", points=True, texte=nds)
        fig.traces[-1].update(showlegend=True, line={**fig.traces[-1]["line"], "shape": "spline"})
        for signe, nom in ((1, "au vent"), (-1, "sous le vent")):                           # meilleur VMG parmi les angles calculés
            gain, a, v = max((signe * v * cos(a * DEG), a, v) for a, v in serie)
            if gain > 0:
                x, y = place(a, v)
                fig.traces.append(dict(type="scatter", mode="markers", x=[x], y=[y], xaxis=vue.x, yaxis=vue.y, showlegend=False, hoverinfo="text", text=[f"TWS {vent:g} nds : meilleur VMG {nom}, {_fr(gain, 2)} nds à {a:g}°"],
                                       marker=dict(size=11, color="white", symbol="diamond", line=dict(color=couleur, width=2))))
    vue.titres("Polaire : vitesse du bateau (nds) selon le TWA", meme_echelle=True)
    for t in fig.traces:
        t.setdefault("showlegend", False)
    fig.page.update(showlegend=True, legend=dict(x=0.75, y=0.98, bgcolor="rgba(255,255,255,0.8)"))
    for axe in (vue.axe_x, vue.axe_y):
        axe["visible"] = False
    vue.cadre((-0.12 * bord, 1.18 * bord), (-1.09 * bord, 1.09 * bord))
    return fig


def resultats(points, sortie):
    """points : {(TWS en nds, TWA en degrés) : {sortie : valeur}}. Une courbe par TWS, du plus clair (vent faible) au plus foncé (vent fort)."""
    fig = Figure(hauteur=330)
    vue = fig.vues[0]
    courbes = [(f"{vent:g} nds", [a for a, _ in serie], [y for _, y in serie], couleur, "-", 2.4) for vent, serie, couleur in _series(points, sortie) if len(serie) > 1]
    vue.titres(sortie, "TWA (degrés)")
    if courbes:
        vue.courbes(courbes)
    return fig
