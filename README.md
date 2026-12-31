# VPP de cours

Une page web où l'on choisit un bateau et un vent, et où l'on voit comment les forces s'équilibrent. Monocoques, catamarans et bateaux à foils. Tout le calcul se fait sur ton ordinateur : aucun fichier n'est envoyé.

**La page : https://avittet.github.io/VPP/**

« S1 », « S2 » et « S3 », dans les sources des formules, sont des séances du cours.

## Copier le VPP et le modifier

1. En haut de cette page GitHub, **Fork** : tu as ta copie.
2. Dans ta copie, **Settings**, **Pages**, puis **Source : GitHub Actions**.
3. Onglet **Actions** : accepte les « workflows », choisis « Page et contrôles », puis **Run workflow**. Ta page est en ligne après une à deux minutes, à l'adresse que GitHub affiche.
4. Change un fichier, une formule de `vpp/` par exemple : la page se refait toute seule. Une croix rouge devant « contrôles » dit qu'un résultat vérifié a changé, exprès ou non ; la page est publiée quand même.

Ta copie garde la même licence, la [GPL-3.0](LICENSE). Les coefficients de l'ORC, eux, restent à l'ORC : lis [LICENCES-TIERS.md](LICENCES-TIERS.md) avant de publier ta copie.

## Ouvrir la page sur son ordinateur

