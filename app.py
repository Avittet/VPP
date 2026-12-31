# /// script
# requires-python = ">=3.12"
# dependencies = ["marimo==0.26.1", "numpy", "scipy", "openpyxl"]
# ///
import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium", app_title="VPP de cours")


@app.cell(hide_code=True)
def _():
    import os
    import sys
    from pathlib import Path

    import marimo as mo

    from vpp import affichage, dessins, fiche, hydrostatique, plan_voilure
    from vpp.vue_3d import vue_3d
    from vpp.bateau import construire, ordres_de_grandeur
    from vpp.equilibre import resoudre, sorties
    from vpp.reperes import DEG, NOEUD
    from vpp.tables import lire_csv

    def fr(v, n=1):
        """Nombre à la française, n décimales."""
        return f"{v:.{n}f}".replace(".", ",").replace("-", "−")
    return DEG, NOEUD, Path, affichage, construire, dessins, fiche, fr, hydrostatique, lire_csv, mo, ordres_de_grandeur, os, plan_voilure, resoudre, sorties, sys, vue_3d


@app.cell(hide_code=True)
async def _(Path, mo, os, sys):
    async def _lire_public(nom):
        """Fichier du dossier public, dans le navigateur ou sur l'ordinateur."""
        chemin = mo.notebook_location() / "public" / nom
        if sys.platform == "emscripten":
            from pyodide.http import pyfetch

            return await (await pyfetch(str(chemin))).bytes()
        with open(chemin, "rb") as fichier:
            return fichier.read()

    fiches = {nom: await _lire_public(f"{nom}.xlsx") for nom in ("YD-41", "Laser", "Gunboat 48", "Moth")}
    if _dossier := os.environ.get("VPP_FICHES"):                           # tes propres bateaux, rangés dans un autre dossier : voir README.md
        fiches |= {f.stem: f.read_bytes() for f in sorted(Path(_dossier).glob("*.xlsx"))}
    exemples = {page: (nom, await _lire_public(nom)) for page, nom in (
        ("Voiles", "exemple_voiles.csv"), ("Fardage", "exemple_fardage.csv"), ("Appendices", "exemple_quille.csv"), ("Coques", "exemple_coque.csv"))}
    return exemples, fiches


@app.cell(hide_code=True)
def _(hydrostatique, mo):
    voilure_ui = mo.ui.dropdown({"grand-voile et foc": "foc", "grand-voile et spi": "spi"}, value="grand-voile et foc", label="Voiles")
    TWS_ui = mo.ui.slider(4, 30, 1, value=12, label="TWS, vent réel à 10 m (nds)", show_value=True, debounce=True)
    TWA_ui = mo.ui.slider(30, 175, 1, value=45, label="TWA, angle du vent réel (degrés)", show_value=True, debounce=True)
    page_ui = mo.ui.tabs({p: "" for p in ("Bateau", "Voiles", "Fardage", "Appendices", "Coques", "Équilibre", "Résultats")})
    molette_ui = mo.ui.switch(value=True, label="Figures : la molette zoome ; glisser pour se déplacer, double-clic pour la vue entière")
    tables_ui = mo.ui.file(filetypes=[".csv", ".txt"], multiple=True, label="Importer des tables (.csv)")
    tables_actives = mo.ui.switch(label="Le VPP utilise ces tables à la place des formules")
    plan_ui = mo.ui.file(filetypes=[".dxf", ".stl"], multiple=True, label="Un plan (.dxf), ou un fichier par voile (.stl)")
    stl_coque_ui = mo.ui.file(filetypes=[".stl"], label="Coque seule (.stl)")
    stl_appendice_ui = mo.ui.file(filetypes=[".stl"], label="Appendice seul (.stl)")
    unite_ui = mo.ui.dropdown(["devinée", *hydrostatique.UNITES], value="devinée", label="Unité")
    avant_ui = mo.ui.dropdown(["deviné", *hydrostatique.AVANTS], value="deviné", label="L'avant est vers")
    place_ui = mo.ui.checkbox(label="Prendre aussi sa place : l'origine du fichier est au tableau arrière, dans l'axe, à la flottaison")
    return TWA_ui, TWS_ui, avant_ui, molette_ui, page_ui, place_ui, plan_ui, stl_appendice_ui, stl_coque_ui, tables_actives, tables_ui, unite_ui, voilure_ui


@app.cell(hide_code=True)
def _(fiche, fiches, mo):
    get_depart, set_depart = mo.state(fiche.lire(fiches["YD-41"]), allow_self_loops=True)      # fiche que les cases affichent au départ : chargée, ou changée par un bouton
    get_avant, set_avant = mo.state(None, allow_self_loops=True)                               # fiche d'avant le dernier chargement, pour y revenir
    get_message, set_message = mo.state(("", []), allow_self_loops=True)                       # (onglet, ce qu'y a donné le dernier bouton)
    get_ouvert, set_ouvert = mo.state(0, allow_self_loops=True)                                # numéro de l'appendice déplié ; -1 : aucun
    get_memoire, set_memoire = mo.state({})                                                    # derniers onglets et menus, retrouvés après un nouveau calcul
    return get_avant, get_depart, get_memoire, get_message, get_ouvert, set_avant, set_depart, set_memoire, set_message, set_ouvert


@app.cell(hide_code=True)
def _(affichage, get_depart):
    depart = get_depart()
    cases = affichage.cases(depart)                                        # créées une fois par chargement : elles gardent ce qu'on y tape
    return cases, depart


