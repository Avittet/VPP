# Ce qui appartient à d'autres

## Offshore Racing Congress (ORC)

Les coefficients et les courbes ci-dessous viennent de la documentation du VPP de l'ORC. Source : Offshore Racing Congress (orc.org). Ils restent © Offshore Racing Congress et la licence de ce dépôt ne les couvre pas. Avant de publier ta copie ou de t'en servir ailleurs, lis ses conditions d'utilisation : https://orc.org/offshore-racing-congress---website-terms-of-use.

| Dans le code | Ce qui est repris |
|---|---|
| `vpp/voiles.py` | *VPP Documentation 2025*, tables 5.1, 5.4, 5.7 et 5.8 (coefficients des voiles), fig. 5.14 et 5.15 (vrillage, hauteur effective) |
| `vpp/fardage.py`, `vpp/fiche.py`, `public/` | table 5.11 (fardage) ; *Superyacht 2025*, § 3.4.4 (nacelle) |
| `vpp/coques.py` | fig. 6.13 (énergie des vagues) |
| `vpp/appendices.py` | coefficients des éq. 6.16 et 6.24 à 6.29 (embase et hélice) |

Les équations de l'ORC sont citées avec leur numéro et leur page à côté de chaque formule. Documentation complète : https://orc.org.

## Python-VPP

Les dimensions du YD-41 et la polaire à laquelle `tests/test_bateaux.py` le compare viennent de Python-VPP, https://github.com/marinlauber/Python-VPP, sous licence MIT :

```
MIT License

Copyright (c) 2020 Marin Lauber

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## La page publiée

Elle contient en plus marimo (licence Apache 2.0) et Plotly (licence MIT), ajoutés par marimo quand il fabrique la page.
