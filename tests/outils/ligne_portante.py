# -*- coding: utf-8 -*-
"""Hauteur effective des voiles d'un multicoque : refait les courbes K, Z et C de vpp/voiles.py, coques et nacelle fermées (…_FERME) ou air libre sous les voiles (…_OUVERT).

1. Les voiles sont coupées en tranches. Chacune porte, et laisse derrière elle un tourbillon à chaque bout (ligne portante de Prandtl).
2. La surface de l'eau renvoie l'air : chaque tourbillon a son reflet, de sens contraire.
3. Coques et nacelle : une boîte posée sur l'eau, d'un bord à l'autre du bateau et haute jusqu'au pied des voiles, que l'air ne traverse pas. Ce qu'elle porte ne compte pas dans la portance des voiles.
4. On additionne les vitesses que tous ces tourbillons donnent à l'air en travers de chaque tranche, loin derrière. Portance de la tranche × cette vitesse / 2 : sa traînée induite.
5. On cherche la répartition de portance qui rend la traînée totale la plus petite, pour une portance donnée, puis pour une portance et une hauteur du centre données.

Longueurs rapportées à la hauteur du haut des voiles au-dessus de l'eau. Deux résultats exacts servent de contrôle : √2 pour des voiles qui touchent l'eau ; une formule à intégrales elliptiques pour l'air libre."""
import numpy as np

LARGEUR = 0.35                                                               # largeur du bateau : 0,33 à 0,38 pour les catamarans essayés ; de 0,2 à 0,5, moins de 0,7 % d'effet
FERME = (0, 0.02, 0.04, 0.06, 0.08, 0.1, 0.125, 0.15, 0.2, 0.25, 0.3)        # hauteur du pied des voiles
OUVERT = (0, 0.0005, 0.002, 0.005, 0.01, 0.02, 0.035, 0.05, 0.075, 0.1, 0.15, 0.2, 0.3, 0.5)


def tranches(pied, ferme, largeur, n):
    """(bouts bas, bouts hauts, milieux, est-ce une voile ?) ; points (y en travers, z au-dessus de l'eau). Les tranches des voiles se resserrent vers les bouts libres."""
    angle = lambda pas: np.linspace(0, 1, 2 * n + 1)[pas]
    z = (lambda t: pied + (1 - pied) * np.sin(np.pi / 2 * t)) if ferme or not pied else (lambda t: (1 + pied) / 2 - (1 - pied) / 2 * np.cos(np.pi * t))
    bouts, milieux = z(angle(slice(None, None, 2))), z(angle(slice(1, None, 2)))
    lignes = [(np.stack([0 * bouts, bouts], 1), np.stack([0 * milieux, milieux], 1), True)]
    b = largeur / 2
    for debut, fin in (((-b, 0), (-b, pied)), ((-b, pied), (0, pied)), ((0, pied), (b, pied)), ((b, pied), (b, 0))) if ferme and pied else ():
        k = max(3, round(float(np.hypot(fin[0] - debut[0], fin[1] - debut[1]) / (bouts[1] - bouts[0]))))
        p = np.linspace(debut, fin, 2 * k + 1)
        lignes.append((p[::2], p[1::2], False))
    return *(np.concatenate(q) for q in ([l[:-1] for l, _, _ in lignes], [l[1:] for l, _, _ in lignes], [m for _, m, _ in lignes])), np.concatenate([np.full(len(m), v) for _, m, v in lignes])


def minimum(pied, centre=None, ferme=True, largeur=LARGEUR, n=160):
    """(hauteur effective, hauteur du centre de portance). centre : hauteur imposée du centre."""
    A, B, M, voile = tranches(pied, ferme, largeur, n)
    d = B - A
    longueur = np.hypot(*d.T)
    ny, nz = d[:, 1] / longueur, -d[:, 0] / longueur                         # perpendiculaire à la tranche : en travers du bateau pour une voile

    def vitesse(tourbillons):
        """Vitesse perpendiculaire à chaque tranche, donnée par un tourbillon placé en chaque point."""
        y, z = M[:, None, 0] - tourbillons[:, 0], M[:, None, 1] - tourbillons[:, 1]
        return (z * ny[:, None] - y * nz[:, None]) / (2 * np.pi * (y * y + z * z))
    reflet = np.array([1, -1])
    Q = (vitesse(A) - vitesse(B) - vitesse(A * reflet) + vitesse(B * reflet)) * longueur[:, None]
    portance = np.where(voile, d[:, 1], 0.0)
    contraintes = np.array([portance] if centre is None else [portance, portance * (M[:, 1] - centre)])
    k, m = len(contraintes), len(A)
    G = np.linalg.solve(np.block([[(Q + Q.T) / 2 + 1e-9 * np.eye(m), contraintes.T], [contraintes, np.zeros((k, k))]]), np.r_[np.zeros(m), 1.0, np.zeros(k - 1)])[:m]          # circulations, pour une portance totale de 1
    return 2 / np.sqrt(np.pi * (G @ Q @ G)), float((G * portance * M[:, 1]).sum())


def courbes(pieds, ferme):
    """K : hauteur effective la plus grande ; Z : hauteur du centre qui la donne ; C : ce qu'elle perd quand le centre s'en écarte, h = K / √(1 + C·écart²)."""
    r = []
    for p in pieds:
        K, Z = minimum(p, ferme=ferme)
        r.append((K, Z, ((K / minimum(p, Z - 0.1, ferme)[0]) ** 2 - 1) / 0.1**2))
    return [tuple(round(float(x), 4) for x in c) for c in zip(*r)]


if __name__ == "__main__":
    for nom, pieds, ferme in (("FERME", FERME, True), ("OUVERT", OUVERT, False)):
        for lettre, c in zip("KZC", courbes(pieds, ferme)):
            print(f"{lettre}_{nom}", c)
