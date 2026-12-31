# -*- coding: utf-8 -*-
"""Le bateau en 3D, à son attitude : glisser pour tourner, molette pour zoomer. Coques, partie sous l'eau, surface de l'eau, voiles, appendices et, si on les donne, les forces.

Repère direct, celui de S2 : x le long de la route, y vers sous le vent, z vers le haut. Le bateau est donc amures à tribord, comme sur les vues de dessus, de côté et de l'avant.
Les voiles sont dessinées plates et dans l'axe : la fiche ne donne ni leur creux ni leur réglage.
"""
import numpy as np

from .attitude import _bords, placer
from .dessins import ACIER, BRUN, ENCRE, FILET, NUIT, ORANGE, Figure, _aileron, _contours, _formes, _fr, _hauteur
from .hydrostatique import couper

EAU = "#8DB9DE"
COQUE, SOUS_L_EAU, PONT, AILERON = ("#8496A8", "#E6EDF4"), ("#12304D", "#3D6D9C"), ("#7E8B98", "#CDD6DE"), ("#1D3F63", "#5B8ABA")          # à l'ombre, à la lumière
LUMIERE = np.array([0.35, -0.45, 0.82])                                                      # d'où elle vient : d'en haut, au vent, un peu de l'avant
_ROND = np.linspace(0, 2 * np.pi, 25)[:-1]


# ------------------------------------------------------------------------------------------------ surfaces : des triangles (n, 3 sommets, 3 coordonnées)
def _peau(G):
    """Surface tendue sur des contours fermés successifs. G : (contours, points, 3)."""
    a, b = G[:-1], G[1:]
    c, d = np.roll(b, -1, 1), np.roll(a, -1, 1)
    return np.concatenate([np.stack([a, b, c], -2), np.stack([a, c, d], -2)]).reshape(-1, 3, 3)


def _bouchon(P):
    """Surface plane qui ferme un contour, en éventail depuis son milieu."""
    P = np.asarray(P, float)
    return np.stack([np.broadcast_to(P.mean(0), P.shape), P, np.roll(P, -1, 0)], 1)


def _solide(G):
    return np.concatenate([_peau(G), _bouchon(G[0]), _bouchon(G[-1])])


def _ellipsoide(longueur, largeur, hauteur, centre):
    t = np.linspace(0.02, np.pi - 0.02, 13)[:, None]
    return np.stack(np.broadcast_arrays(centre[0] + longueur / 2 * np.cos(t), centre[1] + largeur / 2 * np.sin(t) * np.cos(_ROND), centre[2] + hauteur / 2 * np.sin(t) * np.sin(_ROND)), -1)


def _appendice(l):
    """Surface d'un appendice, dans son repère : profil symétrique à l'épaisseur donnée, de l'emplanture au bout ; bulbe et moyeu d'hélice : un ellipsoïde."""
    if l["role"] == "bulbe":
        return _solide(_ellipsoide(l["c_haut"], (l["epaisseur"] or 0.2) * l["c_haut"], l["b"], (-l["c_haut"] / 2, 0, 0)))
    (ax, _, _), (bx, _, _), (cx, _, _), (dx, _, dz) = _aileron(l)[1]                         # bord d'attaque et de fuite en haut, puis de fuite et d'attaque en bas
    u = (1 - np.cos(_ROND)) / 2
    e = 5 * (l["epaisseur"] or 0.12) * (0.2969 * np.sqrt(u) - 0.126 * u - 0.3516 * u**2 + 0.2843 * u**3 - 0.1036 * u**4) * np.sign(np.sin(_ROND) + 1e-12)
    aile = np.stack([np.stack([avant - u * (avant - arriere), e * (avant - arriere), np.full_like(u, z)], 1) for avant, arriere, z in ((ax, bx, 0.0), (dx, cx, dz))])
    moyeu = [_solide(_ellipsoide(1.6 * l["c_haut"], l["moyeu"], l["moyeu"], (-l["c_haut"] / 2, 0, dz)))] if l["role"] == "embase" and l["moyeu"] else []
    return np.concatenate([_solide(aile), *moyeu])


