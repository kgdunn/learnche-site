"""The data behind this article's figures: animals.json, written beside this file.

The animals are the Zoo data set: R. Forsyth (1990), UCI Machine Learning Repository,
https://doi.org/10.24432/C5R59V, under CC BY 4.0. It lists 101 animals with 15 yes/no traits and the
number of legs. The entry "girl" is left out, which leaves 100, and the second of its two frogs, the
venomous one, is named so. Two animals are as alike as the number of the 16 traits on which they match.

From that number alone, never from the kind of animal, come the map (t-SNE, then the markers pushed
apart until none overlap), the groups (Louvain, on each animal's nearest matches), the borders
between the groups (Voronoi cells) and the tree (average linkage).

The map in three dimensions is a principal component analysis: the squared distance between two animals
is the number of traits on which they differ, so nothing is lost but the later components. (t-SNE in
three dimensions keeps the neighbours of so few animals worse than in two; PCA keeps them better.)

The figure on color has three color maps, each as 12 colors: one for each number of matching traits
from 5 to 16, taken at equal steps from their makers' own tables. batlow is one of the Scientific colour
maps of F. Crameri (https://doi.org/10.5281/zenodo.1243862; Copyright (c) 2020 Fabio Crameri, MIT License),
read from the cmcrameri package. viridis (S. van der Walt and N. Smith) and cividis (J. Nuñez, C. Anderton
and R. Renslow, https://doi.org/10.1371/journal.pone.0199239) are read from matplotlib.

    uv run --with scikit-learn --with networkx --with cmcrameri make_data.py [path/to/zoo.data]
"""

import csv
import io
import itertools
import json
import sys
import urllib.request
from collections import Counter
from pathlib import Path

import networkx as nx
import numpy as np
from cmcrameri import cm
from matplotlib import colormaps
from matplotlib.colors import to_hex
from scipy.cluster.hierarchy import leaves_list, linkage, optimal_leaf_ordering
from scipy.spatial import Voronoi
from scipy.spatial.distance import squareform
from sklearn.manifold import TSNE

HERE = Path(__file__).parent
SOURCE = "https://archive.ics.uci.edu/ml/machine-learning-databases/zoo/zoo.data"
TRAITS = "hair feathers eggs milk airborne aquatic predator toothed backbone breathes venomous fins legs tail"
TRAITS = [*TRAITS.split(), "domestic", "catsize"]
# The data set's seven classes, in five kinds: more colours than that cannot all be told apart.
KIND = {1: 0, 2: 1, 4: 2, 3: 3, 5: 3, 6: 4, 7: 4}  # mammal, bird, fish, reptile or amphibian, no backbone
# My names for the groups, largest first: the algorithm only says which animals belong together.
REGIONS = ["Birds", "Peaceful\nmammals", "Hunting\nmammals", "Swimmers", "Insects", "Frogs\nand snakes", "Shellfish"]
WIDTH, HEIGHT, EDGE, APART = 400, 320, 13, 17.5  # the map, its margin, and the least distance between markers


def read(text: str) -> tuple[list[str], np.ndarray, np.ndarray]:
    """The names, the 16 traits and the kind of the 100 animals."""
    rows = [row for row in csv.reader(io.StringIO(text)) if row and row[0] != "girl"]
    seen, names = Counter(), []
    for row in rows:
        seen[row[0]] += 1
        names.append(row[0] if seen[row[0]] == 1 else f"venomous {row[0]}")
    numbers = np.array([[int(value) for value in row[1:]] for row in rows])
    return names, numbers[:, :16], np.array([KIND[k] for k in numbers[:, 16]])


def ease_apart(home: np.ndarray, steps: int = 700, room: tuple | None = None) -> np.ndarray:
    """The markers pushed off each other, each still pulled to its own place, and kept inside the map (or the room)."""
    low, high = room or ((EDGE, EDGE), (WIDTH - EDGE, HEIGHT - EDGE))
    random = np.random.default_rng(0)
    spot = home + random.normal(0, 0.5, home.shape)
    for step in range(steps):
        spot += random.normal(0, 1e-3, home.shape)  # two markers in one corner must not stay on one point
        gap = spot[:, None] - spot[None]
        far = np.hypot.reduce(gap, axis=-1) + np.eye(len(spot)) * 1e9
        push = np.maximum(APART - far, 0)[..., None] * gap / far[..., None] / 2
        spot = np.clip(spot + push.sum(1) + (home - spot) * 0.02 * (step < 0.8 * steps), low, high)
    return spot


