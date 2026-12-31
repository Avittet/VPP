# -*- coding: utf-8 -*-
"""Ce que la page montre des calculs. Rien n'est recopié : tout vient des objets « Methode » que le VPP exécute."""
from html import escape
from math import inf

import marimo as mo

from . import dessins, fiche
from .appendices import ALLONGEMENT, FORCES_APPENDICE, SURFACE_BULBE, TIRANT_EFFECTIF
from .coques import COQUE_SOULAGEE, SURFACE_DELFT
from .ecriture import symbole
from .equilibre import DECOLLAGE, phrase_decollage, poussee_au_decollage
from .fardage import CYLINDRE, FARDAGE_ORC
from .methode import Composante, nombre
from .reperes import NOEUD
from .vent import VENT_APPARENT
from .voiles import FORCES_VOILES, PROPORTIONS, aire_et_centre, contours

NON = "non comptée"
PHRASES = {
    "Voiles": "La force du vent sur les voiles : une portance perpendiculaire au vent apparent, et plusieurs traînées dans son sens.",
    "Fardage": "La traînée du vent sur tout ce qui n'est pas une voile, élément par élément.",
    "Appendices": "La quille, la dérive et les safrans portent la force qui s'oppose à celle des voiles, et ils freinent ; un foil porte aussi le bateau vers le haut. Clique sur un appendice pour l'ouvrir.",
    "Coques": "Ce qui freine la coque, classé par type de résistance, puis le couple qui la fait lofer, ce qui la redresse et ce qui la ramène à plat."}
# Calculs intermédiaires : ils ne donnent pas un effort de plus, mais servent aux autres. Montrés dans les onglets de formules.
VENT = {"vent apparent": Composante((VENT_APPARENT,), "AWA", "vitesse")}
AUTRES = {
    "Voiles": {"proportions": Composante((PROPORTIONS,), "fraction", "I"), **VENT, "forces": Composante((FORCES_VOILES,), "F_avant", "AWA")},
    "Fardage": {**VENT, "un cylindre, pour comparer": Composante((), "CD", "AWS", (CYLINDRE,))},
    "Appendices": {"allongement": Composante((ALLONGEMENT,), "AR_eff", "b"), "forces": Composante((FORCES_APPENDICE,), "F_cote", "angle")},
    "Coques": {"surface mouillée": Composante((SURFACE_DELFT,), "S0", "volume"), "coque soulagée": Composante((COQUE_SOULAGEE,), "k_S", "part")}}
BLEU, GRIS, FILET, ALERTE = "#2E5A88", "#5B6B7A", "#C5D1DD", "#9A3412"


# ------------------------------------------------------------------------------------------------ éléments de mise en page
def _effort(v):
    """Un effort à trois chiffres ; « 0 » sous un centième."""
    return nombre(float(f"{v:.3g}")) if abs(v) >= 0.01 else "0"


def _cellule(texte, style="", colonnes=1):
    return f'<td colspan="{colonnes}" style="padding:4px 12px 4px 0;border:none;border-bottom:1px solid {FILET};vertical-align:middle;{style}">{texte}</td>'


def _entete(noms, a_droite=()):
    return "<tr>" + "".join(f'<th style="text-align:{"right" if n in a_droite else "left"};padding:5px 12px 5px 0;border:none;border-bottom:2px solid #0B2545;font-size:0.85rem;vertical-align:bottom">{n}</th>' for n in noms) + "</tr>"


def _table(entete, corps):
    return f'<div style="overflow-x:auto"><table style="width:auto;border-collapse:collapse;font-size:0.9rem"><thead>{entete}</thead><tbody>{corps}</tbody></table></div>'


def etiquette(texte, pleine=True, couleur=BLEU):
    style = f"background:{couleur};color:white" if pleine else f"color:{GRIS};background:white"
    return f'<span style="display:inline-block;border:1px solid {couleur if pleine else FILET};border-radius:9px;padding:0 9px;font-size:0.78rem;white-space:nowrap;{style}">{texte}</span>'