def _bloc(cote, face, dessus, n=21):
    """Roof ou nacelle entre ses trois contours : longueur et hauteur de la vue de côté, largeur de la vue de dessus, forme de la vue de face."""
    xs = [max(min(p[0] for p in c) for c in (cote, dessus)), min(max(p[0] for p in c) for c in (cote, dessus))]
    x = np.linspace(xs[0] + 1e-3, xs[1] - 1e-3, n)
    (bas, haut), demi, f = _bords(cote, 0, 2, x), _bords(dessus, 0, 1, x)[1], np.array(face)[:, 1:]
    f = f[np.argsort(np.arctan2(f[:, 1] - f[:, 1].mean(), f[:, 0] + 1e-9))]                   # la moitié de la vue de face, de bas en haut
    y, z = f[:, 0] / f[:, 0].max(), (f[:, 1] - f[:, 1].min()) / np.ptp(f[:, 1])
    une = np.stack(np.broadcast_arrays(x[:, None], demi[:, None] * y, bas[:, None] + (haut - bas)[:, None] * z), -1)
    return _solide(np.concatenate([une, une[:, ::-1] * [1, -1, 1]], 1))


# ------------------------------------------------------------------------------------------------ tracés
def _surface(F, nom, couleur, opacite=1.0, dehors=1.0):
    """Triangles -> tracé ; les sommets communs ne sont écrits qu'une fois. couleur : une seule, ou (à l'ombre, à la lumière) ; dehors : -1 si les triangles regardent vers l'intérieur."""
    sommets, i = np.unique(np.round(F.reshape(-1, 3), 3), axis=0, return_inverse=True)
    i = i.reshape(-1, 3)
    garde = (i[:, 0] != i[:, 1]) & (i[:, 1] != i[:, 2]) & (i[:, 0] != i[:, 2])
    i, F = i[garde], F[garde]
    x, y, z = sommets.T.tolist()
    trace = dict(type="mesh3d", name=nom, x=x, y=y, z=z, i=i[:, 0].tolist(), j=i[:, 1].tolist(), k=i[:, 2].tolist(), opacity=opacite, hoverinfo="name", lighting=dict(ambient=1, diffuse=0, specular=0, fresnel=0))
    if isinstance(couleur, str):
        return {**trace, "color": couleur}
    N = np.cross(F[:, 1] - F[:, 0], F[:, 2] - F[:, 0]) * dehors
    clair = 0.5 + 0.5 * (N @ LUMIERE) / np.maximum(np.linalg.norm(N, axis=1), 1e-12) / np.linalg.norm(LUMIERE)
    return {**trace, "intensity": np.round(clair, 2).tolist(), "intensitymode": "cell", "cmin": 0, "cmax": 1, "colorscale": [[0, couleur[0]], [1, couleur[1]]], "showscale": False}


def _sens(F):
    """1 si les triangles d'une surface fermée regardent vers l'extérieur, -1 sinon : le signe de son volume."""
    return 1.0 if (np.cross(F[:, 1] - F[:, 0], F[:, 2] - F[:, 0]) * (F.mean(1) - F.reshape(-1, 3).mean(0))).sum() >= 0 else -1.0


def _ligne(P, nom, couleur, epaisseur, style="solid"):
    x, y, z = ([None if v is None else round(float(v), 3) for v in c] for c in zip(*P))
    return dict(type="scatter3d", mode="lines", name=nom, x=x, y=y, z=z, line=dict(color=couleur, width=epaisseur, dash=style), hoverinfo="name")