Sous Windows, avec [`uv`](https://docs.astral.sh/uv/) installé : double-cliquer sur `Ouvrir le VPP.bat`. Au premier lancement, Python et les bibliothèques se chargent tout seuls, dans un environnement à part. Ailleurs, ou dans un terminal ouvert dans ce dossier :

```
uvx marimo@0.26.1 run --sandbox app.py
```

Pour ajouter ses propres bateaux au menu « Partir de » sans les mettre dans ce dossier : la variable d'environnement `VPP_FICHES`, le chemin d'un dossier de fiches Excel.

Pour en faire une page qui tourne sans Python, à servir par un site web :

```
uvx marimo@0.26.1 export html-wasm app.py -o site --mode run --no-sandbox
```

La version de marimo est fixée : les figures interactives s'appuient sur un composant interne de cette version.

## Les onglets

| Onglet | Ce qu'on y fait |
|---|---|
| Bateau | nom, type, masse, place de chaque élément ; vues de dessus, de côté et de l'avant ; nouveau bateau, fiche à charger ou à télécharger |
| Voiles, Fardage, Appendices, Coques | les dimensions, à remplir dans des cases, avec un dessin qui suit ; chaque part de l'effort, avec un menu pour changer sa méthode ; puis toutes les formules |
| Équilibre | le bateau à l'attitude trouvée, avec ses forces et sa partie sous l'eau ; les six équations : forces et moments de chaque élément, et la liste de tout ce qui est compté ou non |
| Résultats | quatre figures selon le TWA, une courbe par TWS ; un menu donne toutes les sorties ; polaire de vitesse ; tout se télécharge en CSV |

## Construire un bateau

« Nouveau bateau, cases vides » ouvre une page blanche. Rien n'est prérempli : chaque case se remplit en se demandant ce qu'elle vaut pour ce bateau. À côté, la page donne :

- **la valeur habituelle** et son origine (série de Delft, ORC, Faltinsen, Fossati, bateaux réels). Une valeur en dehors est marquée « hors plage », jamais refusée ; sans plage sourcée, la case ne propose rien ;
- **ce que fait le VPP d'une case vide**, quand elle n'est pas obligatoire ;
- **le dessin**, qui se construit à chaque valeur validée (Tab ou Entrée) : plan de voilure, appendice et sa coupe, carène.

**Bateau à foils.** Un foil est un appendice comme un autre : bouton « ＋ foil », place, dimensions, profil. Couché à l'horizontale, il a un cant de 90° et son « haut » est à son bout sous le vent : y = la moitié de son envergure s'il est dans l'axe. Un foil en T se décrit en deux lignes, le mât (rôle dérive ou safran) et l'aile (rôle foil).

- **Calage réglable** : deux cases donnent la plage dans laquelle l'équipage le règle. Vides, le calage est fixe.
- **Voler** : il faut une altitude de vol (onglet Bateau), la hauteur du centre de gravité, et deux foils réglables, l'un devant le centre de gravité, l'autre derrière. Sans altitude, le bateau reste dans l'eau et ses foils le soulagent.
- **Exemple** : le Moth, dans « Partir de ».

En haut de la page, une liste dit ce qu'il reste à remplir ; la vitesse apparaît quand elle est vide. L'onglet Bateau compare aussi le bateau à des ordres de grandeur : légèreté, puissance, Archimède, avance du centre de voilure sur le centre de dérive.

La page ne garde rien : télécharger la fiche avant de la fermer.

**Avec une 3D.** Dans Coques et Appendices, un fichier STL remplit les cases.

- Coque : surface extérieure seule, sans appendices, entière ou une moitié, axe z vers le haut. Le VPP trouve la flottaison pour la masse du bateau, sans assiette, puis mesure tout : volume, surfaces, centres, coefficients, courbe de redressement. Pour un catamaran, il le fait pour huit charges et calcule les vagues par la théorie de Michell.
- Appendice : coupé là où il sort de la coque. Le VPP mesure ses cordes, son envergure, sa flèche et son épaisseur.
- Il prévient si le fichier a un trou, une peau intérieure ou des facettes à l'envers. Un fichier STEP ne se lit pas : passer par un STL.

**Avec un plan de voilure.** Dans Voiles, un fichier remplit P, E, les largeurs, I, J, LP, la quête et les surfaces.

- DXF : le bateau vu de côté, chaque voile dessinée par un contour fermé : polyligne, courbe, ou lignes et arcs mis bout à bout. Le mât, la bôme, la coque et le cadre du plan sont écartés d'après leur forme.
- STL : un fichier par voile. Les largeurs sont mesurées le long de la toile, creux compris.
- Le VPP devine l'unité, le sens de l'avant et le rôle de chaque voile ; un dessin permet de vérifier, et des menus de corriger. Un PDF ou une image ne se lit pas : redessiner les contours, puis exporter un DXF.

**Quille à bulbe.** Deux appendices : la quille, puis le bulbe, placé à son bas. « Quille » et « dérive » suivent les mêmes formules.

**Vent.** TWS et TWA : vitesse et angle du vent réel, à 10 m, angle compté depuis la route. AWS et AWA : vitesse et angle du vent apparent, vu par les voiles, angle compté depuis l'axe du bateau.

**Allongement.** AR = envergure² / surface. Il est calculé, puis multiplié par l'effet miroir : 2 si la coque ferme le haut de l'appendice, 1 si le haut est libre.

**Vues du bateau.** Dès qu'un équilibre existe, le bateau est dessiné à sa gîte, à son assiette, à sa dérive et à sa hauteur. En bleu foncé, la partie sous l'eau de chaque coque ; en pointillé, la flottaison du bateau à plat. La fiche ne garde que trois contours de la coque : entre eux, sa forme est supposée. Une vue en 3D, à faire tourner à la souris, montre le tout avec la surface de l'eau et les forces ; les voiles y sont plates et dans l'axe.

Toutes les vues suivent le repère de S2 : x vers l'avant, y vers sous le vent, z vers le haut, bateau amures à tribord. Vu de dessus, sous le vent est donc en haut et le vent vient du bas ; vu de l'avant, sous le vent est à droite.

Sur les figures : la molette zoome, glisser déplace, double-clic revient à la vue entière, et la valeur s'affiche au passage de la souris.

## Les méthodes, par type

Pour chacune, la page donne la source, la façon dont elle a été obtenue, ses limites avec la valeur du bateau, et le calcul ligne par ligne. En gras : comptée par défaut.

| Type | Méthodes |
|---|---|
| Voiles, portance et traînées | **coefficients de l'ORC**, vrillage ; profil mince et ligne portante pour comparer |
| Voiles, traînée induite | hauteur effective de l'ORC (**monocoque**, et **tous sous spi**) ; la même, **plafonnée par la théorie** (**multicoque**) : reflet des voiles dans la surface de l'eau, hauteur du centre de voilure, coques et nacelle fermées ; air libre sous les voiles, au choix, pour le cas le plus défavorable |
| Fardage | **table 5.11 de l'ORC**, élément par élément ; cylindre selon Reynolds pour comparer |
| Frottement | **ITTC 1957** (coques), **ORC** (appendices), Hughes 1954, Faltinsen éq. 2.61 et éq. 2.66 |
| Rugosité | White, d'après Faltinsen éq. 2.79 ; comptée dès que sa case est remplie, pour la coque et pour chaque appendice |
| Forme | facteur de forme k (**multicoques** ; déjà contenue dans la série de Delft pour un monocoque), épaisseur du profil (**ORC**, Hoerner) |
| Vagues | **série de Delft** (monocoque), **Michell sur les vraies formes** (multicoque avec une 3D), Michell sur une coque de Wigley |
| Gîte | **série de Delft** |
| Culot | Hoerner, par l'ORC (**multicoque**) |
| Vagues de mer | résistance ajoutée de l'ORC ; non comptée par défaut. Pour un multicoque, chaque coque compte comme une coque seule, hors des proportions prévues par l'ORC |
| Effet de l'assiette sur la résistance | multicoque : vagues de Michell et tableau de la coque inclinée ; compté dès que ses cases sont remplies, une 3D le fait |
| Coque planante | Savitsky ; non comptée par défaut, remplace toutes les autres résistances de la coque |
| Portance des appendices | **Whicker-Fehlner** (monocoque), **ligne portante** (multicoque), aile très courte ; effets de la coque, de la gîte et du sillage de la quille |
| Traînée induite | **tirant d'eau effectif de Keuning** (monocoque), **ligne portante** (multicoque) |
| Jonction d'un appendice avec la coque | Hoerner, deux ailes qui se croisent ; non comptée par défaut, car c'est un ordre de grandeur |
| Embase et hélice | ORC, repliable ou fixe ; bouton « ＋ embase » |
| Foil | **ligne portante**, avec la **surface de l'eau** (Faltinsen éq. 6.144 et 6.151 : moins de portance, plus de traînée induite) ; **gerbe** d'un mât qui perce la surface, mesurée sur des Moth ; vagues du foil, non comptées par défaut |
| Coque soulagée | **ses sections rétrécissent** quand un foil porte une part du poids (monocoque) ; tableau des charges (multicoque) |
| Lacet | **Keuning et Vermeulen**, formule du cours |
| Assiette | **rappel par la flottaison** : inertie mesurée sur la 3D, ou estimée ; « non comptée » : assiette nulle, comme dans S2 |
| Redressement | **courbe donnée ou tirée d'une 3D**, méthode de Delft avec la hauteur du centre de gravité ; catamaran : coque au vent à fleur d'eau |

## Les six équations

Chaque effort est calculé dans le repère de son élément, tourné dans le repère route, puis son moment est transporté au point O (tableau arrière, dans l'axe, à la flottaison) : M_O = M_P + OP ∧ F. Tout s'additionne en O ; un seul fichier, `vpp/reperes.py`, fait ces changements.

| Équation | Inconnue | Ce qui répond |
|---|---|---|
| ΣFx = 0 | vitesse | la résistance augmente avec la vitesse |
| ΣFy = 0 | angle de dérive | la quille ou la dérive porte |
| ΣFz = 0 | poids porté par les coques | les coques s'enfoncent moins si un foil soulève le bateau |
| ΣMx = 0 | gîte, ou part du redressement pour un multicoque | le poids redresse |
| ΣMy = 0 | assiette | l'étrave monte, la poussée recule |
| ΣMz = 0 | angle de barre | le safran porte |

Le VPP choisit en plus le flat, le ris et le rappel qui donnent la plus grande vitesse. L'assiette agit sur l'incidence et la place des appendices et des voiles. Elle change la résistance des coques d'un multicoque si les cases « par degré d'étrave enfoncée » sont remplies, jamais celle d'un monocoque. En effet, dans les essais de Delft, les maquettes étaient libres de tanguer, et celles tirées à 20° de gîte recevaient en plus l'assiette que donne la poussée des voiles (Fossati, p. 23 et 24) : l'ajouter ici la compterait deux fois. Bateau droit, au portant, ce supplément n'est pas compté. Au-dessus d'un nombre de Froude d'environ 0,4, la vague du bateau lève l'étrave : ce moment n'est pas compté, donc l'assiette affichée est trop piquée à grande vitesse. S'il est connu, une table peut le donner.

**Bateau à foils réglables.** Coque dans l'eau, le VPP prend les calages qui donnent la plus grande vitesse, comme il choisit le flat. Le CL d'un foil est limité à 0,9 (ORC) et la coque garde au moins un poids nul à porter. En vol, les coques ne comptent plus, et deux équations changent d'inconnue :

| En vol | Inconnue | Ce qui est choisi |
|---|---|---|
| ΣFz = 0 | calage du foil avant | l'altitude, dans l'onglet Bateau |
| ΣMy = 0 | calage du foil arrière | l'assiette, dans l'onglet Bateau |
| ΣMx = 0, monocoque | gîte, souvent au vent | |
| ΣMx = 0, multicoque | écart de calage entre les foils sous le vent et au vent ; sans foil au vent, le flat, comme dans l'ORC | la gîte, dans l'onglet Bateau |

**Décollage.** Règle de l'ORC (2026, § 3.5.3) : un bateau vole dans un vent donné s'il peut atteindre, coque dans l'eau et à au moins un angle du vent, la vitesse où ses foils portent tout le poids avec un CL de 0,9. Il garde ensuite son vol en changeant de cap, tant qu'un équilibre existe. La page écrit cette vitesse et la poussée qui reste, ou qui manque.

## Comment c'est fait

Une formule n'est écrite qu'une fois, dans un objet `Methode` : ses entrées avec leurs unités, ses lignes de calcul, sa source, son origine, ses limites. Ce texte est à la fois ce que le VPP exécute et ce que la page affiche. Chaque élément du bateau est une liste de composantes ; `element.choix` dit quelle méthode calcule chacune, ou aucune.

| Fichier | Rôle |
|---|---|
| `app.py` | la page |
| `vpp/methode.py`, `ecriture.py`, `sources.py` | une formule : calcul, limites, écriture mathématique ; références complètes |
| `vpp/vent.py`, `voiles.py`, `fardage.py` | efforts du vent |
| `vpp/frottement.py`, `appendices.py`, `coques.py` | efforts de l'eau, stabilité, équipage |
| `vpp/reperes.py` | repères (route, bateau, élément), angles, transport des moments |
| `vpp/equilibre.py` | somme des efforts, recherche de l'équilibre, liste des sorties |
| `vpp/fiche.py` | toutes les cases d'un bateau : nom, unité, plage habituelle et son origine ; ce qui manque ; lecture et écriture du classeur Excel |
| `vpp/bateau.py` | de la fiche au bateau prêt à calculer ; ordres de grandeur |
| `vpp/hydrostatique.py` | lecture des STL, flottaison, dimensions d'une coque ou d'un appendice |
| `vpp/plan_voilure.py` | lecture d'un plan de voilure, DXF ou STL |
| `vpp/tables.py` | lecture des tables CSV |
| `vpp/affichage.py`, `dessins.py` | tableaux, formules et figures de la page |
| `vpp/attitude.py`, `vue_3d.py` | le bateau dessiné à son attitude : coque entre ses trois contours, niveau de l'eau, partie immergée ; sa vue en 3D ; sans effet sur le calcul |
| `public/` | bateaux livrés et tables d'exemple |
| `tests/` | contrôles ; dans `tests/outils/`, `creer_fiches.py` refait les bateaux livrés et `ligne_portante.py` les courbes de la traînée induite |
| `.github/workflows/page.yml` | à chaque changement, GitHub refait la page et rejoue les contrôles |

## La fiche d'un bateau

Un classeur Excel, une feuille par sujet : bateau, voiles, fardage, coque ou coques, charges, vagues, stabilite, appendices, equipage, methodes, dessin. Dans chaque ligne, une colonne attend la source de la valeur. Le code entre crochets d'un titre, `[Lwl]` par exemple, est ce que le VPP reconnaît : ne pas l'effacer.

Axes, bateau droit : x vers l'avant depuis le tableau arrière, y vers sous le vent, z vers le haut depuis la flottaison. La gîte et la dérive s'ajoutent ensuite.

- **Origine d'un appendice** : son bord d'attaque, là où il sort de la coque. **cant** : positif quand le bas part vers le vent ; 90° donne un foil horizontal. **rake** : positif quand le bas part vers l'avant. **calage** : positif quand le bord d'attaque part vers le vent, autour de l'axe de l'appendice.
- **Voiles** : P, E et les largeurs, I, J et LP ; pour un spi, son type : asymétrique, amuré dans l'axe, ou symétrique, sur tangon. Le VPP dessine les contours et y mesure la surface, le centre et les proportions qui donnent la hauteur effective. Le creux et l'incidence ne sont pas demandés : les coefficients de l'ORC valent pour des voiles bien réglées.
- **Fardage** : pour chaque élément, une hauteur, une largeur vue de face, une longueur vue de côté et deux coefficients, comme dans la table de l'ORC.
- **Centre de gravité** : sa hauteur au-dessus de l'eau, et son x depuis le tableau arrière, qui donne l'assiette à l'arrêt ; sans x, il est au-dessus du centre de carène. Une courbe de redressement tirée d'une 3D est tracée pour un centre de gravité à la flottaison ; le VPP la corrige.
- **Équipage** : sa masse est déjà dans celle du bateau ; seule sa place au rappel est donnée.
- **Méthodes** : celles choisies dans les menus sont gardées avec la fiche.

## Importer une table

Un fichier CSV par élément. La première ligne dit lequel ; séparateur `;` (virgule décimale acceptée) ou `,`. Chaque page de modèle donne un exemple à télécharger.

| Élément (`element =`) | Colonnes | Dans la première ligne |
|---|---|---|
| `voiles` | `AWA_deg ; CL ; CD` | |
| `fardage` | `AWA_deg ; CdA_m2` ; en plus, si on la connaît, `ClA_m2` | `x_m`, `z_m` : point où la force s'applique |
| nom d'un appendice, par exemple `quille` | `incidence_deg ; CL ; CD ; x_cp_m ; s_cp_m` | `surface_ref_m2` ; `miroir` et `visqueux` à `oui` ou `non` |
| `coque` | `vitesse_nds ; R_vagues_N`, ou `My_Nm`, ou les deux | multicoque : `charge_kg`, le poids porté par la coque |

`ClA_m2` : la force perpendiculaire au vent divisée par la pression dynamique, positive vers l'avant et sous le vent. Entre 20 et 60° d'AWA, coques et nacelle portent comme une aile ; les coefficients de l'ORC n'en tiennent pas compte et freinent alors trop un catamaran. `My_Nm` : le moment d'assiette que donne la vague du bateau, positif s'il enfonce l'étrave.

Le CD d'un appendice contient sa traînée de profil et sa traînée induite. `x_cp_m` et `s_cp_m` placent son centre de poussée derrière et sous l'origine. Hors des valeurs de la table, le VPP garde la dernière et affiche une alerte.

## Ce que valent les résultats

Méthodes par défaut. Aucun réglage n'a été ajusté pour s'approcher de ces références. Les vitesses des certificats ORC (source : Offshore Racing Congress, orc.org) et les mesures en bassin recopiées d'articles ne sont pas dans ce dépôt : seuls les écarts obtenus sont donnés.

| Contrôle | Accord obtenu |
|---|---|
| Laser, vitesses mesurées au près | 5 % dans 12 nds de vent, 8 % dans 9 nds ; au portant, 8 à 36 % trop lent (pas de surf) |
| J/80, 56 vitesses de l'ORC | de −6 à +3 % ; de −3 à +1 % dans 12 nds |
| First 36, 56 vitesses de l'ORC | de −3 à +7 % ; de +1 à +3 % dans 12 nds |
| YD-41, polaire fournie avec Python-VPP, au près | de −5 à −1 % de 10 à 20 nds de vent ; jusqu'à 15 % trop lent sous 6 nds |
| Résistance de vagues de Delft, contre un tableur ; de Michell, contre un autre script | identique ; 1 % |
| Frottement, tableau 2.1 de Faltinsen | identique ; l'éq. 2.61 intégrée passe 7 à 8 % sous la valeur qu'il donne comme exacte |
| Rugosité, tableau 2.3 de Faltinsen (plaque rugueuse de Schlichting) | frottement de 4 à 5 % trop faible |
| Plafond de la hauteur effective des voiles, contre deux solutions exactes : voiles posées sur l'eau, voiles au-dessus d'un vide | 0,01 % |
| Savitsky, exemple de Faltinsen et essai en bassin de Shoemaker | 1 % ; 7 % |
| Foils de Moth en bassin (Beaver et Zseleczky 2009), trois foils en T à 12 nds | traînée à la même portance : −3 à 0 % en moyenne par foil, de −15 à +8 % selon le point ; pente de portance : −1, −1 et +10 % |
| Les mêmes à 6 pouces de profondeur au lieu de 18 | portance : de −3 à +4 % ; traînée : 0 et +10 % pour les foils avant, +11 et +26 % pour les safrans |
| Mâts de foil seuls, de 6 à 18 nds | −4, +4 et +18 % selon le mât |
| Coque de Moth, de 25 à 100 % du poids, au-dessus de 4 nds | −6 % en moyenne, de −17 à +1 % ; son facteur de forme, 0,20, est calé sur ces mesures |
| Foil d'appoint horizontal d'un voilier de 50 pieds (DSS, Dewavrin et Souppez 2018) | ce que le foil change à la traînée : à 500 N près sur 4 500 à 18 000 N ; coque en partie supposée |
| Moth en navigation (repères des mêmes auteurs) | décolle à partir de 7,0 nds de vent (eux : environ 8) ; 12,9 nds dans 12 nds de vent à 48° (eux : 12) |
| Équilibre en vol refait sans le module des repères | 0,02 % du poids × 1 m |
| Catamaran volant inventé, foils sous le vent ou des deux côtés | les six sommes sont nulles ; pas de référence publiée pour ses vitesses |
| Assiette : coque de Wigley vraiment inclinée de 1° en 3D ; six équations refaites sans le module des repères, trois bateaux | 2 % ; 0,2 % du poids × 1 m |
| Coque lue en 3D : Wigley (formules exactes) ; Sysser 1 de Delft (calcul exact du cours) | 0,3 % ; surface de flottaison identique, bras de redressement à 1 % |
| Vue en 3D contre les vues de dessus, de côté et de l'avant, quatre bateaux ; coque dessinée contre une 3D gîtée jusqu'à 30° | 1 % de la longueur ; 2 cm |
| Plan de voilure : les voiles des bateaux livrés, dessinées en DXF puis relues ; voiles creuses en STL | 1 cm ; 1 % |

**Les autres bateaux de la base.** Leur forme de coque, leur quille et leur fardage ne sont pas publiés : ils sont estimés par une seule règle, sans réglage par bateau. L'écart mêle donc celui du VPP et celui de l'estimation ; pour le J/80, l'estimation seule ajoute 5 % ; pour le First 36, moins de 1 %.

| Bateau | Vitesses | Points | Écart moyen | De | À |
|---|---|---|---|---|---|
| J/80, estimé | ORC | 62 | +3 % | −6 % | +14 % |
| First 36, estimé ; en équipage, en double | ORC | 126 | +1 % ; +2 % | −4 % | +8 % |
| Figaro 3, sans ses foils | ORC | 63 | −2 % | −11 % | +1 % |
| Hallberg-Rassy 372 | architecte | 77 | +2 % | −12 % | +14 % |
| Hanse 315 | ORC | 70 | +3 % | −2 % | +8 % |
| TP52 | ORC | 63 | −9 % | −17 % | −3 % |
| Gunboat 66 | ORC | 63 | −5 % | −26 % | +9 % |
| Gunboat 80 | ORC | 65 | −18 % | −34 % | −9 % |
| DNA F4, sous 10 nds de vent | ORC | 27 | −25 % | −43 % | −15 % |
| J/99, First 36 SE | mesurées en navigation | 3 | −3 % | −9 % | +3 % |
| Excess 14, Outremer 45 | mesurées en navigation | 7 | +16 % | −6 % | +26 % |

Le VPP n'a pas de code 0 : c'est ce qui manque au Gunboat 80 entre 60 et 110° du vent. Le DNA F4 et le Figaro 3 sont calculés sans leurs foils, dont les dimensions ne sont pas publiées. Les catamarans mesurés vont moins vite que le calcul, qui suppose la coque au vent à fleur d'eau : un équipage garde une marge. Non testés : trimarans (Astus 22.5, Dragonfly 36, Neel 43), catamaran à foils de Masuyama, J/40 (voiles inconnues), Cyclades 43 (vitesses pas encore numérisées).

L'angle de barre est l'inconnue la moins sûre, car la vraie place de la force des voiles est mal connue. Pour mettre la barre du Gunboat 48 dans l'axe, le calcul placerait la dérive 3 m derrière la vraie.

L'angle de dérive d'un monocoque peut être 1 à 3° trop grand : une autre formule publiée (Delft, d'après Fossati, éq. 7.10) donne 1,6 fois plus de force latérale pour le même angle, et le voilier de 50 pieds de Dewavrin et Souppez, en bassin, 1,6 à 1,8 fois plus. La vitesse n'en dépend presque pas.

**Ce que le VPP ne compte pas.** La fente autour d'une dérive ou d'un foil dans son puits, les embruns, les coups de barre, les coquillages, l'effet des vagues d'une coque sur l'autre, des voiles usées ou mal réglées : pas de formule assez sûre. La coque au vent d'un catamaran est supposée à fleur d'eau : pour garder une marge, baisser la part du redressement utilisée, dans l'onglet Bateau. D'autres freins ne sont comptés que si on les remplit : rugosité, embase, petits fardages (poutre avant, filières, bossoirs, annexe).

**Foils : ce qui n'est pas compté.** L'air aspiré depuis la surface, la cavitation, le sillage du foil avant sur l'arrière, la stabilité du vol et le palpeur qui règle la hauteur. Un Moth de course actuel va plus vite que celui-ci, dont les foils datent de 2009.

## Contrôles et fiches

```
uvx --with numpy --with scipy --with openpyxl --with marimo==0.26.1 pytest tests
```

`tests/outils/creer_fiches.py` refait les fiches et les tables d'exemple ; chaque valeur y porte sa source.

## Licence

VPP de cours, © 2026 [Avittet](https://github.com/Avittet), sous licence [GNU GPL version 3](LICENSE). Tu peux l'utiliser, le modifier et le redistribuer, même contre paiement. Si tu distribues ta version ou si tu la mets en ligne, garde cette licence et le nom de l'auteur, dis ce que tu as changé et donne ton code sous la même licence. Les résultats sont sans garantie.

Cette licence ne couvre ni les coefficients et les courbes de l'ORC, ni les données du YD-41, qui ont leur propre titulaire : voir [LICENCES-TIERS.md](LICENCES-TIERS.md).