def tableau(lignes):
    """lignes : [{colonne : valeur}]. La première colonne est à gauche, les nombres à droite."""
    noms = list(lignes[0])
    corps = "".join("<tr>" + "".join(_cellule(escape(str(v)), f'text-align:{"right" if i else "left"};white-space:nowrap;{"font-weight:700" if ligne[noms[0]] == "Somme" else ""}') for i, v in enumerate(ligne.values())) + "</tr>" for ligne in lignes)
    return mo.Html(_table(_entete(noms, noms[1:]), corps))


_AVANT, _APRES = mo.md("$FORMULE$").text.split("FORMULE")                 # l'enveloppe que marimo met autour d'une formule LaTeX


def tex(formule):
    return _AVANT + escape(formule) + _APRES


# ------------------------------------------------------------------------------------------------ les cases de la fiche
def cases(d):
    """Un champ par case de la fiche d. À créer une seule fois par bateau chargé : les champs gardent alors ce qu'on y tape pendant que la page recalcule."""
    def champ(c, v):
        if c.choix == ("",):
            return mo.ui.text(value=v or "", debounce=True, full_width=True)
        return mo.ui.dropdown(list(c.choix), value=v, allow_select_none=v is None, full_width=True) if c.choix else mo.ui.number(value=v, debounce=True, full_width=True)
    feuille = lambda f, valeurs: mo.ui.dictionary({k: champ(c, valeurs[k]) for k, c in fiche.CHAMPS[f].items()})
    return mo.ui.dictionary({**{f: feuille(f, d[f]) for f in fiche.UNIQUES}, **{f: mo.ui.array([feuille(f, l) for l in d[f]]) for f in fiche.LISTES}})


def _aide(c, v, d, ligne=None, court=False):
    """Sous une case ou à côté : ce qui manque ou sort de la plage habituelle, puis cette plage et son origine. court : la plage seule, l'origine au survol."""
    probleme, t = fiche.defaut(c, v), fiche.texte_plage(c, d, ligne)
    marque = etiquette(probleme, couleur=BLEU if probleme == "à remplir" else ALERTE) if probleme else etiquette("hors plage", couleur=ALERTE) if fiche.hors_plage(c, v, d, ligne) else ""
    vide = f"vide : {escape(c.vide)}" if c.vide and v in (None, "") else ""
    if court:
        return f'<div title="{escape(c.origine)}" style="font-size:0.72rem;color:{GRIS};line-height:1.3;margin-top:2px">{" ".join(filter(None, (marque, t, vide)))}</div>'
    habituel = f"habituel : <b>{t}</b>" + (f" ; {escape(c.origine)}" if c.origine else "") if t else escape(c.origine)
    return f'<div style="font-size:0.76rem;color:{GRIS};line-height:1.3">{" ".join(filter(None, (marque, " ; ".join(filter(None, (habituel, vide))))))}</div>'


def formulaire(feuille, champs, d, ligne=None, groupes=None):
    """Les cases d'une feuille, ou d'une ligne de liste, rangées par groupe. La source d'une valeur s'affiche au survol de son nom."""
    valeurs, blocs = d[feuille] if ligne is None else ligne, {}
    for k, c in fiche.champs(feuille, d, ligne).items():
        source = d["sources"][feuille].get(k) if ligne is None else ligne.get("source")
        if groupes is None or c.groupe in groupes:
            blocs[c.groupe] = blocs.get(c.groupe, "") + (
                f'<div style="border-bottom:1px solid {FILET};padding:5px 0"><div title="{escape("source : " + source if source else "")}" style="font-size:0.86rem;margin-bottom:3px">{escape(c.titre)}{f" <span style=color:{GRIS}>({c.unite})</span>" if c.unite else ""}</div>'
                f'<div style="display:grid;grid-template-columns:118px minmax(0,1fr);gap:10px;align-items:center"><div>{champs[k]}</div>{_aide(c, valeurs[k], d, ligne)}</div></div>')
    return mo.Html("".join((f'<div style="font-weight:700;margin:12px 0 2px">{escape(g)}</div>' if g else "") + f'<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(330px,1fr));gap:2px 26px">{b}</div>' for g, b in blocs.items()))


def cote_a_cote(cases, figure):
    """Les cases à gauche ; à droite, le dessin qu'elles construisent, qui reste visible quand on descend."""
    return mo.Html(f'<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(380px,1fr));gap:26px;align-items:start"><div>{cases}</div><div style="position:sticky;top:8px">{figure}</div></div>')


