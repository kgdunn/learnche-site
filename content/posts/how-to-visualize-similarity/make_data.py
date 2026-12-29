"""The data behind this article's figures: animals.json, runs.json, borders.json and groups.json, written beside
this file.

The animals are the Zoo data set: R. Forsyth (1990), UCI Machine Learning Repository,
https://doi.org/10.24432/C5R59V, under CC BY 4.0. It lists 101 animals with 15 yes/no traits and the
number of legs. The entry "girl" is left out, which leaves 100, and the second of its two frogs, the
venomous one, is named so. Two animals are as alike as the number of the 16 traits on which they match.

From that number alone, never from the kind of animal, come the map (t-SNE, then the markers pushed
apart until none overlap), the groups (Louvain, on each animal's nearest matches), the borders
between the groups (Voronoi cells) and the tree (average linkage).

One run of t-SNE draws its map as a fact too. So runs.json holds the map as 60 other runs draw it, each with
another random start and setting, turned to lie as the published map does. The figure fetches it when the reader
asks: how far an animal moves between the runs says how far to trust its place.

One run of Louvain draws its groups as facts. So the groups are found 500 times more, each time on traits
drawn anew, with other settings and in another random order: how often a border returns says how far to
trust it. borders.json holds the borders of each of those 500 runs, and groups.json the group that each animal is
with in each of them, for the sliders that step through the runs. A figure fetches its file when the reader first
moves that slider.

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
RERUNS = 500  # how often the groups are found again, to see which of them hold
OTHER_MAPS = 60  # how often the map is drawn again, to see which of its places hold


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


def framed(points: np.ndarray, angle: float, mirror: int = 1) -> np.ndarray:
    """A run of t-SNE turned by an angle (and mirrored, with -1), then stretched to fill the map."""
    turned = (points * [mirror, 1]) @ np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
    return EDGE + (turned - turned.min(0)) / np.ptp(turned, axis=0) * [WIDTH - 2 * EDGE, HEIGHT - 2 * EDGE]


def place(apart: np.ndarray, group: np.ndarray) -> np.ndarray:
    """Coordinates on the map. t-SNE starts at random and its map has no right way up, so of many runs, each
    turned several ways, this keeps one that splits no group and moves the markers least to ease them apart."""
    best = (np.inf, np.inf, None)
    for perplexity, seed in itertools.product((14, 20, 26), range(8)):
        model = TSNE(metric="precomputed", init="random", perplexity=perplexity, random_state=seed)
        points = model.fit_transform(apart.astype(float))
        for angle in np.radians(range(0, 180, 20)):
            home = framed(points, angle)
            spot = ease_apart(home, 150)
            score = (pieces(spot, group), float(np.hypot(*(spot - home).T).mean()), home)
            best = min(best, score, key=lambda run: run[:2])
    print(f"regions {best[0]}, mean move {best[1]:.1f}")
    return ease_apart(best[2])


def other_maps(apart: np.ndarray, spot: np.ndarray, group: np.ndarray, count: int = OTHER_MAPS) -> dict:
    """The map as other runs of t-SNE draw it, and how many of them split no group. Each run has its own random
    start, and a setting between the lowest and the highest that `place` tries. It is then drawn as the published
    map is: turned, or mirrored and turned, to lie as close to that map as it can, stretched to the frame, and
    its markers eased apart. A run is a list of 200 numbers: x and y of each animal in turn."""
    random, maps = np.random.default_rng(0), []
    for seed in range(count):
        model = TSNE(metric="precomputed", init="random", perplexity=random.uniform(14, 26), random_state=100 + seed)
        points = model.fit_transform(apart.astype(float))
        ways = itertools.product(np.radians(range(0, 360, 10)), (1, -1))
        home = min((framed(points, *way) for way in ways), key=lambda home: ((home - spot) ** 2).sum())
        maps.append(ease_apart(home, 300))
    whole = sum(1 for drawn in maps if pieces(drawn, group) == group.max() + 1)
    return {"runs": [np.round(drawn).astype(int).ravel().tolist() for drawn in maps], "whole": whole}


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


def communities(
    alike: np.ndarray, floor: int = 12, nearest: int = 5, resolution: float = 1, seed: int = 0
) -> np.ndarray:
    """The Louvain group of each animal. A link joins an animal to its nearest matches, on `floor` traits or more."""
    graph = nx.Graph()
    graph.add_nodes_from(range(len(alike)))
    for i, row in enumerate(alike):
        least = max(floor, sorted(row)[-nearest - 1])
        graph.add_edges_from(
            (i, int(j), {"weight": float(row[j] - floor + 1)}) for j in np.flatnonzero(row >= least) if j != i
        )
    found = nx.community.louvain_communities(graph, weight="weight", resolution=resolution, seed=seed)
    group = np.empty(len(alike), dtype=int)
    for k, members in enumerate(sorted(found, key=len, reverse=True)):
        group[list(members)] = k
    return group


def reruns(traits: np.ndarray, group: np.ndarray, count: int = RERUNS) -> tuple[np.ndarray, ...]:
    """The groups found `count` times more, to see how far the one published run can be trusted.

    Each rerun changes what that run took as given. The 16 traits are drawn anew with replacement, so that some
    count twice and others not at all: the bootstrap, as biologists use it on the characters behind a family tree.
    The settings of the algorithm are drawn anew. And it starts in a new random order.

    A rerun numbers its groups as it likes. So a published group is followed by where most of its animals went.
    Returns, as fractions of the reruns: how often each pair of animals shares a group; how often each animal is
    with most of its own published group, and how often with most of another one instead (a row for each animal,
    a column for each published group); how often two published groups are one group; and how many groups each
    rerun found. And last, not as a fraction: the group of each animal in each rerun.
    """
    random = np.random.default_rng(0)
    (n, wide), groups = traits.shape, group.max() + 1
    together, landed, merged, found = np.zeros((n, n)), np.zeros((n, groups)), np.zeros((groups, groups)), Counter()
    each = []
    own = np.arange(groups) == group[:, None]
    for _ in range(count):
        drawn = traits[:, random.integers(0, wide, wide)]
        again = communities(
            (drawn[:, None] == drawn[None]).sum(2),
            floor=int(random.integers(11, 14)),
            nearest=int(random.integers(4, 8)),
            resolution=float(random.uniform(0.8, 1.25)),
            seed=int(random.integers(2**31)),
        )
        home = np.array([np.bincount(again[group == g]).argmax() for g in range(groups)])
        together += again[:, None] == again[None]
        there = again[:, None] == home[None]  # each animal, and where most of each published group went
        stayed = there[own]  # it is with most of its own group
        landed += np.where(own, there, there & ~stayed[:, None])  # another group counts only if it left its own
        merged += home[:, None] == home[None]
        found[int(again.max()) + 1] += 1
        each.append(again)
    return together / count, landed / count, merged / count, found, np.array(each)


def sure(landed: np.ndarray, group: np.ndarray) -> list[list[int]]:
    """For each animal, in percentages of the reruns: how often it lands with most of its own published group,
    the other published group it most often lands with instead, and how often."""
    rows = []
    for often, own in zip(landed, group, strict=True):
        others = np.where(np.arange(len(often)) == own, -1, often)
        rows.append([round(100 * often[own]), int(others.argmax()), round(100 * others.max())])
    return rows


def ridges(spot: np.ndarray) -> list[tuple[int, int, str]]:
    """The edge between the Voronoi cells of each two neighbors: the two animals, and the edge as a piece of an
    SVG path. Mirror images close the outer cells."""
    size = np.array([WIDTH, HEIGHT])
    mirrored = [spot, spot * [-1, 1], spot * [1, -1], [2 * WIDTH, 0] + spot * [-1, 1], [0, 2 * HEIGHT] + spot * [1, -1]]
    cells, n, edges = Voronoi(np.vstack(mirrored)), len(spot), []
    for (a, b), ends in zip(cells.ridge_points, cells.ridge_vertices, strict=True):
        if a < n and b < n:
            (x1, y1), (x2, y2) = np.clip(cells.vertices[ends], 0, size)
            edges.append((int(a), int(b), f"M{x1:.1f} {y1:.1f}L{x2:.1f} {y2:.1f}"))
    return edges


def borders(spot: np.ndarray, group: np.ndarray) -> str:
    """The edges between Voronoi cells of different groups, as an SVG path."""
    return "".join(edge for a, b, edge in ridges(spot) if group[a] != group[b])


def doubtful(spot: np.ndarray, together: np.ndarray, step: int = 5) -> dict[int, str]:
    """Every edge between two cells as a border of its own strength: the percentage of reruns that put its two
    animals in different groups, to the nearest 5. An SVG path for each percentage, without the edges at 0."""
    paths: dict[int, str] = {}
    for a, b, edge in ridges(spot):
        percent = step * round(100 * (1 - together[a, b]) / step)
        if percent:
            paths[percent] = paths.get(percent, "") + edge
    return dict(sorted(paths.items()))


def each_runs_borders(spot: np.ndarray, each: np.ndarray) -> dict:
    """The borders of every rerun, in little room: the edges that at least one rerun drew, each as a piece of an SVG
    path, and for each rerun the edges it drew, as a hexadecimal number with one bit for each edge (the first edge
    is the lowest bit of the first digit). With them, how many groups each rerun found."""
    drawn = [(edge, each[:, a] != each[:, b]) for a, b, edge in ridges(spot)]
    drawn = [(edge, runs) for edge, runs in drawn if runs.any()]
    digits = -(-len(drawn) // 4)
    bits = np.zeros((len(each), 4 * digits), dtype=int)
    bits[:, : len(drawn)] = np.array([runs for _, runs in drawn]).T
    values = (bits.reshape(len(each), digits, 4) * [1, 2, 4, 8]).sum(2)
    return {
        "edges": [edge for edge, _ in drawn],
        "runs": ["".join(f"{v:x}" for v in row) for row in values],
        "groups": [int(run.max()) + 1 for run in each],
    }


def each_runs_groups(group: np.ndarray, each: np.ndarray) -> dict:
    """For every rerun, the published group that each animal is with, as one character for each animal.

    A rerun numbers its groups as it likes, so `reruns` follows a published group to where most of its animals
    went. An animal that is there with most of its own group keeps that group's number. One that left takes the
    number of the published group that it joined: of those that went to its new group, the one with the most
    animals there. In a new group, where most of no published group went, it takes "-". Counted over the reruns,
    the animals that kept their number give the percentages of `sure`.
    """
    groups, rows = group.max() + 1, []
    for again in each:
        inside = np.array([np.bincount(again[group == g], minlength=again.max() + 1) for g in range(groups)])
        home = inside.argmax(1)  # where most of each published group went
        joined = {int(c): max(np.flatnonzero(home == c), key=lambda g, c=c: inside[g, c]) for c in set(home)}
        with_whom = [own if c == home[own] else joined.get(int(c), "-") for own, c in zip(group, again, strict=True)]
        rows.append("".join(map(str, with_whom)))
    return {"runs": rows}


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
    together, landed, merged, found, each = reruns(traits, group)
    flat = squareform(apart.astype(float))
    tree = optimal_leaf_ordering(linkage(flat, "average"), flat)
    data = {
        "traits": TRAITS,
        # name, the 16 traits, kind, place on the map, group; then, over the reruns, the percentage in which it
        # lands with most of its own group, the other group it most lands with instead, and that group's percentage
        "animals": [
            [name, "".join(map(str, row)), int(k), round(float(x), 1), round(float(y), 1), int(g), *often]
            for name, row, k, (x, y), g, often in zip(
                names, traits, kind, spot, group, sure(landed, group), strict=True
            )
        ],
        "space": np.round(space, 1).tolist(),
        "percent": percent,
        "tree": [[int(a), int(b), round(float(h), 2)] for a, b, h, _ in tree],
        "leaves": [int(i) for i in leaves_list(tree)],
        "borders": borders(spot, group),
        "regions": signs(spot, group),
        "named": names_that_fit(names, spot),
        "scales": scales(),
        "reruns": RERUNS,
        "doubt": doubtful(spot, together),
        # two published groups, and the percentage of reruns in which they are one group: a fifth of them or more
        "merged": sorted(
            ([a, b, round(100 * merged[a, b])] for a in range(len(REGIONS)) for b in range(a) if merged[a, b] >= 0.2),
            key=lambda pair: -pair[2],
        ),
        "found": sorted(found.items()),  # how many groups, and in how many reruns
    }
    assert len(names) == 100
    (HERE / "animals.json").write_text(json.dumps(data, separators=(",", ":")) + "\n")
    others = other_maps(apart, spot, group)
    (HERE / "runs.json").write_text(json.dumps(others, separators=(",", ":")) + "\n")
    (HERE / "borders.json").write_text(json.dumps(each_runs_borders(spot, each), separators=(",", ":")) + "\n")
    (HERE / "groups.json").write_text(json.dumps(each_runs_groups(group, each), separators=(",", ":")) + "\n")
    for k in range(group.max() + 1):
        print(k, (group == k).sum(), Counter(kind[group == k].tolist()), [names[i] for i in np.flatnonzero(group == k)])
    order = np.argsort(-alike[names.index("tortoise")], kind="stable")[1:4]
    print("components, % of the variation:", percent)
    print("tortoise:", [(names[i], int(alike[names.index("tortoise"), i])) for i in order])
    print("reruns, by the number of groups:", data["found"])
    print(
        "groups that are one group in a fifth of the reruns or more:",
        [(REGIONS[a], REGIONS[b], p) for a, b, p in data["merged"]],
    )
    least = sorted(range(len(names)), key=lambda i: data["animals"][i][6])[:12]
    print("least sure:", [(names[i], *data["animals"][i][6:]) for i in least])
    print("borders, edges by percentage:", {p: d.count("M") for p, d in data["doubt"].items()})
    moved = np.hypot(*(np.array(others["runs"]).reshape(OTHER_MAPS, -1, 2) - spot).transpose(2, 0, 1))
    print(f"other maps: {others['whole']} of {OTHER_MAPS} split no group")
    print(f"other maps: an animal lies a median of {np.median(moved):.0f} from its place")