def vue_3d(d, voilure, posee, forces=()):
    """posee : voir « pose » dans dessins.py. forces : voir « forces_du_bateau » ; elles sont données dans l'axe du cap, on les tourne de la dérive."""
    fig, route = Figure(0, hauteur=660), posee.route
    ici, traces = (lambda P: placer(route, P)), fig.traces
    for c in posee.coques:
        F = _solide(ici(c.sections[::2][:, np.unique(np.linspace(0, c.sections.shape[1] - 1, 40).round().astype(int))]))
        (sous, bord), sens = couper(F, 2, 0.0), _sens(F)
        if c.dessinee:
            traces.append(_surface(-couper(-F, 2, 0.0)[0], c.nom, COQUE, dehors=sens))
        if len(sous):
            traces.append(_surface(sous, "partie sous l'eau", SOUS_L_EAU, dehors=sens))
            traces.append(_ligne([p for a, b in bord for p in (a, b, (None, None, None))], "flottaison", ACIER, 5))
        if len(c.flottaison):
            traces.append(_ligne([*ici(c.flottaison), ici(c.flottaison[0])], "flottaison, bateau à plat", NUIT, 4, "dash"))
    parties = {p: {v: d["dessin"].get((v, p)) for v in ("côté", "face", "dessus")} for _, p in d["dessin"] if p not in ("coque", "carène")}
    for partie, (cote, face, dessus) in ((p, v.values()) for p, v in parties.items()):
        if cote and face and dessus:
            F = ici(_bloc(cote, face, dessus))
            traces.append(_surface(F, partie, PONT, dehors=_sens(F)))
        for _, pts in _contours({("dessus", partie): dessus}, "dessus", []) if dessus and not (cote and face) else ():          # à plat sur le pont, ou à la hauteur de la vue de face
            large = (min(p[1] for p in face), max(p[1] for p in face)) if face else None
            z = (lambda x, y: float(np.mean(_bords(face, 1, 2, [np.clip(abs(y), *large)])))) if face else (lambda x, y, h=_hauteur(d, partie): h(x))
            traces.append(_surface(ici(_bouchon([(x, y, z(x, y) + 0.02) for x, y, _ in pts])), partie, "#A9B6C2", 0.7))          # 2 cm au-dessus du pont : à la même hauteur, les deux surfaces scintillent
    for l in d["appendices"]:
        if a := _aileron(l):
            F = ici(placer(a[0], _appendice(l)))
            traces.append(_surface(F, l["nom"] or "appendice", AILERON, dehors=_sens(F)))
    for nom, couleur, _, _, epaisseur, pts in _formes(d, voilure, "côté", False):
        if nom in ("mât", "bôme"):
            traces.append(_ligne(ici(pts), nom, couleur, 3 * epaisseur))
        elif couleur == ORANGE:
            P = ici(pts)
            traces += [_surface(_bouchon(P), nom, "#F2A47C", 0.6), _ligne([*P, P[0]], nom, ORANGE, 4)]
    for l in d["equipage"]:
        if None not in (l["x"], l["y"], l["z"]):
            traces.append(dict(type="scatter3d", mode="markers", name=l["nom"] or "équipage", hoverinfo="name", marker=dict(size=6, color=ORANGE), **{k: [float(v)] for k, v in zip("xyz", ici((l["x"], posee.rappel * l["y"], l["z"])))}))
    points = np.concatenate([np.array([t["x"], t["y"], t["z"]], float).T for t in traces]) if traces else np.zeros((1, 3))
    (x0, y0, _), (x1, y1, z1) = np.nanmin(points, 0), np.nanmax(points, 0)
    marge = 0.08 * (x1 - x0)
    coins = [(x0 - marge, y0 - marge, 0), (x1 + marge, y0 - marge, 0), (x1 + marge, y1 + marge, 0), (x0 - marge, y1 + marge, 0)]
    traces.append(_surface(np.array([[coins[0], coins[1], coins[2]], [coins[0], coins[2], coins[3]]], float), "surface de l'eau", EAU, 0.35))
    if forces:
        c, s = np.cos(posee.derive), np.sin(posee.derive)
        tourner = lambda v: np.array([v[0] * c + v[1] * s, -v[0] * s + v[1] * c, v[2]])
        echelle = 0.4 * (x1 - x0) / max(np.linalg.norm(f) for _, _, f, _ in forces)
        for nom, p, f, couleur in forces:
            if (norme := float(np.linalg.norm(f))) * echelle > 0.01 * (x1 - x0):
                a = tourner(p) - [0, 0, posee.enfoncement]
                b, u = a + tourner(f) * echelle, tourner(f) / norme
                traces.append(_ligne([a, b], nom, couleur, 7))
                traces.append(dict(type="cone", name=nom, hoverinfo="name", showscale=False, colorscale=[[0, couleur], [1, couleur]], sizemode="absolute", sizeref=0.035 * (x1 - x0), anchor="tail",
                                   **{k: [float(v)] for k, v in zip(("x", "y", "z", "u", "v", "w"), (*b, *u))}))
                traces.append(dict(type="scatter3d", mode="text", hoverinfo="skip", name=nom, text=[f"{nom} {f'{norme:.0f} N' if norme < 2000 else f'{_fr(norme / 1e3, 1)} kN'}"], textposition="top center", textfont=dict(color=couleur, size=12),
                                   **{k: [float(v)] for k, v in zip("xyz", b + u * 0.05 * (x1 - x0))}))
    axe = lambda titre: dict(title=dict(text=titre, font=dict(size=11)), backgroundcolor="white", gridcolor=FILET, zerolinecolor=FILET, color=ENCRE, showspikes=False)
    fig.page.update(dragmode="turntable", margin=dict(l=0, r=0, t=30, b=0), title=dict(text="Vue en 3D : glisser pour tourner, molette pour zoomer", font=dict(size=13, color=NUIT), x=0.01, y=0.985),
                    scene=dict(aspectmode="data", dragmode="turntable", xaxis=axe("x, le long de la route (m)"), yaxis=axe("y, vers sous le vent (m)"), zaxis=axe("z, vers le haut (m)"),
                               camera=dict(eye=dict(x=1.3, y=-1.85, z=0.75), center=dict(x=0, y=0, z=-0.05), up=dict(x=0, y=0, z=1))))
    return fig