def grille(feuille, champs, d, retirer, calculs=None):
    """Une liste de la fiche : une ligne par élément, une colonne par grandeur. retirer : boutons ; calculs : {titre : fonction(ligne)}, colonnes déduites des autres."""
    colonnes, calculs, corps = fiche.CHAMPS[feuille], calculs or {}, ""
    for i, l in enumerate(d[feuille]):
        corps += "<tr>" + "".join(_cellule(f'<div style="min-width:{118 if c.choix else 74}px">{champs[i][k]}{_aide(c, l[k], d, l, court=True)}</div>', "padding-right:6px;vertical-align:top") for k, c in colonnes.items())
        corps += "".join(_cellule(nombre(float(f"{v:.3g}")) if (v := f(l)) is not None else "", "text-align:right;vertical-align:top;padding-top:9px") for f in calculs.values()) + _cellule(retirer[i], "vertical-align:top") + "</tr>"
    titres = [f'<span title="{escape(c.origine)}">{escape(c.titre)}{f" ({c.unite})" if c.unite else ""}</span>' for c in colonnes.values()]
    return mo.Html(_table(_entete([*titres, *calculs, ""], list(calculs)), corps)) if d[feuille] else mo.md("")


def places(champs, d):
    """La place de chaque élément dans le bateau, à modifier ici."""
    titres = dict(x="x (m)", y="y (m)", z="z (m)", cant="cant (°)", rake="rake (°)", calage="calage (°)")
    lignes = [("mât, à l'amure de la grand-voile", "voiles", champs["voiles"], d["voiles"], ("x", "z"))]
    lignes += [(l["nom"] or "appendice sans nom", "appendices", champs["appendices"][i], l, tuple(titres)) for i, l in enumerate(d["appendices"])]
    lignes += [(f"fardage : {l['nom'] or 'sans nom'}", "fardage", champs["fardage"][i], l, ("x", "z")) for i, l in enumerate(d["fardage"])]
    lignes += [(f"équipage : {l['nom'] or 'sans nom'}", "equipage", champs["equipage"][i], l, ("x", "y", "z")) for i, l in enumerate(d["equipage"])]
    case = lambda f, ui, l, k: _cellule(f'<div style="width:92px">{ui[k]}{_aide(fiche.CHAMPS[f][k], l[k], d, l, court=True)}</div>', "vertical-align:top")
    corps = "".join("<tr>" + _cellule(f"<b>{escape(nom)}</b>", "vertical-align:top;padding-top:9px") + "".join(case(f, ui, l, k) if k in utiles else _cellule("") for k in titres) + "</tr>" for nom, f, ui, l, utiles in lignes)
    return mo.Html(_table(_entete(["élément", *titres.values()]), corps))


def voiles_dessinees(d, voilure):
    """Surface et centre de chaque voile, mesurés sur son contour."""
    noms, lignes = dict(S_gv="grand-voile", S_foc="foc", S_spi="spi"), []
    for n, p in contours(d["voiles"], voilure).items():
        S, x, z = aire_et_centre(p)
        lignes.append({"voile": noms[n], "surface du contour (m²)": nombre(float(f"{S:.3g}")), "surface comptée (m²)": nombre(d["voiles"][n] or float(f"{S:.3g}")), "x du centre (m)": nombre(float(f"{x:.3g}")), "hauteur du centre (m)": nombre(float(f"{z:.3g}"))})
    return tableau(lignes) if lignes else mo.md("<small>Les surfaces s'affichent quand les dimensions d'une voile sont complètes.</small>")


def ordres_de_grandeur(lignes):
    """[(rapport, valeur, (mini, maxi), origine)] : le bateau comparé à ce qui se fait."""
    corps = "".join("<tr>" + _cellule(escape(nom)) + _cellule(f"<b>{nombre(float(f'{v:.3g}'))}</b>", "text-align:right") + _cellule(f"{nombre(a)} à {nombre(b)}", "white-space:nowrap")
                    + _cellule(etiquette("dans la plage", False) if a <= v <= b else etiquette("hors plage", couleur=ALERTE)) + _cellule(f'<span style="font-size:0.8rem;color:{GRIS}">{escape(o)}</span>') + "</tr>" for nom, v, (a, b), o in lignes)
    return mo.Html(_table(_entete(["rapport", "ton bateau", "habituel", "", ""], ["ton bateau"]), corps)) if lignes else mo.md("")