@app.cell(hide_code=True)
def _(DEG, NOEUD, TWA_ui, TWS_ui, cases, construire, depart, fiche, lire_csv, resoudre, tables_actives, tables_ui, voilure_ui):
    donnees = fiche.appliquer(depart, cases.value)                         # la fiche telle qu'elle est à l'écran
    manque = fiche.manques(donnees, voilure_ui.value)
    bateau, resultat, erreur, tables, refus = None, None, "", {}, []
    if not manque:
        try:
            bateau = construire(donnees, voilure_ui.value)
        except Exception as e:
            erreur = str(e)
    for _f in tables_ui.value:
        try:
            _entete, _colonnes = lire_csv(_f.contents.decode("utf-8-sig"))
            if tables_actives.value and bateau:
                bateau.importer(_entete, _colonnes)
            tables[_entete.get("element", "")] = _colonnes
        except Exception as e:
            refus.append(f"**{_f.name}** refusé. {e}")
    if bateau:
        try:
            resultat = resoudre(bateau, TWS_ui.value * NOEUD, TWA_ui.value * DEG)
        except (ArithmeticError, ValueError) as e:
            erreur = f"Une valeur rend le calcul impossible ({e}). Regarde les cases marquées « hors plage »."
    return bateau, donnees, erreur, manque, refus, resultat, tables


@app.cell(hide_code=True)
def _(donnees, page_ui, set_avant, set_depart, set_message):
    def dire(*textes):
        """Message en haut de la page, tant qu'on reste dans cet onglet."""
        set_message((page_ui.value, list(textes)))

    def changer(**feuilles):
        """Remplace des feuilles entières de la fiche, après un clic sur un bouton ou un menu."""
        dire()
        set_depart({**donnees, **feuilles})

    def charger(d, *textes):
        """Remplace toute la fiche ; « Revenir au bateau d'avant » rend celle-ci."""
        set_avant(donnees)
        dire(*textes)
        set_depart(d)

    def choisir(nom, composante, methode):
        """Change la méthode d'une composante."""
        changer(methodes={**donnees["methodes"], (nom, composante): methode})
    return changer, charger, choisir, dire


@app.cell(hide_code=True)
def _(DEG, NOEUD, TWA_ui, TWS_ui, affichage, bateau, donnees, erreur, fr, get_message, manque, mo, page_ui, refus, resultat, sorties, voilure_ui):
    _stat = lambda v, nom: mo.stat(v, label=nom, bordered=True)
    _corps = [mo.md(f"# {donnees['bateau']['nom'] or 'Mon bateau'}\nUn VPP cherche la vitesse à laquelle toutes les forces et tous les moments qui agissent sur le bateau s'annulent."),
              mo.hstack([voilure_ui, TWS_ui, TWA_ui], justify="start", gap=2, wrap=True)]
    if resultat:
        _e, _v = resultat.etat, resultat.efforts["voiles"][1]
        _corps += [mo.hstack([
            _stat(fr(_e.vitesse / NOEUD, 2), "vitesse (nds)"), _stat(fr(_v["AWS"] / NOEUD), "AWS (nds)"), _stat(fr(_v["AWA"]), "AWA (°)"),
            _stat(fr(_e.gite / DEG), "gîte (°)"), _stat(fr(_e.assiette / DEG), "assiette (°)"), _stat(fr(_e.derive / DEG), "dérive (°)"), _stat(fr(_e.barre / DEG), "barre (°)"), _stat(fr(_e.flat, 2), "flat"),
            _stat(fr(_e.redressement, 2), "redressement") if bateau.multicoque else _stat(fr(_e.ris, 2), "ris"),
        ], widths="equal", gap=0.5), mo.md("<small>TWS, TWA : vent réel ; AWS, AWA : vent apparent, vu par les voiles. assiette : positive si l'étrave monte. flat : 1, voiles creuses ; en dessous, voiles aplaties. "
              + ("redressement : part utilisée, 1 quand la coque au vent quitte l'eau." if bateau.multicoque else "ris : 1, pas de ris ; 0,8, voiles réduites à 80 % de leurs dimensions.") + "</small>")]
        if bateau.foils:
            _corps.append(mo.hstack([
                *([_stat("en vol" if _e.vol else "dans l'eau", f"altitude {fr(_e.altitude, 2)} m" if _e.vol else "le bateau est")] if bateau.vol else []), _stat(f"{fr(100 * sorties(bateau, resultat)['part du poids portée par les foils'], 0)} %", "du poids porté par les foils"),
                *[_stat(fr(getattr(_e, c) / DEG), f"calage {n} (°)") for c, n in (("calage_avant", "du foil avant"), ("calage_arriere", "du foil arrière")) if c in bateau.reglages]], justify="start", gap=0.5, wrap=True))
    else:
        _corps.append(affichage.reste_a_faire(manque, erreur))
    _onglet, _textes = get_message()
    mo.vstack([*_corps, *([mo.callout(mo.md("\n\n".join(_textes)), kind="success")] if _textes and _onglet == page_ui.value else []), *[mo.callout(mo.md(a), kind="warn") for a in [*refus, *(resultat.alertes if resultat else [])]]])
    return


@app.cell(hide_code=True)
def _(mo, molette_ui, page_ui):
    mo.hstack([page_ui, molette_ui], justify="space-between", align="center", wrap=True)
    return


