# -*- coding: utf-8 -*-
"""Traînée induite d'une voilure au-dessus d'un plan qui renvoie l'air (pont, nacelle ou eau), avec un vide sous les voiles : refait les courbes K_VIDE, Z_VIDE et C_VIDE de vpp/voiles.py.

Ligne portante de Prandtl : loin derrière les voiles, chaque tranche de voile laisse deux tourbillons, et le plan leur reflet. On cherche la répartition de portance
qui coûte le moins de traînée pour une portance donnée, puis pour une portance et une hauteur du centre données. Sans vide, le résultat exact est √2 × la hauteur."""
import numpy as np

VIDES = (0, 0.0005, 0.002, 0.005, 0.01, 0.02, 0.035, 0.05, 0.075, 0.1, 0.15, 0.2, 0.3, 0.5)


def minimum(vide, centre=None, n=400):
    """(hauteur effective, hauteur du centre de portance), pour des voiles de « vide » à 1 au-dessus du plan. centre : hauteur imposée du centre."""
    bords = vide + (1 - vide) * (1 - np.cos(np.linspace(0, np.pi, n + 1))) / 2 if vide else np.sin(np.linspace(0, np.pi / 2, n + 1))          # tranches serrées aux bouts ; sans vide, en haut seulement
    z, dz = (bords[1:] + bords[:-1]) / 2, np.diff(bords)
    vitesse = lambda de: 1 / (2 * np.pi * (z[:, None] - de[None, :]))                          # vitesse que chaque tourbillon de bord donne à chaque tranche
    A = vitesse(bords[:-1]) - vitesse(bords[1:]) + vitesse(-bords[1:]) - vitesse(-bords[:-1])   # tranche et reflet
    Q = A * dz[:, None]
    contraintes = np.array([dz] if centre is None else [dz, dz * (z - centre)])
    k = len(contraintes)
    systeme = np.block([[(Q + Q.T) / 2, contraintes.T], [contraintes, np.zeros((k, k))]])
    G = np.linalg.solve(systeme, np.r_[np.zeros(n), 1.0, np.zeros(k - 1)])[:n]                 # circulations, pour une portance totale de 1
    return 2 / np.sqrt(np.pi * (G @ Q @ G)), float((G * dz * z).sum())


def courbes(vides=VIDES):
    """K : hauteur effective la plus grande ; Z : hauteur du centre qui la donne ; C : ce qu'elle perd quand le centre s'en écarte, h = K / √(1 + C·écart²). Le tout rapporté à la hauteur des voiles."""
    r = []
    for v in vides:
        K, Z = minimum(v)
        r.append((K, Z, ((K / minimum(v, Z - 0.1)[0]) ** 2 - 1) / 0.1**2))
    return [tuple(round(float(x), 4) for x in c) for c in zip(*r)]


if __name__ == "__main__":
    for nom, c in zip(("K_VIDE", "Z_VIDE", "C_VIDE"), courbes()):
        print(nom, c)