def reste_a_faire(manque, erreur=""):
    """Ce qu'il faut encore remplir, onglet par onglet."""
    if erreur:
        return mo.callout(mo.md(f"**Le VPP ne peut pas calculer ce bateau.** {erreur}"), kind="danger")
    n = sum(map(len, manque.values()))
    texte = "\n".join(f"- **{onglet}** : {' ; '.join(t[:6])}{f' ; et {len(t) - 6} de plus' if len(t) > 6 else ''}" for onglet, t in manque.items())
    return mo.callout(mo.md(f"**Il reste {n} chose{'s' if n > 1 else ''} à remplir avant de calculer.**\n\n{texte}"), kind="info")


# ------------------------------------------------------------------------------------------------ ce que le VPP compte
def _plage(limite):
    return f"{nombre(limite.mini)} et plus" if limite.maxi == inf else f"{nombre(limite.mini)} à {nombre(limite.maxi)}"


def hors_plage(methode, valeurs):
    """Limites de validité dépassées, en une phrase ; vide si tout est respecté."""
    return " ; ".join(f"{l.explication} : {nombre(l.valeur)}, prévu : {_plage(l)}" for l in methode.limites(**valeurs) if not l.respectee)


def etat(element, resultat):
    """[(composante, méthode choisie ou None, effort, unité, remarque)] : chaque part de l'effort d'un élément, comptée ou non. Effort None : rien d'ajouté."""
    details = resultat.efforts[element.nom][1]
    parts, calculs, lignes = dict(details["parts"]), [(m, v) for m, v, _ in details["calculs"]], []
    if "traînée induite" in resultat.efforts:
        calculs += [(m, v) for m, v, _ in resultat.efforts["traînée induite"][1]["calculs"]]
    notes, planante = element.remarques() if hasattr(element, "remarques") else {}, element.choix.get("coque planante")
    table = getattr(element, "table", None) and (("vagues",) if "vagues" in element.choix else [t for t in element.choix if t not in ("gradient de vent", "vrillage")])        # composantes que la table donne
    for type_, m in element.choix.items():
        valeur, unite = parts.pop(type_, (None, ""))
        alerte = next((hors_plage(m, v) for n, v in calculs if n is m), "") if m else ""
        if "a_flot" in details:
            remarque = "en vol, la coque ne touche pas l'eau" if m else ""
        elif table and type_ in table:
            remarque = "lue dans la table importée" if valeur is not None else "remplacée par la table importée"
        elif m is None:
            remarque = "" if planante else notes.get(type_, "")
        elif valeur is None and m is TIRANT_EFFECTIF:
            valeur, unite, remarque = resultat.efforts["traînée induite"][1]["trainee"], "N", "pour tout le bateau : coque, quille et safrans"
        elif valeur is None and planante:
            remarque = "remplacée par la coque planante"
        else:
            remarque = f"hors plage ({alerte})" if alerte else notes.get(type_, "")
        lignes.append((type_, m, valeur, unite, remarque))
    return lignes + [(t, None, v, u, "") for t, (v, u) in parts.items()]          # efforts qui vont avec une composante, ou table importée


def menus(element, changer):
    """{composante : menu des méthodes} ; pas de menu quand il n'y a pas de choix. changer(composante, nom de la méthode)."""
    resultat = {}
    for t, c in element.composantes.items():
        noms = [m.nom for m in c.methodes] + [NON] * c.facultative
        if len(noms) > 1:
            choisie = element.choix[t].nom if element.choix[t] else NON
            resultat[t] = mo.ui.dropdown(noms, value=choisie if choisie in noms else None, on_change=lambda nom, t=t: changer(t, nom), full_width=True)
    return resultat