@app.cell(hide_code=True)
def _(affichage, bateau, cases, changer, charger, dessins, dire, donnees, fiche, fiches, get_avant, mo, molette_ui, ordres_de_grandeur, page_ui, resultat, voilure_ui, vue_3d):
    mo.stop(page_ui.value != "Bateau")

    def _ouvrir(fichiers):
        if fichiers:
            try:
                charger(fiche.lire(fichiers[0].contents))
            except Exception as e:
                dire(f"**{fichiers[0].name}** refusé. {e}")

    boutons = {n: mo.ui.button(label=n, on_click=lambda _, n=n: charger(fiche.lire(fiches[n]))) for n in fiches}
    boutons["nouveau"] = mo.ui.button(label="＋ nouveau bateau, cases vides", kind="success", on_click=lambda _: charger(fiche.vierge()))
    fiche_ui = mo.ui.file(filetypes=[".xlsx"], label="Charger ta fiche (.xlsx)", on_change=_ouvrir)
    annuler = mo.ui.button(label="Revenir au bateau d'avant", disabled=get_avant() is None, on_click=lambda _: charger(get_avant()))
    ajouter_equipage = mo.ui.button(label="＋ équipage", kind="success", on_click=lambda _: changer(equipage=[*donnees["equipage"], fiche.ligne_vierge("equipage", nom=fiche.nom_libre("équipage", donnees["equipage"]))]))
    retirer_equipage = [mo.ui.button(label="✕", tooltip="retirer", on_click=lambda _, i=i: changer(equipage=[l for k, l in enumerate(donnees["equipage"]) if k != i])) for i in range(len(donnees["equipage"]))]
    _pose = dessins.pose(donnees, bateau, resultat)
    mo.vstack([
        mo.hstack([mo.md("**Partir de**"), *boutons.values()], justify="start", align="center", gap=0.6, wrap=True),
        mo.hstack([fiche_ui, mo.download(data=lambda: fiche.ecrire(donnees), filename=f"{donnees['bateau']['nom'] or 'mon bateau'}.xlsx", mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", label="Télécharger la fiche"), annuler], justify="start", align="center", gap=1, wrap=True),
        mo.md("<small>La page ne garde rien : télécharge ta fiche avant de la fermer. Chaque case y a sa plage habituelle et une colonne pour écrire d'où vient ta valeur.</small>"),
        affichage.formulaire("bateau", cases["bateau"], donnees),
        mo.md("### Ordres de grandeur\n" + ("" if ordres_de_grandeur(donnees, bateau, voilure_ui.value) else "Ils s'affichent dès que la longueur, la masse et les voiles sont données.")),
        affichage.ordres_de_grandeur(ordres_de_grandeur(donnees, bateau, voilure_ui.value)),
        mo.md("""### Place de chaque élément
Bateau droit : x vers l'avant depuis le tableau arrière, y vers sous le vent, z vers le haut depuis la flottaison. Origine d'un appendice : son bord d'attaque, là où il sort de la coque ; d'un élément de fardage : son centre.
Le cant est positif quand le bas part vers le vent, le rake quand le bas part vers l'avant, le calage quand le bord d'attaque part vers le vent. Un foil horizontal a donc un cant de 90°, et son origine est à son bout sous le vent : y = la moitié de son envergure s'il est dans l'axe. Les dimensions se changent dans l'onglet de chaque élément."""),
        affichage.places(cases, donnees),
        dessins.vue_de_dessus(donnees, voilure_ui.value, _pose).html(molette_ui.value),
        dessins.plan_du_bateau(donnees, voilure_ui.value, _pose).html(molette_ui.value),
        vue_3d(donnees, voilure_ui.value, _pose).html(molette_ui.value),
        mo.md("<small>Dessin à l'échelle, tiré des cases, à la gîte, à l'assiette, à la dérive et à la hauteur de l'équilibre. En bleu foncé : la partie sous l'eau ; en pointillé : la flottaison du bateau à plat. La fiche ne garde que trois contours de la coque : sa forme entre eux est approchée. En 3D, les voiles sont plates et dans l'axe : leur creux et leur réglage ne sont pas connus. Points bleus : origines des repères ; G : centre de gravité. Pont, roof, nacelle, cockpit et tige qui porte un safran sont indicatifs, sans effet sur le calcul.</small>"),
        mo.md("### Équipage\nSa masse est déjà comptée dans celle du bateau, dans l'axe. Donne ici sa place au rappel : le VPP choisit ensuite s'il y reste ou s'il rentre."),
        affichage.grille("equipage", cases["equipage"], donnees, retirer_equipage), ajouter_equipage,
    ], gap=1)
    return ajouter_equipage, annuler, boutons, fiche_ui, retirer_equipage


@app.cell(hide_code=True)
def _(avant_ui, hydrostatique, page_ui, stl_appendice_ui, stl_coque_ui, unite_ui):
    # relu seulement quand le fichier, l'unité ou le sens change
    fichier_3d, solide, erreur_3d, sens_3d = "", None, "", ("", "")
    _appendice = page_ui.value == "Appendices"
    _f = (stl_appendice_ui if _appendice else stl_coque_ui).value if page_ui.value in ("Appendices", "Coques") else ()
    if _f:
        try:
            _facettes, fichier_3d = hydrostatique.lire_stl(_f[0].contents), _f[0].name
            _unite, _avant = hydrostatique.deviner(_facettes, _appendice)
            sens_3d = _unite if unite_ui.value == "devinée" else unite_ui.value, _avant if avant_ui.value == "deviné" else avant_ui.value
            _facettes = hydrostatique.orienter(_facettes, *sens_3d)
            solide = _facettes if _appendice else hydrostatique.Coque3D(_facettes)
        except Exception as e:
            erreur_3d = f"**{_f[0].name}** refusé : {e}"
    return erreur_3d, fichier_3d, sens_3d, solide


@app.cell(hide_code=True)
def _(avant_ui, fr, mo, page_ui, plan_ui, plan_voilure, unite_ui):
    # relu seulement quand les fichiers, l'unité ou le sens changent ; les menus disent quel contour est quelle voile
    plan, erreur_plan, roles_ui = None, "", mo.ui.dictionary({})
    if page_ui.value == "Voiles" and plan_ui.value:
        try:
            plan = plan_voilure.lire([(f.name, f.contents) for f in plan_ui.value], unite_ui.value, avant_ui.value.replace("y", "x"))
            _choix = {"aucune": None, **{f"n° {k + 1}, {fr(v.aire)} m²": k for k, v in enumerate(plan.voiles)}}
            roles_ui = mo.ui.dictionary({r: mo.ui.dropdown(_choix, value=next(n for n, k in _choix.items() if k == plan.roles.get(r)), label=nom) for r, nom in plan_voilure.ROLES.items()})
        except Exception as e:
            erreur_plan = f"**{plan_ui.value[0].name}** refusé : {e}"
    return erreur_plan, plan, roles_ui


@app.cell(hide_code=True)
def _(affichage, bateau, donnees, get_memoire, get_ouvert, mo, page_ui, resultat, set_memoire):
    mo.stop(page_ui.value not in affichage.PHRASES)
    page = page_ui.value
    ouvert = get_ouvert() if -1 <= get_ouvert() < len(donnees["appendices"]) else len(donnees["appendices"]) - 1
    element = None                                                         # l'élément étudié ; None tant que le bateau est incomplet
    if resultat:
        element = {"Voiles": "voiles", "Fardage": "fardage", "Appendices": donnees["appendices"][ouvert]["nom"] if ouvert >= 0 else None, "Coques": bateau.coques[0][0].nom}[page]
    onglets = {t: (n, c) for n in [element, *(["stabilité"] if page == "Coques" and bateau and not bateau.multicoque else [])] if element and n for t, c in affichage.onglets(page, bateau.element(n)).items()}
    _dernier = get_memoire().get(page)
    onglet_ui = mo.ui.tabs({t: "" for t in onglets} or {"aucun": ""}, value=_dernier if _dernier in onglets else next(iter(onglets), "aucun"), on_change=lambda t: set_memoire(lambda m: {**m, page: t}))
    return element, onglet_ui, onglets, ouvert, page


@app.cell(hide_code=True)
def _(affichage, bateau, onglet_ui, onglets, page, resultat):
    essais, exemples_choisis = None, ()
    if onglet_ui.value in onglets:
        _nom, _composante = onglets[onglet_ui.value]
        _valeurs, exemples_choisis = affichage.valeurs_du_bateau(page, bateau.element(_nom), onglet_ui.value, _composante, resultat)
        essais = affichage.saisies(_composante, _valeurs)
    return essais, exemples_choisis


@app.cell(hide_code=True)
def _(DEG, affichage, bateau, changer, charger, choisir, dire, donnees, element, fiche, fichier_3d, fr, hydrostatique, mo, ouvert, page, place_ui, plan, plan_ui, plan_voilure, resultat, roles_ui, set_ouvert, solide):
    # menus des méthodes et boutons de la page
    menus = affichage.menus(bateau.element(element), lambda c, m: choisir("coques" if page == "Coques" else element, c, m)) if element else {}
    menu_stabilite = affichage.menus(bateau.element("stabilité"), lambda c, m: choisir("stabilité", c, m)) if element and page == "Coques" and not bateau.multicoque else {}
    titres, ajouts, retraits, mesurer = [], {}, {}, None

    def _ajouter(feuille, **valeurs):
        changer(**{feuille: [*donnees[feuille], fiche.ligne_vierge(feuille, **valeurs)]})

    def _retirer(feuille, i):
        _change = {feuille: [l for k, l in enumerate(donnees[feuille]) if k != i]}
        if feuille == "charges":                                           # les vagues ont une colonne par charge
            _change["vagues"] = {**donnees["vagues"], "R": [r for k, r in enumerate(donnees["vagues"]["R"]) if k != i]} if donnees["vagues"] and len(donnees["charges"]) > 1 else None
        changer(**_change)

    def _mesurer(_):
        _fichier = " et ".join(f.name for f in plan_ui.value) if page == "Voiles" else fichier_3d
        try:
            if page == "Voiles":
                _d, _notes = plan_voilure.remplir(donnees, plan, roles_ui.value, _fichier, place_ui.value)
            else:
                _d, _notes = hydrostatique.remplir_coque(donnees, solide, _fichier) if page == "Coques" else hydrostatique.remplir_appendice(donnees, ouvert, solide, _fichier, place_ui.value)
            charger(_d, *_notes)
        except Exception as e:
            dire(f"**{_fichier}** : {e}")

    _croix = lambda feuille: [mo.ui.button(label="✕", tooltip="retirer", on_click=lambda _, i=i: _retirer(feuille, i)) for i in range(len(donnees[feuille]))]
    if page == "Voiles":
        mesurer = mo.ui.button(label="Mesurer ces voiles et remplir les cases", kind="success", disabled=plan is None, on_click=_mesurer)
    elif page == "Fardage":
        ajouts = {n: mo.ui.button(label=f"＋ {n}", kind="success", on_click=lambda _, n=n: _ajouter("fardage", nom=fiche.nom_libre(n, donnees["fardage"]))) for n in fiche.PARTIES}
        retraits = {"fardage": _croix("fardage")}
    elif page == "Coques":
        _f = "charges" if donnees["bateau"]["type"] == "multicoque" else "stabilite"
        ajouts = {_f: mo.ui.button(label="＋ charge" if _f == "charges" else "＋ point de la courbe", kind="success", on_click=lambda _: _ajouter(_f), disabled=_f == "charges" and bool(donnees["vagues"]))}
        retraits = {_f: _croix(_f)}
        mesurer = mo.ui.button(label="Mesurer cette coque et remplir les cases", kind="success", disabled=solide is None or not donnees["bateau"]["masse"] or not donnees["bateau"]["type"], on_click=_mesurer)
    elif page == "Appendices":
        for _i, _a in enumerate(donnees["appendices"]):
            _nom, _bilan = _a["nom"] or "sans nom", ""
            if resultat:
                _d = resultat.efforts[_nom][1]
                _x, _e = bateau.element(_nom), resultat.etat
                _bilan = " : " + (f"portance {fr(_d['portance'], 0)} N, " if _x.porte else "") + f"traînée {_d['trainee']:.0f} N" + (f", calage choisi {fr(_x.calage_choisi(_e) / DEG)}°" if _x.reglage else "")
            titres.append(mo.ui.button(label=f"{'▾' if _i == ouvert else '▸'} **{_nom}**{_bilan}", full_width=True, on_click=lambda _, i=_i: set_ouvert(-1 if i == ouvert else i)))

        def _nouveau(role):
            set_ouvert(len(donnees["appendices"]))
            _ajouter("appendices", role=role, nom=fiche.nom_libre(role, donnees["appendices"]))

        ajouts = {r: mo.ui.button(label=f"＋ {r}", kind="success", on_click=lambda _, r=r: _nouveau(r)) for r in fiche.ROLES}
        if ouvert >= 0:
            retraits = {"appendices": mo.ui.button(label=f"Supprimer « {donnees['appendices'][ouvert]['nom'] or 'sans nom'} »", kind="danger", on_click=lambda _: (set_ouvert(-1), _retirer("appendices", ouvert)))}
            mesurer = mo.ui.button(label="Mesurer cet appendice et remplir les cases", kind="success", disabled=solide is None, on_click=_mesurer)
    return ajouts, menu_stabilite, menus, mesurer, retraits, titres


@app.cell(hide_code=True)
def _(affichage, ajouts, avant_ui, bateau, cases, dessins, donnees, element, erreur_3d, erreur_plan, essais, exemples, exemples_choisis, fiche, fichier_3d, hydrostatique, menu_stabilite, menus, mesurer, mo, molette_ui, onglet_ui, onglets, ouvert, page, place_ui, plan, plan_ui, plan_voilure, resultat, retraits, roles_ui, sens_3d, solide, stl_appendice_ui, stl_coque_ui, tables, tables_actives, tables_ui, titres, unite_ui, voilure_ui):
    def _formules():
        _nom, _c = onglets[onglet_ui.value]
        _x = bateau.element(_nom)
        _choisie = _x.choix.get(onglet_ui.value) if onglet_ui.value in _x.choix else _c.methodes[0] if _c.methodes else None
        return [mo.md("### Les formules, composante par composante\nPour chacune : d'où elle vient, comment on l'a obtenue, jusqu'où elle vaut. Les entrées sont celles du bateau, déjà remplies ; « exemple, à choisir » signale celles qu'il ne donne pas. Ces champs-ci sont des essais : les changer ne change pas le bateau."),
                onglet_ui, affichage.bloc_formules(_c, essais, _choisie, affichage.tables_comparables(_x, onglet_ui.value, tables, resultat), exemples_choisis)]

    def _efforts():
        """Ce que le VPP compte, la figure et les formules de l'élément étudié ; rien tant que le bateau est incomplet."""
        if not element:
            return []
        _x = bateau.element(element)
        if page == "Fardage":
            _tableau = [mo.md("### Ce que le VPP compte\nLe tableau de l'ORC : le coefficient Cd et la surface A de chaque élément, vent de face (AWA 0°) et de côté (AWA 90°). Entre les deux angles, l'ORC interpole."), affichage.fardage(_x, resultat, menus)]
        else:
            _colonnes = [(c.nom.replace("coque ", "") if bateau.multicoque else "effort", c) for c, _ in bateau.coques] if page == "Coques" else [("effort", _x)]
            _tableau = [mo.md("### Ce que le VPP compte\nChaque ligne est une part de l'effort. Le menu choisit sa méthode ; « non comptée » la retire du calcul."), affichage.composantes(_colonnes, resultat, menus)]
            if page == "Coques" and not bateau.multicoque:
                _tableau.append(affichage.composantes([("moment", bateau.element("stabilité"))], resultat, menu_stabilite))
        return [*_tableau, dessins.apercu(_x, bateau, resultat, tables).html(molette_ui.value), *_formules()]

    def _import_3d(fichier_ui, texte, *suite):
        _vue = [mo.callout(mo.md(erreur_3d), kind="danger")] if erreur_3d else []
        if solide is not None:
            _titre = f"{fichier_3d} : unité {sens_3d[0]}, avant vers {sens_3d[1]}"
            _vue = [dessins.silhouette(solide.silhouettes(0.0) if page == "Coques" else hydrostatique.contour_appendice(solide), _titre).html(False)]
        return mo.accordion({"Remplir les cases avec une 3D (.stl)": mo.vstack([mo.md(texte), mo.hstack([fichier_ui, unite_ui, avant_ui], justify="start", gap=1.5, wrap=True), *_vue, *suite, mesurer], gap=0.7)})

    def _import_voiles():
        _noms = {k: plan_voilure.ROLES[r] for r, k in roles_ui.value.items() if k is not None}
        _vue = [mo.callout(mo.md(erreur_plan), kind="danger")] if erreur_plan else []
        if plan:
            _vue = [dessins.contours_lus(plan.voiles, _noms, f"{', '.join(f.name for f in plan_ui.value)} : unité {plan.unite}, avant vers {plan.avant}").html(False), mo.hstack([mo.md("Quel contour est :"), roles_ui.hstack(gap=1.5, justify="start")], justify="start", align="center", wrap=True)]
        return mo.accordion({"Remplir les cases avec un plan de voilure (.dxf) ou des voiles en 3D (.stl)": mo.vstack([
            mo.md("**DXF** : le bateau vu de côté, chaque voile dessinée par un contour fermé. Le mât et la bôme sont écartés. **STL** : un fichier par voile ; les largeurs sont mesurées le long de la toile. "
                  "Le VPP reconnaît les voiles : vérifie sur le dessin, et corrige avec les menus. Un PDF ou une image ne se lit pas : redessine les contours dans ta CAO, puis exporte un DXF."),
            mo.hstack([plan_ui, unite_ui, avant_ui], justify="start", gap=1.5, wrap=True), *_vue, place_ui, mesurer], gap=0.7)})

    _formulaire = lambda f, **options: affichage.formulaire(f, cases[f], donnees, **options)
    if page == "Voiles":
        _groupes = {c.groupe for c in fiche.CHAMPS["voiles"].values()} - {fiche.FACULTATIFS[voilure_ui.value == "foc"]}      # le foc ou le spi, selon la voilure choisie
        _corps = [_import_voiles(), affichage.cote_a_cote(_formulaire("voiles", groupes=_groupes), dessins.dessin_voiles(donnees, voilure_ui.value).html(molette_ui.value)), affichage.voiles_dessinees(donnees, voilure_ui.value),
                  mo.md(f"<small>Le {'foc' if voilure_ui.value == 'spi' else 'spi'} se remplit en choisissant « grand-voile et {'foc' if voilure_ui.value == 'spi' else 'spi'} » en haut de la page.</small>"), *_efforts()]
    elif page == "Fardage":
        _aire = lambda k: lambda l: l["h"] * l[k] if None not in (l["h"], l[k]) else None
        _corps = [mo.md("Chaque élément est un rectangle vu de face et un autre vu de côté. Coque : franc-bord moyen, largeur (deux coques de face pour un catamaran), longueur ; centre à 0,66 × le franc-bord. Mât, câbles : hauteur, puis largeur ; câbles côte à côte."),
                  affichage.grille("fardage", cases["fardage"], donnees, retraits["fardage"], {"A de face (m²)": _aire("l_face"), "A de côté (m²)": _aire("l_cote")}),
                  mo.hstack([mo.md("Ajouter :"), *ajouts.values()], justify="start", align="center", gap=0.6, wrap=True), mo.md(f"<small>Cd habituels : {fiche.CHAMPS['fardage']['Cd_face'].origine}. Nacelle : 0,79 de face et 1,05 de côté (ORC Superyacht 2025, § 3.4.4). Souvent oubliés, à ajouter avec « autre » : poutre avant, filières et chandeliers, bossoirs, annexe, panneaux, antennes.</small>"), *_efforts()]
    elif page == "Appendices":
        _corps = [mo.hstack([mo.md("Ajouter un appendice :"), *ajouts.values()], justify="start", align="center", gap=0.6),
                  mo.md("<small>« Quille » et « dérive » suivent les mêmes formules : prends le mot qui va à ton bateau. Une quille à bulbe se fait en deux appendices : le voile, puis le bulbe, placé au bas du voile. Leur poids passe par la masse et la hauteur du centre de gravité.</small>")]
        for _i, _titre in enumerate(titres):
            _corps.append(_titre)
            if _i == ouvert:
                _l = donnees["appendices"][_i]
                _g = bateau.element(element).geometrie if element else {}
                _corps.append(mo.vstack([
                    *([mo.md("<small>Un foil horizontal est un appendice couché : cant de 90°, son haut au bout sous le vent. Sa portance, son calage et son CL0 sont comptés positifs vers le haut. Pour que le bateau vole : deux foils au calage réglable, l'un devant le centre de gravité, l'autre derrière, et une altitude de vol dans l'onglet Bateau.</small>")] if _l["role"] == "foil" else []),
                    affichage.cote_a_cote(affichage.formulaire("appendices", cases["appendices"][_i], donnees, ligne=_l), dessins.dessin_appendice(_l).html(molette_ui.value)),
                    *([mo.md(f"Surface {affichage.nombre(_g['S'])} m² ; AR = b² / S = {affichage.nombre(_g['AR'])} ; allongement effectif = {affichage.nombre(_l['k_miroir'])} × {affichage.nombre(_g['AR'])} = **{affichage.nombre(_g['AR_eff'])}**.")] if "AR" in _g else []),
                    *([] if _l["role"] == "embase" else [_import_3d(stl_appendice_ui, "Exporte l'appendice seul, coupé là où il entre dans la coque, l'axe z du fichier vers le haut. Le VPP mesure ses cordes, son envergure, sa flèche et son épaisseur. Un fichier STEP ne se lit pas encore : passe par un STL.", place_ui)]),
                    retraits["appendices"], *_efforts()], gap=1))
    else:
        _multi = donnees["bateau"]["type"] == "multicoque"
        _corps = [mo.md("Choisis d'abord le type de bateau dans l'onglet Bateau.")] if not donnees["bateau"]["type"] else [
            _import_3d(stl_coque_ui, "Exporte la surface extérieure de la coque seule, sans appendices : entière ou une moitié, l'axe z du fichier vers le haut. Le VPP trouve sa flottaison pour la masse du bateau, puis mesure tout le reste"
                       + (" et calcule ses vagues par la théorie de Michell." if _multi else ", courbe de redressement comprise.") + " Un fichier STEP ne se lit pas encore : passe par un STL."
                       + ("" if donnees["bateau"]["masse"] else "\n\n**Remplis d'abord la masse, dans l'onglet Bateau.**")),
            affichage.cote_a_cote(_formulaire("coques" if _multi else "coque"), (dessins.dessin_coques if _multi else dessins.dessin_coque)(donnees).html(molette_ui.value)),
            mo.md("### Coque selon la charge\nSes dimensions sous l'eau quand elle porte plus ou moins de poids ; le VPP interpole entre les lignes. Une seule ligne : la même forme pour toutes les charges." if _multi else
                  "### Courbe de redressement\nFacultative : sans elle, le VPP calcule le bras par la formule de Delft, avec la hauteur du centre de gravité."),
            affichage.grille("charges" if _multi else "stabilite", cases["charges" if _multi else "stabilite"], donnees, retraits["charges" if _multi else "stabilite"]), *ajouts.values(), *_efforts()]
    _exemple, _contenu = exemples[page]
    mo.vstack([
        mo.md(f"## {page}\n{affichage.PHRASES[page]}"), *_corps,
        *([] if element else [mo.md("<small>Les efforts, les figures et les formules s'affichent quand le bateau est complet.</small>")] if page != "Appendices" or ouvert >= 0 else []),
        mo.md("### Table d'un autre logiciel\nUn fichier CSV par élément ; sa première ligne dit lequel. La table est tracée en pointillé avec les formules, et remplace leur effort si tu actives l'interrupteur."),
        mo.hstack([tables_ui, mo.download(_contenu, filename=_exemple, label="Télécharger un exemple"), tables_actives], justify="start", gap=2, wrap=True),
        *([mo.md("Tables chargées : " + ", ".join(tables) + ".")] if tables else []),
    ], gap=1)
    return


@app.cell(hide_code=True)
def _(affichage, bateau, dessins, donnees, fr, mo, molette_ui, page_ui, resultat, voilure_ui, vue_3d):
    mo.stop(page_ui.value != "Équilibre" or resultat is None)
    _pose = dessins.pose(donnees, bateau, resultat)
    _colonnes = {"Fx (N)": "Fx", "Fy (N)": "Fy", "Fz (N)": "Fz", "Mx en O (N·m)": "Mx", "My en O (N·m)": "My", "Mz en O (N·m)": "Mz"}
    _lignes = [{"Élément": nom, **{c: fr(round(sum(getattr(t.en(), q) for t in ts)), 0) for c, q in _colonnes.items()}} for nom, (ts, _) in resultat.efforts.items()]
    _lignes.append({"Élément": "Somme", **{c: fr(round(getattr(resultat.total, q)), 0) for c, q in _colonnes.items()}})
    mo.vstack([
        mo.md("## Équilibre\nChaque élément donne une force et un moment. Le VPP les ramène au même point O et cherche la vitesse, la dérive, la gîte, l'assiette et la barre qui annulent leur somme."),
        dessins.bilan_vu_de_dessus(donnees, voilure_ui.value, bateau, resultat, _pose).html(molette_ui.value),
        *([dessins.plan_du_bateau(donnees, voilure_ui.value, _pose, dessins.forces_du_bateau(bateau, resultat)).html(molette_ui.value)] if bateau.foils else []),
        vue_3d(donnees, voilure_ui.value, _pose, dessins.forces_du_bateau(bateau, resultat)).html(molette_ui.value),
        mo.md("<small>Le bateau est dessiné à la gîte, à l'assiette, à la dérive et à la hauteur trouvées. En bleu foncé : la partie sous l'eau ; en pointillé : la flottaison du bateau à plat. Forme approchée, tirée des trois contours de la coque. En 3D, les voiles sont plates et dans l'axe : leur creux et leur réglage ne sont pas connus.</small>"),
        affichage.tableau(_lignes),
        mo.md("""
**Axes de la route** : x vers l'avant le long de la vitesse, y horizontal vers sous le vent, z vers le haut. **O** : au tableau arrière, dans l'axe, à la flottaison.
Mx négatif fait gîter ; My positif enfonce l'étrave ; Mz positif fait abattre.
"""),
        mo.md("" if bateau.tangage or resultat.etat.vol else "My n'est pas annulé : le rappel en assiette n'est pas compté, donc l'assiette reste nulle."),
        mo.md("""
**Six équations, six réponses** : Fx donne la vitesse, Fy la dérive, Fz ce que portent les coques, Mx la gîte (la puissance pour un multicoque), My l'assiette, Mz la barre.
Le couple de redressement tourne autour du bateau, dont le cap fait l'angle de dérive avec la route : il a donc aussi une petite part en My.
""" + ("" if not bateau.reglages else """
**En vol**, les coques ne portent plus rien : Fz donne le calage du foil avant, My celui du foil arrière. L'altitude et l'assiette sont celles de l'onglet Bateau ; en vrai, un palpeur ou l'équipage les tient.
""" + ("" if not bateau.multicoque else """La gîte aussi est celle de l'onglet Bateau : Mx donne l'écart de calage entre les foils sous le vent et au vent.
""" if bateau.lateral else """La gîte aussi est celle de l'onglet Bateau : sans foil au vent, ce sont les voiles qui s'aplatissent jusqu'à ce que Mx soit nul, comme dans l'ORC.
""") if resultat.etat.vol else """
**Coque dans l'eau**, le VPP prend les calages de foil qui donnent la plus grande vitesse, dans la plage donnée avec chaque foil.
""")),
        *([affichage.decollage(bateau, resultat)] if bateau.vol else []),
        mo.md("### Ce qui est compté, et ce qui ne l'est pas\nUne méthode se change dans l'onglet de son élément."),
        affichage.bilan_des_composantes(bateau, resultat),
        mo.md("""
Aucune formule de cette page ne compte : l'effet d'une coque sur l'autre, l'hélice, ce qui change avec le temps (virements, rafales, surf), le décrochage au-delà de 12° d'incidence ; pour un foil, l'air aspiré depuis la surface, la cavitation et le sillage du foil avant sur l'arrière.
L'assiette change l'incidence et la place des appendices et des voiles, pas la résistance des coques, calculée à plat. À grande vitesse, la vague du bateau lève aussi son étrave : ce moment n'est pas compté, donc l'assiette affichée est trop piquée ; une table importée peut le donner (colonne My_Nm).
La force des voiles est placée à leur centre géométrique ; sa vraie place est mal connue, et l'angle de barre en dépend.
Pour un monocoque, une autre formule publiée (Delft, d'après Fossati, éq. 7.10) donne 1,6 fois plus de force latérale au même angle, et un essai en bassin (voilier de 50 pieds, Dewavrin et Souppez 2018) 1,6 à 1,8 fois plus : la dérive affichée peut être 1 à 3° trop grande ; la vitesse n'en dépend presque pas.
"""),
        mo.md("### Toutes les formules, avec leurs valeurs"),
        affichage.calculs_du_vpp(resultat),
    ])
    return


@app.cell(hide_code=True)
def _(bateau, get_memoire, mo, page_ui, resultat, set_memoire, sorties):
    mo.stop(page_ui.value != "Résultats" or resultat is None)
    _noms, _choix = list(sorties(bateau, resultat)), get_memoire().get("sorties", ["vitesse (nds)", "gîte (degrés)", "angle de barre (degrés)", "résistance totale de l'eau (N)"])
    _retenir = lambda k: lambda v: set_memoire(lambda m: {**m, "sorties": [v if i == k else x for i, x in enumerate(m.get("sorties", _choix))]})
    sorties_ui = mo.ui.array([mo.ui.dropdown(_noms, value=n if n in _noms else _noms[i], searchable=True, full_width=True, on_change=_retenir(i)) for i, n in enumerate(_choix)])
    vents_ui = mo.ui.multiselect({f"{v} nds": v for v in range(4, 31, 2)}, value=get_memoire().get("vents", ["8 nds", "12 nds", "16 nds", "20 nds"]), label="TWS", on_change=lambda v: set_memoire(lambda m: {**m, "vents": [f"{x} nds" for x in v]}))
    return sorties_ui, vents_ui


@app.cell(hide_code=True)
def _(DEG, NOEUD, bateau, mo, page_ui, resoudre, sorties, vents_ui):
    mo.stop(page_ui.value != "Résultats")
    if not hasattr(bateau, "points"):
        bateau.points = {}                                                 # gardés avec le bateau : seuls les vents ajoutés sont calculés
    _angles = (35, 40, 45, 50, *range(60, 171, 10))
    _a_faire = [(v, a) for v in sorted(vents_ui.value) for a in _angles if (v, a) not in bateau.points]
    _depart = None
    for _v, _a in mo.status.progress_bar(_a_faire, title="Calcul des équilibres", remove_on_exit=True) if _a_faire else ():
        _r = resoudre(bateau, _v * NOEUD, _a * DEG, depart=_depart if _a > _angles[0] else None)
        _depart = _r.etat if _r.converge else None
        bateau.points[_v, _a] = sorties(bateau, _r) if _r.converge else None
    points = {k: s for k, s in sorted(bateau.points.items()) if s and k[0] in vents_ui.value}
    return (points,)


@app.cell(hide_code=True)
def _(bateau, dessins, mo, molette_ui, points, sorties_ui, vents_ui):
    _noms = list(dict.fromkeys(n for s in points.values() for n in s))
    _csv = "TWS_nds ; TWA_deg ; " + " ; ".join(n.replace(" ; ", ", ") for n in _noms) + "\n" + "\n".join(f"{v} ; {a} ; " + " ; ".join(f"{s.get(n, float('nan')):.5g}" for n in _noms) for (v, a), s in points.items())
    _case = lambda k: mo.vstack([sorties_ui[k], dessins.resultats(points, sorties_ui.value[k]).html(molette_ui.value)], gap=0.3)
    mo.vstack([
        mo.md("## Résultats\nQuatre figures selon le TWA, une courbe par TWS, puis la polaire de vitesse. Au-dessus de chaque figure, un menu donne toutes les sorties du VPP. Un point où le VPP ne trouve pas d'équilibre n'est pas tracé."),
        mo.hstack([vents_ui, mo.download(_csv.encode("utf-8-sig"), filename=f"resultats {bateau.nom}.csv", label="Télécharger toutes les sorties (.csv)")], justify="start", align="center", gap=2, wrap=True),
        mo.hstack([_case(0), _case(1)], widths="equal", gap=1.5), mo.hstack([_case(2), _case(3)], widths="equal", gap=1.5),
        dessins.polaire(points).html(molette_ui.value),
        mo.md("<small>Face au vent en haut, vent arrière en bas ; la distance au centre est la vitesse. Losanges : meilleur gain au vent et sous le vent (VMG) parmi les angles calculés, tous les 5 à 10°.</small>"),
    ] if points else [mo.md("## Résultats\nChoisis au moins un TWS."), vents_ui], gap=1)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""<small>VPP de cours. « S1 », « S2 » et « S3 », dans les sources, sont des séances du cours. Chaque formule donne sa source, sa façon d'être obtenue et ses limites. Source des coefficients de l'ORC : Offshore Racing Congress (orc.org), qui en reste propriétaire. [Code et mode d'emploi](https://github.com/Avittet/VPP), sous licence GPL-3.0.</small>""")
    return


if __name__ == "__main__":
    app.run()