def pieces(spot: np.ndarray, group: np.ndarray) -> int:
    """How many separate regions the groups make on the map: as few as the groups, if none is split."""
    near = nx.Graph()
    near.add_nodes_from(range(len(spot)))
    near.add_edges_from((a, b) for a, b in Voronoi(spot).ridge_points.tolist() if group[a] == group[b])
    return nx.number_connected_components(near)


def place(apart: np.ndarray, group: np.ndarray) -> np.ndarray:
    """Coordinates on the map. t-SNE starts at random and its map has no right way up, so of many runs, each
    turned several ways, this keeps one that splits no group and moves the markers least to ease them apart."""
    low, size = np.array([EDGE, EDGE]), np.array([WIDTH - 2 * EDGE, HEIGHT - 2 * EDGE])
    best = (np.inf, np.inf, None)
    for perplexity, seed in itertools.product((14, 20, 26), range(8)):
        model = TSNE(metric="precomputed", init="random", perplexity=perplexity, random_state=seed)
        points = model.fit_transform(apart.astype(float))
        for angle in np.radians(range(0, 180, 20)):
            turned = points @ np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
            home = low + (turned - turned.min(0)) / np.ptp(turned, axis=0) * size
            spot = ease_apart(home, 150)
            score = (pieces(spot, group), float(np.hypot(*(spot - home).T).mean()), home)
            best = min(best, score, key=lambda run: run[:2])
    print(f"regions {best[0]}, mean move {best[1]:.1f}")
    return ease_apart(best[2])


def components(traits: np.ndarray, apart: np.ndarray) -> tuple[np.ndarray, list[int]]:
    """Coordinates in space: three principal components, on one scale, and the percentage of the variation in each."""
    legs = [(traits[:, TRAITS.index("legs")] == n) / np.sqrt(2) for n in np.unique(traits[:, TRAITS.index("legs")])]
    columns = np.column_stack([np.delete(traits, TRAITS.index("legs"), axis=1), *legs])
    columns = columns - columns.mean(0)
    assert np.allclose(((columns[:, None] - columns[None]) ** 2).sum(2), apart)
    left, size, right = np.linalg.svd(columns, full_matrices=False)
    signs = np.sign(right[np.arange(3), np.abs(right[:3]).argmax(1)])  # the sign of a component is arbitrary: fix it
    scores = left[:, :3] * size[:3] * signs
    reach = np.array([165, 126, 165])  # half the room: along, up and into the picture
    scores *= (reach / np.abs(scores).max(0)).min()
    return ease_apart(scores, room=(-reach, reach)), (100 * size**2 / (size**2).sum()).round().astype(int).tolist()[:3]


def communities(alike: np.ndarray) -> np.ndarray:
    """The Louvain group of each animal. A link joins an animal to its nearest matches, on 12 traits or more."""
    graph = nx.Graph()
    graph.add_nodes_from(range(len(alike)))
    for i, row in enumerate(alike):
        least = max(12, sorted(row)[-6])
        graph.add_edges_from(
            (i, int(j), {"weight": float(row[j] - 11)}) for j in np.flatnonzero(row >= least) if j != i
        )
    found = nx.community.louvain_communities(graph, weight="weight", seed=0)
    group = np.empty(len(alike), dtype=int)
    for k, members in enumerate(sorted(found, key=len, reverse=True)):
        group[list(members)] = k
    return group


def borders(spot: np.ndarray, group: np.ndarray) -> str:
    """The edges between Voronoi cells of different groups, as an SVG path. Mirror images close the outer cells."""
    size = np.array([WIDTH, HEIGHT])
    mirrored = [spot, spot * [-1, 1], spot * [1, -1], [2 * WIDTH, 0] + spot * [-1, 1], [0, 2 * HEIGHT] + spot * [1, -1]]
    cells, n, path = Voronoi(np.vstack(mirrored)), len(spot), []
    for (a, b), ends in zip(cells.ridge_points, cells.ridge_vertices, strict=True):
        if a < n and b < n and group[a] != group[b]:
            (x1, y1), (x2, y2) = np.clip(cells.vertices[ends], 0, size)
            path.append(f"M{x1:.1f} {y1:.1f}L{x2:.1f} {y2:.1f}")
    return "".join(path)