def composantes(colonnes, resultat, choix, sommaire=False):
    """Tableau « ce que le VPP compte ». colonnes : [(titre, élément)], le premier porte les menus ; choix : {composante : menu}."""
    tables, corps = [etat(x, resultat) for _, x in colonnes], ""
    for k, (type_, m, _, _, remarque) in enumerate(tables[0]):
        compte = m is not None and "remplacée" not in remarque
        suite = type_ not in colonnes[0][1].choix                                     # effort sans menu : la traînée qui va avec une portance
        methode = choix[type_] if type_ in choix else escape(m.nom) if m else ""
        gris = "" if compte or suite else f"color:{GRIS};"
        corps += "<tr>" + _cellule(f"<b>{type_}</b>" if not suite else type_, gris) + _cellule(f'<div style="min-width:235px">{methode}</div>', gris)
        for t in tables:
            _, _, v, u, _ = t[k] if k < len(t) else (0, 0, None, "", "")
            corps += _cellule(f"{_effort(v)} {u}" if v is not None else "", f"text-align:right;white-space:nowrap;{gris}")
        corps += _cellule(etiquette("comptée") if compte or suite else etiquette(NON, False)) + _cellule(f'<span style="font-size:0.8rem;color:{ALERTE if remarque.startswith(("hors plage", "comptée deux fois")) else GRIS}">{escape(remarque)}</span>', "max-width:330px") + "</tr>"
    titres = ["effort" if len(colonnes) == 1 else t for t, _ in colonnes]
    return mo.Html(_table(_entete(["composante", "méthode", *titres, "", ""], titres), corps))


def fardage(element, resultat, choix):
    """Le tableau de l'ORC : coefficient et surface à AWA 0° et 90°, puis l'effort à l'AWA du bateau. choix : {élément : menu}."""
    lignes, e, corps = resultat.efforts["fardage"][1]["lignes"], resultat.etat, ""
    for nom, v in element.elements.items():
        l = lignes.get(nom)
        chiffres = [v["z"], v["Cd_face"], v["h"] * v["l_face"], v["Cd_cote"], v["h"] * v["l_cote"]] + ([l["AWS"] / NOEUD, l["AWA"], l["CdA"], l["Fx"], l["Fy"], l["Mx"]] if l else [])
        gris = "" if l else f"color:{GRIS};"
        corps += "<tr>" + _cellule(f"<b>{escape(nom)}</b>", gris) + "".join(_cellule(_effort(c), f"text-align:right;{gris}") for c in chiffres) + "".join(_cellule("") for _ in range(11 - len(chiffres))) + _cellule(choix[nom]) + "</tr>"
    total = [sum(l[q] for l in lignes.values()) for q in ("Fx", "Fy", "Mx")]
    corps += "<tr>" + _cellule("<b>total</b>" + (" (table importée)" if element.table else ""), colonnes=9) + "".join(_cellule(f"<b>{_effort(c)}</b>", "text-align:right") for c in total) + _cellule("") + "</tr>"
    groupe = lambda t, n: f'<th colspan="{n}" style="text-align:center;border:none;border-bottom:1px solid {FILET};padding:4px 12px 4px 0;font-size:0.85rem">{t}</th>'
    noms = ["élément", "Zce (m)", "Cd", "A (m²)", "Cd ", "A (m²) ", "AWS (nds)", "AWA (°)", "Cd·A (m²)", "Fx (N)", "Fy (N)", "Mx (N·m)", ""]
    return mo.Html(_table("<tr>" + groupe("", 2) + groupe("AWA 0°", 2) + groupe("AWA 90°", 2) + groupe("à l'équilibre", 6) + groupe("", 1) + "</tr>" + _entete(noms, noms[1:]), corps))


# ------------------------------------------------------------------------------------------------ formules d'une composante
def onglets(page, element):
    """{composante : Composante} : les onglets de formules d'un élément."""
    if page == "Fardage":
        return {**{n: Composante((FARDAGE_ORC,), "D", "AWA") for n in element.elements}, **AUTRES[page]}
    autres = AUTRES[page]
    if getattr(element, "role", "") == "bulbe":
        autres = {"surface mouillée": Composante((SURFACE_BULBE,), "S", "longueur")}
    if getattr(element, "role", "") == "embase":
        autres = {}
    if page == "Coques" and (hasattr(element, "charges") or element.nom == "stabilité"):
        autres = {}
    return {**element.composantes, **autres}


def valeurs_du_bateau(page, element, type_, composante, resultat):
    """(entrées de toutes les méthodes d'une composante, avec les valeurs du bateau à l'équilibre ; noms de celles que le bateau ne donne pas, prises en exemple)."""
    details = resultat.efforts[element.nom][1]
    details = details.get("a_flot", details)                                                 # en vol : la coque comme si elle portait tout le bateau
    valeurs = {n: v for m in (*composante.autres, *composante.methodes) for n, v in m.exemple().items()}
    connus = {n: v for n, v in details.get("connus", {}).items() if v is not None}
    if page == "Fardage" and type_ in element.elements:
        connus.update(element.elements[type_])
    calculs = details["calculs"] + (resultat.efforts["traînée induite"][1]["calculs"] if "traînée induite" in resultat.efforts else [])
    for m, v, pour in calculs:
        if m in composante.methodes and (pour in ("", type_) or type_ not in element.composantes):
            connus.update(v)
    valeurs.update({n: v for n, v in connus.items() if n in valeurs and isinstance(v, (int, float))})
    return valeurs, {n for n in valeurs if n not in connus and n not in ("g", "rho", "nu")}


def saisies(composante, valeurs):
    """Un champ par entrée : les méthodes d'une même composante partagent les mêmes."""
    return mo.ui.dictionary({n: mo.ui.number(value=float(f"{valeurs[n]:.4g}"), debounce=True, full_width=True) for m in (*composante.methodes, *composante.autres) for n in m.entrees})


def entrees(composante, champs, exemples=()):
    """Les champs, avec leur symbole, leur unité et leur sens. exemples : entrées que le bateau ne donne pas."""
    sens = {}
    for m in (*composante.methodes, *composante.autres):                             # celles du VPP d'abord
        for n, e in m.entrees.items():
            sens.setdefault(n, e)
    return mo.Html('<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(400px,1fr));gap:2px 26px;font-size:0.88rem">' + "".join(
        f'<div style="display:grid;grid-template-columns:112px 118px minmax(0,1fr);gap:8px;align-items:center;border-bottom:1px solid {FILET};padding:3px 0"><div style="overflow:hidden;font-size:0.95em">{tex(symbole(n))}</div><div>{champs[n]}</div>'
        f'<div style="font-size:0.8rem;line-height:1.25"><span style="color:{GRIS}">{u}</span> {escape(texte)}{" " + etiquette("exemple, à choisir", couleur=ALERTE) if n in exemples else ""}</div></div>' for n, (u, _, texte) in sens.items()) + "</div>")


def formules(methode, valeurs):
    """Les lignes du calcul : la formule, la même avec les valeurs, le résultat et ce qu'il veut dire."""
    resultat = lambda nom, r, u: f'<div style="display:flex;gap:0.4em;align-items:baseline;color:#0B2545">{tex(symbole(nom))}<b>= {nombre(r)}{" " + u if u else ""}</b></div>' if r is not None else ""
    lignes = "".join(
        f'<div style="display:grid;grid-template-columns:minmax(0,3fr) minmax(0,1.5fr);gap:2px 22px;padding:9px 0;border-top:1px solid {FILET}">'
        f'<div style="overflow-x:auto;overflow-y:hidden;padding:4px 0"><div>{tex(formule)}</div><div style="color:{GRIS};margin-top:12px">{tex(chiffree)}</div></div>'
        f'<div style="font-size:0.9rem;align-self:center">{resultat(nom, r, unite)}{escape(explication)}</div></div>'
        for nom, formule, chiffree, r, unite, explication in methode.detail(**valeurs))
    return f"<div class='formules'><style>.formules .katex .base {{margin: 5px 0}}</style>{lignes}</div>"          # la marge écarte les lignes d'une formule coupée


def legende(methode):
    """Ce que veut dire chaque entrée d'une formule ; ses résultats sont expliqués à côté de leur ligne."""
    return f'<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(330px,1fr));gap:1px 22px;font-size:0.8rem;color:{GRIS};border-top:1px solid {FILET};padding-top:6px">' + "".join(
        f'<div style="display:flex;gap:0.5em;align-items:baseline">{tex(symbole(n))}<span>{escape(texte)}{f" ({u})" if u else ""}</span></div>' for n, (u, _, texte) in methode.entrees.items()) + "</div>"