def names_that_fit(names: list[str], spot: np.ndarray, font: float = 9.5) -> list[int]:
    """The animals whose names fit on the map without touching another name: those most central in the list first."""
    taken, kept = [], []
    for i in np.argsort([len(name) for name in names], kind="stable"):
        half = len(names[i]) * font * 0.27 + 2
        box = (spot[i, 0] - half, spot[i, 0] + half, spot[i, 1] - font * 0.6, spot[i, 1] + font * 0.6)
        inside = box[0] > 0 and box[1] < WIDTH
        if inside and not any(box[0] < b[1] and b[0] < box[1] and box[2] < b[3] and b[2] < box[3] for b in taken):
            taken.append(box)
            kept.append(int(i))
    return sorted(kept)


def signs(spot: np.ndarray, group: np.ndarray) -> list[list]:
    """A place for each region's name: inside its borders, off its markers, and as near to them as that allows."""
    placed = []
    for g, name in enumerate(REGIONS):
        lines = name.split("\n")
        half, tall = max(map(len, lines)) * 3.7 + 2, 7 * len(lines)
        across, down = np.meshgrid(np.linspace(-half, half, 15), np.linspace(-tall, tall, 9))
        letters = np.column_stack([across.ravel(), down.ravel()])
        best = (np.inf, 0, 0)
        for x in np.arange(half + 3, WIDTH - half - 3, 3):
            for y in np.arange(tall + 4, HEIGHT - tall - 2, 3):
                far = np.hypot(*(letters[:, None] + [x, y] - spot[None]).transpose(2, 0, 1))
                if far.min() > 11 and (group[far.argmin(1)] == g).all():
                    nearest = np.sort(np.hypot(*(spot[group == g] - [x, y]).T))[:4]
                    best = min(best, (float(nearest.mean()), round(float(x), 1), float(y)))
        assert np.isfinite(best[0]), f"no room for the name {name}"
        placed.append([name, best[1], best[2]])
    return placed


def scales(steps: int = 12) -> dict[str, list[str]]:
    """Three color maps, each as the colors of 5 to 16 matching traits."""
    maps = {"batlow": cm.batlow, "viridis": colormaps["viridis"], "cividis": colormaps["cividis"]}
    return {name: [to_hex(colors(x)) for x in np.linspace(0, 1, steps)] for name, colors in maps.items()}


if __name__ == "__main__":
    if len(sys.argv) > 1:
        text = Path(sys.argv[1]).read_text()
    else:
        with urllib.request.urlopen(SOURCE, timeout=30) as response:
            text = response.read().decode()
    names, traits, kind = read(text)
    alike = (traits[:, None] == traits[None]).sum(2)
    apart = 16 - alike
    group = communities(alike)
    spot = place(apart, group)
    space, percent = components(traits, apart)
    flat = squareform(apart.astype(float))
    tree = optimal_leaf_ordering(linkage(flat, "average"), flat)
    data = {
        "traits": TRAITS,
        # name, the 16 traits, kind, place on the map, group
        "animals": [
            [name, "".join(map(str, row)), int(k), round(float(x), 1), round(float(y), 1), int(g)]
            for name, row, k, (x, y), g in zip(names, traits, kind, spot, group, strict=True)
        ],
        "space": np.round(space, 1).tolist(),
        "percent": percent,
        "tree": [[int(a), int(b), round(float(h), 2)] for a, b, h, _ in tree],
        "leaves": [int(i) for i in leaves_list(tree)],
        "borders": borders(spot, group),
        "regions": signs(spot, group),
        "named": names_that_fit(names, spot),
        "scales": scales(),
    }
    assert len(names) == 100
    (HERE / "animals.json").write_text(json.dumps(data, separators=(",", ":")) + "\n")
    for k in range(group.max() + 1):
        print(k, (group == k).sum(), Counter(kind[group == k].tolist()), [names[i] for i in np.flatnonzero(group == k)])
    order = np.argsort(-alike[names.index("tortoise")], kind="stable")[1:4]
    print("components, % of the variation:", percent)
    print("tortoise:", [(names[i], int(alike[names.index("tortoise"), i])) for i in order])