def tables(methode):
    """Courbes utilisées par la formule, point par point."""
    ligne = lambda t, v: f'<tr>{_cellule(t, f"color:{GRIS}")}{"".join(_cellule(nombre(x)) for x in v)}</tr>'
    corps = "".join(f'<div style="margin:8px 0;overflow-x:auto">{tex(symbole(n))} <span style="color:{GRIS}">{escape(c.nom)} ; {escape(c.source)}</span>'
                    f'<table style="font-size:0.8rem;width:auto">{ligne("x", c.x)}{ligne("y", c.y)}</table></div>' for n, c in methode.tables.items())
    return f'<details style="margin-top:8px"><summary style="cursor:pointer;color:{GRIS}">Tables de cette formule ({len(methode.tables)})</summary>{corps}</details>' if methode.tables else ""


def origine(methode, valeurs):
    """D'où vient une formule, comment elle a été obtenue et jusqu'où elle vaut, avec les valeurs du bateau."""
    limites = methode.limites(**valeurs)
    corps = "".join("<tr>" + _cellule(escape(l.explication)) + _cellule(_plage(l)) + _cellule(f"<b>{nombre(l.valeur)}</b>")
                    + _cellule(etiquette("dans la plage", False) if l.respectee else etiquette("hors plage", couleur=ALERTE)) + "</tr>" for l in limites)
    hypotheses = f"{escape(methode.hypotheses[0].upper() + methode.hypotheses[1:])}." if methode.hypotheses else ""
    partie = lambda titre, texte: f'<div style="color:{GRIS}">{titre}</div><div>{texte}</div>'
    return ('<div style="display:grid;grid-template-columns:150px minmax(0,1fr);gap:6px 14px;font-size:0.9rem;margin:4px 0 10px">'
            + partie("Comment c'est obtenu", f"{etiquette(methode.nature, False)} {escape(methode.obtention[0].upper() + methode.obtention[1:])}.")
            + (partie("Valable pour", hypotheses + (_table(_entete(["limite", "plage", "ici", ""]), corps) if limites else "")) if hypotheses or limites else "")
            + partie("Source", f"{escape(methode.source[0].upper() + methode.source[1:])}.") + "</div>")


def carte(methode, valeurs):
    """Une méthode en entier : origine, limites, calcul ligne par ligne, tables."""
    v = {n: valeurs[n] for n in methode.entrees}
    return mo.Html(f'<div style="color:#0B1F33">{origine(methode, v)}{formules(methode, v)}{tables(methode)}</div>')


def comparaison(composante, valeurs, choisie):
    """Le même résultat par chaque méthode, avec les mêmes entrées."""
    corps = ""
    for m in (*composante.methodes, *composante.autres):
        v = {n: valeurs[n] for n in m.entrees}
        unite, texte = next(((u, e) for n, _, u, e in m.lignes if n == composante.sortie), ("", ""))
        r = m._calcul(**v).get(composante.sortie)
        marques = [etiquette("comptée") if m is choisie else etiquette(NON, False), etiquette(m.nature, False), *([etiquette("hors plage", couleur=ALERTE)] if hors_plage(m, v) else [])]
        corps += "<tr>" + _cellule(f"<b>{escape(m.nom)}</b>" if m is choisie else escape(m.nom), "min-width:150px") + _cellule(f"{nombre(r)} {unite}" if r is not None else "", "text-align:right;white-space:nowrap") + _cellule(" ".join(marques), "line-height:1.7") + "</tr>"
    premiere = (*composante.methodes, *composante.autres)[0]
    sens = next((e for n, _, _, e in premiere.lignes if n == composante.sortie), "")
    return mo.Html(f'<div style="font-size:0.85rem;color:{GRIS}">{escape(sens[:1].upper() + sens[1:])} ; avec les valeurs ci-dessus :</div>' + _table(_entete(["méthode", "résultat", ""], ["résultat"]), corps))


def bloc_formules(composante, champs, choisie, tables_importees=(), exemples=()):
    """Tout un onglet de formules : entrées, comparaison des méthodes, courbe, puis chaque méthode en détail."""
    valeurs, methodes = champs.value, (*composante.methodes, *composante.autres)
    figure = dessins.comparer_methodes(composante, valeurs, choisie, tables_importees) if composante.axe in valeurs and composante.axe in dessins.AXES else None
    titre = lambda m: f"{m.nom} ({'comptée' if m is choisie else NON})"
    return mo.vstack([
        entrees(composante, champs, exemples),
        mo.hstack([comparaison(composante, valeurs, choisie), figure.html(False)], widths=[1, 1.15], align="start", gap=2) if figure else comparaison(composante, valeurs, choisie),
        mo.accordion({titre(m): carte(m, valeurs) for m in methodes}, multiple=True, expanded=[titre(choisie if choisie in methodes else methodes[0])]),
    ], gap=1)


def tables_comparables(element, type_, tables, resultat):
    """Courbe d'une table importée ou de la fiche, à tracer avec les formules de cette composante : [(nom, x, y)]."""
    table = tables.get(element.nom) or (tables.get("coque") if "coque" in element.nom else None)
    courbes = []
    if type_ == "vagues":
        if table and "R_vagues_N" in table:
            courbes.append(("table importée", table["vitesse_nds"], table["R_vagues_N"]))
        elif hasattr(element, "charges"):
            v = element.vagues[element.charges[0]].x
            courbes.append(("table de la fiche, à cette charge", v, [element.resistance_vagues(n * NOEUD, resultat.efforts[element.nom][1]["charge"]) for n in v]))
    elif type_ == "portance" and table:
        x = "AWA_deg" if element.nom == "voiles" else "incidence_deg"
        courbes.append(("table importée", table[x], table["CL"]))
    return courbes


def calculs_du_vpp(resultat):
    """Toutes les formules évaluées à l'équilibre, élément par élément."""
    def bloc(calculs):
        return lambda: mo.vstack([mo.vstack([mo.md(f"**{m.nom}{f', {pour}' if pour else ''}**"), mo.Html(formules(m, v) + legende(m))], gap=0.3) for m, v, pour in calculs], gap=1.2)
    return mo.accordion({f"{nom[0].upper()}{nom[1:]} ({len(d['calculs'])} formule{'s' if len(d['calculs']) > 1 else ''})": mo.lazy(bloc(d["calculs"])) for nom, (_, d) in resultat.efforts.items() if d["calculs"]}, multiple=True)


def decollage(bateau, resultat):
    """La règle qui décide si le bateau vole, avec ses valeurs."""
    phrase = phrase_decollage(*poussee_au_decollage(bateau, resultat.etat.TWS))
    return mo.vstack([mo.md(f"### Décollage\n**{phrase}**\n\nRègle de l'ORC (2026, § 3.5.3) : dans un vent donné, un bateau vole s'il peut décoller à au moins un angle du vent ; il garde ensuite son vol en changeant de cap."),
                      carte(DECOLLAGE, bateau.decollage), mo.Html(legende(DECOLLAGE))])


def bilan_des_composantes(bateau, resultat):
    """Sur une seule table, tout ce que le VPP compte et ne compte pas, élément par élément."""
    corps = ""
    for x in bateau.tous:
        if getattr(x, "choix", None) and x.nom in resultat.efforts:
            for k, (type_, m, v, u, remarque) in enumerate(etat(x, resultat)):
                compte = (m is not None or type_ not in x.choix) and "remplacée" not in remarque
                gris = "" if compte else f"color:{GRIS};"
                corps += "<tr>" + _cellule(f"<b>{x.nom}</b>" if not k else "") + _cellule(type_, gris) + _cellule(escape(m.nom) if m else "", gris) + _cellule(f"{_effort(v)} {u}" if v is not None else "", f"text-align:right;white-space:nowrap;{gris}") \
                    + _cellule(etiquette("comptée") if compte else etiquette(NON, False)) + "</tr>"
    return mo.Html(_table(_entete(["élément", "composante", "méthode", "effort", ""], ["effort"]), corps))


