---
title: How to visualize similarity?
date: 2026-12-28
summary: How can one visualize something as abstract as "(dis)similarity"? Ten ways, all shown on the same
  hundred animals.
tags:
- visualization
- similarity
- data science
sections: [Shape, Color, Textures, Labels, Size, Proximity, Lines, Heatmap, Boundaries, Animation, Combinations]
---

What does strong similarity look like? Or how can you visualize that 3 objects are similar to each other, but different from another group of 5?

Similarity metrics are fairly intangible. Visualizing similarity is about turning this into an intuitive understanding for a subject matter expert, without additional mental load.

So a helpful similarity visualization should clearly reveal the things that belong together, set them apart from those that are distinctly different, and highlight outliers: items that are extremely different.

Off the top of your head, you might guess that color and closeness are important ways to show similarity. Coloring things alike and plotting them close together are fairly standard signals that need no explanation.

**But which other possibilities exist to convey similarity? Let's look at 10(!) different ways.** When reading these, consider which of them are also effective at highlighting dissimilarity, as that is often as important as showing similarity itself.

The table lists 10 ways: what each shows, and where it goes wrong. It uses three words. A **trait** is one property of an item, such as whether an animal has feathers. A **pair** is two items, and how alike they are over all their traits. A **group** is a set of items that belong together.

| Way | What it shows | Main pitfall | Rank |
|---|---|---|:-:|
| [1. Shape](#1-shape) | **Trait**, comfortably usable for about 6 categories | Small or overlapping markers look alike | G |
| [2. Color](#2-color) | **Trait**, comfortably usable for about 8 categories, or on a scale; **pairs**, against one chosen item | Not every reader sees every color | B |
| [3. Textures or icons](#3-textures-or-icons) | **Trait**, comfortably usable for about 4 categories | Needs large markers, and soon looks busy | C |
| [4. Labels](#4-labels) | **Trait**, any number of them, and the closest **pairs**, for one item at a time | Shows nothing until the reader clicks, hovers or taps. Cluttered if labels shown by default. | - |
| [5. Size](#5-size) | **Trait** or **pairs** on a scale, read roughly | Area is underestimated, and large markers cover small ones | H |
| [6. Proximity](#6-proximity) | **Pairs**, all at once | No flat map keeps every distance | A |
| [7. Lines](#7-lines) | **Pairs**, the strongest only | Clutter: 100 items have 4950 pairs | D |
| [8. Heatmap](#8-heatmap) | **Pairs**, every one of them | Needs a good order of its rows, and room: 100 items take 10 000 cells | F |
| [9. Boundaries and shading](#9-boundaries-and-shading) | **Groups**, at one level of detail | A hard divide, even if an item can belong in two groups simultaneously. The shading's colors compete with those of the markers. | E |
| [10. Temporal animation](#10-temporal-animation) | **Groups**, built up step by step | The reader must remember what came before | - |

<p class="sources">Rank: how accurately a reader tells groups apart with each way, from A (best). The order is that of
J. Mackinlay (1986), "Automating the Design of Graphical Presentations of Relational Information",
<a class="doi" href="https://doi.org/10.1145/22949.22950">doi:10.1145/22949.22950</a>. He reasoned it from experiments such as
those of Cleveland and McGill (see way 5); it was not tested as a whole. Labels and animation are not in his order, and the
heatmap is ranked by the shade of its cells. For reading a number the order differs: there, size comes before color.</p>

## 1. Shape

Squares, circles, stars... shapes (or markers) can be assigned to a categorical variable: the same shape per category. One expects objects visualized with the same marker are from the same category, and therefore have something in common. Mammals, birds and fish for example each have their own marker. Use a distinctive marker (e.g. an empty star) for highlighting outliers.

<div class="demo" data-demo="animals.js" data-cue="shape">
<p>Interactive figure: a hundred animals as markers, whose shape gives the kind of animal. It needs JavaScript.</p>
</div>
<p class="demo-caption">The same 100 animals return in every figure. They come from the
<a href="https://doi.org/10.24432/C5R59V">Zoo data set</a> (R. Forsyth, CC BY 4.0), which gives 16 traits of each:
the number of legs, and 15 answers of yes or no, such as "feathers" and "lives in water". Two animals are as alike as the
number of traits on which they match. A shared "no" counts as a match: two animals without feathers are alike in that
trait. The data set also puts each animal in one of seven classes: they are the five
kinds of animal here, with the reptiles and amphibians as one kind, and the animals without a backbone as one. The kind
plays no part in how alike two animals are. The Python code that prepares the data for every figure, and the code of the
figures, are <a href="https://github.com/kgdunn/learnche-site/tree/main/content/posts/how-to-visualize-similarity">on
GitHub</a>.</p>

<p class="sources">References: A. Z. Wang and others (2026), "Characterizing Visualization Perception with Psychological
Phenomena: Uncovering the Role of Subitizing in Data Visualization", <a class="doi" href="https://doi.org/10.1109/TVCG.2025.3634807">doi:10.1109/TVCG.2025.3634807</a>;
C. Tseng and others (2025), "Shape It Up: An Empirically Grounded Approach for Designing Shape Palettes",
<a class="doi" href="https://doi.org/10.1109/TVCG.2024.3456385">doi:10.1109/TVCG.2024.3456385</a>.</p>

## 2. Color

We mentioned it above but color can also be more nuanced. Picking discrete colors (e.g. [from matplotlib](https://matplotlib.org/stable/users/explain/colors/colormaps.html#qualitative)) can be mapped to categories. However colors can also lie on a continuous scale (e.g. income: low as blue and high as yellow) to designate a sliding scale of similarity. If many points are to be visualized then also apply transparency (alpha) to provide a layered effect. A color that is noticeably distinct can be used to show unusual items.

<div class="demo" data-demo="animals.js" data-cue="color">
<p>Interactive figure: the same animals, colored by kind, or by how alike they are to one of them. It needs JavaScript.</p>
</div>
<p class="demo-caption">Color used both ways: five colors for the same five kinds of animal as in the first figure, and color as a scale. The scale comes
in three color maps that were made for showing numbers: <a href="https://www.fabiocrameri.ch/colourmaps/">batlow</a>
(F. Crameri), <a href="https://bids.github.io/colormap/">viridis</a> (S. van der Walt and N. Smith) and
<a href="https://doi.org/10.1371/journal.pone.0199239">cividis</a> (J. Nuñez and others). Each runs in even steps
from dark to light, and can also be read by people who do not see every color. On the scale, tap any animal to see
which others resemble it.</p>

<p class="sources">Reference: C. Tseng and others (2023), "Measuring Categorical Perception in Color-Coded Scatterplots",
<a class="doi" href="https://doi.org/10.1145/3544548.3581416">doi:10.1145/3544548.3581416</a>.</p>

## 3. Textures or icons

While not often used, the same shape, but with a different texture or an icon embedded in the shape could add another layer, or channel, of nuance and information. Different cross-hatched fills can provide insight into another categorical level. For example the species is indicated by marker shape, while the subspecies with a textured fill or pictogram.

<div class="demo" data-demo="animals.js" data-cue="texture">
<p>Interactive figure: the same animals, with stripes for those that fly and dots for those that live in water. It needs JavaScript.</p>
</div>

<p class="sources">Reference: T. He and others (2023), "Design Characterization for Black-and-White Textures in
Visualization", <a class="doi" href="https://doi.org/10.1109/TVCG.2023.3326941">doi:10.1109/TVCG.2023.3326941</a>.</p>

## 4. Labels

Even with only the three techniques above, one can imagine that soon a complex legend is needed to make the plot interpretable. But dynamic labels can help here. Hovering over the marker should reveal a popup with not only the name of the item, but also the color, shape and texture. In the illustration we give an example.

<div class="demo" data-demo="animals.js" data-cue="labels">
<p>Interactive figure: a popup that names one animal, explains its marker and lists the three animals most like it. It needs JavaScript.</p>
</div>
<p class="demo-caption">The popup also names the three animals most like the one you point at, with the number of the 16
traits they share: similarity in numbers, for one item at a time. An outlier shows there too: the closest match of the
scorpion shares only 12 traits. For scale: 91 of the 100 animals have a match on 15 or more traits, and an average
pair of animals matches on 9.5.</p>

A label can also be always on, or be combined with proximity to name a whole cluster: see [9. Boundaries and shading](#9-boundaries-and-shading).

## 5. Size

Another variant of color is marker size. This is useful when numerical similarity is on a continuous scale between some minimum and maximum marker size. This is certainly one to use sparingly as markers can quickly overlap. Also, there is a nonlinearity here: increasing the radius of a circle increases its area by a quadratic amount. Is the human eye picking up that scaling, and can it even make a distinction of similar sizes when markers are far apart?

<div class="demo" data-demo="circles.js">
<p>Interactive figure: two tests of how well you judge the size of a circle. It needs JavaScript.</p>
</div>
<p class="demo-caption">Two tests of how well the eye judges size. Check your answer to see what you made, and why
it is hard.</p>

If size and color are used together one gets a cleaner visualization. Take a look at any [Google Maps](https://maps.google.com/) page: the roads for highways are thicker (logically!) and darker, while thinner and lighter lines are used for suburban roads. This combination of size and color provides an intuitive clustering, so intuitive you've probably never realized your brain is picking that out without prior explanation. That is the sort of visualization to aim for.

<p class="sources">References: J. J. Flannery (1971), "The Relative Effectiveness of Some Common Graduated Point Symbols in
the Presentation of Quantitative Data", <a class="doi" href="https://doi.org/10.3138/J647-1776-745H-3667">doi:10.3138/J647-1776-745H-3667</a>;
W. S. Cleveland and R. McGill (1984), "Graphical Perception: Theory, Experimentation, and Application to the Development
of Graphical Methods", <a class="doi" href="https://doi.org/10.1080/01621459.1984.10478080">doi:10.1080/01621459.1984.10478080</a>.</p>

## 6. Proximity

Here again the theory of maps helps make something easy to see. Things drawn close together have an intuitive similarity. Algorithms like UMAP and t-SNE help take similarity metrics from higher dimensions down to lower 2D or 3D projections, while keeping close neighbors close. Use these methods to pre-calculate your (x,y,z) plotting coordinates for the markers, then apply judicious use of color, shape and size to add categorical nuance. Also place outliers just a bit further away from everything else, but not necessarily proportionally further, and say so in the caption.

<div class="demo" data-demo="animals.js" data-cue="proximity">
<p>Interactive figure: the animals move from random places to a map where like stands beside like, in two or in three dimensions. It needs JavaScript.</p>
</div>
<p class="demo-caption">The 2D map comes from t-SNE: close matches stay close, but the distance between two far-apart
clusters says little. The 3D map shows three principal components (PCA), where the large distances do count, and the third takes the
explained variation from 55% to 68%. So the two buttons differ in method as well as in the number of dimensions. In both, the markers are eased apart so that none overlap. t-SNE starts from random
places, so each run draws another map: this one was picked from 24 runs, because it keeps every group of way 9 in one piece.
Press "Other runs" to see 60 more.</p>

<p class="sources">References: L. van der Maaten and G. Hinton (2008), "Visualizing Data using t-SNE",
<a href="https://www.jmlr.org/papers/v9/vandermaaten08a.html">Journal of Machine Learning Research 9, 2579-2605</a>;
M. Wattenberg and others (2016), "How to Use t-SNE Effectively", <a class="doi" href="https://doi.org/10.23915/distill.00002">doi:10.23915/distill.00002</a>.</p>

## 7. Lines

Connecting markers which are similar helps tie points together which might be further apart. Again another layer of interpretation can be added by making these lines thicker (higher degree of similarity) or using distinct colors (red for molecular similarity and blue for performance similarity) or even textures: dashed vs solid lines. The right balance must be sought though to avoid cluttering with lines that connect things far away. Lines usually connect only two items, while shapes or use of proximity convey far denser information.

<div class="demo" data-demo="animals.js" data-cue="lines">
<p>Interactive figure: lines between animals that match on most traits, and a slider that adds more of them. It needs JavaScript.</p>
</div>
<p class="demo-caption">The more traits two animals have in common, the thicker their line. Tap an animal for its own lines only:
the dolphin's run to the seals and to the fish. An outlier is an animal that few lines reach, or none.</p>

<p class="sources">Reference: M. Ghoniem and others (2005), "On the Readability of Graphs Using Node-Link and Matrix-Based
Representations: A Controlled Experiment and Statistical Analysis", <a class="doi" href="https://doi.org/10.1057/palgrave.ivs.9500092">doi:10.1057/palgrave.ivs.9500092</a>.</p>

## 8. Heatmap

A heatmap gives every item a row and a column, and the color of a cell shows how similar its two items are. Every pair is visible at once, but the order of the rows and columns decides what you see: another order can tell a different story, as Mike Bostock's [matrix of the characters in Les Misérables](https://bost.ocks.org/mike/miserables/) shows. Unusual observations can remain static at the bottom right, slightly separated from the rest, to indicate their unusualness, with a caption that says so.

Use your finger or mouse to glide over the heatmap. Try different combinations of traits to cluster by.

<div class="demo" data-demo="animals.js" data-cue="heatmap">
<p>Interactive figure: a square with a row and a column for each animal, colored by how many traits two animals share, and buttons that change the order of the rows. It needs JavaScript.</p>
</div>
<p class="demo-caption">Each order tells its own story. Once you have picked a cell, the last button orders all animals by
how much they are like the animal of its row.</p>

<p class="sources">References: L. Wilkinson and M. Friendly (2009), "The History of the Cluster Heat Map",
<a class="doi" href="https://doi.org/10.1198/tas.2009.0033">doi:10.1198/tas.2009.0033</a>; M. Behrisch and others (2016), "Matrix Reordering Methods for Table and Network Visualization",
<a class="doi" href="https://doi.org/10.1111/cgf.12935">doi:10.1111/cgf.12935</a>.</p>

## 9. Boundaries and shading

Back on the map, you could sketch a border or boundary around markers that cluster together. Once more the theory of maps helps highlight this concept by looking at how a mapping app starts to show country borders as you zoom out. It is also a good insight that drawing such borders makes no sense when at a detailed zoom level.

<div class="demo" data-demo="animals.js" data-cue="boundaries">
<p>Interactive figure: a map of the animals with borders that appear as you zoom out. It needs JavaScript.</p>
</div>
<p class="demo-caption">Each run of the boundary discovery algorithm has a random start. It is the
<a href="https://en.wikipedia.org/wiki/Louvain_method">Louvain</a> algorithm: every animal starts as its own group, and
clusters are formed by joining close matches in a random order; here each run also draws the 16 traits and the settings
anew. Run it 500 times, and you can show consistent borders with darker and thicker lines.</p>

As with boundaries, distinctly colored backgrounds can be used to subtly indicate the elements drawn over that common background color belong together in some way. Graph algorithms like the [Leiden](https://en.wikipedia.org/wiki/Leiden_algorithm) or the [Louvain](https://en.wikipedia.org/wiki/Louvain_method) clustering can be used to discover regions to be colored. Outliers can receive their own detached region, labeled and colored.

<div class="demo" data-demo="animals.js" data-cue="shading">
<p>Interactive figure: the names of the animals over clouds of color, one for each group that an algorithm found. It needs JavaScript.</p>
</div>
<p class="demo-caption">These are not the seven classes of the data set, and their names are mine, given after the fact.</p>

## 10. Temporal animation

With a human-controlled slider, or an uncontrolled video sequence, the plotted elements can be drawn sequentially. [Force-directed](https://en.wikipedia.org/wiki/Force-directed_graph_drawing) physics models that animate clustering are also helpful to understand groupings. For example, the strongest clustering items are shown first, and successively weaker elements are layered around them after. This creates an impression of similarity.

You can also imagine an interface with a slider that adjusts thresholds in an underlying but hidden dendrogram model. As the slider goes deeper into the tree structure it sequentially reveals more items, their connections and proximity. Color, labels and shading can add layers of secondary information.

<div class="demo" data-demo="animals.js" data-cue="animation">
<p>Interactive figure: a slider that splits the animals into more and more groups, down a hidden tree. It needs JavaScript.</p>
</div>
<p class="demo-caption">The tree is built from the 16 traits. It files the tortoise with the mammals, where the boundaries and
the shading had it land up in the cluster with the birds: an animal between two clusters goes either way. A good
visualization shows that ambiguity. An outlier splits off early: from 5 groups on, the scorpion stands alone.</p>

<p class="sources">References: B. Tversky and others (2002), "Animation: can it facilitate?",
<a class="doi" href="https://doi.org/10.1006/ijhc.2002.1017">doi:10.1006/ijhc.2002.1017</a>; G. Robertson and others (2008), "Effectiveness of Animation in Trend Visualization",
<a class="doi" href="https://doi.org/10.1109/TVCG.2008.125">doi:10.1109/TVCG.2008.125</a>.</p>

## Combinations

Combinations of these 10 techniques can be used to great effect. So do not force-feed the viewer the message using most of them. Rather use a few of them to emphasize an unexpected similarity.

<div class="demo" data-demo="animals.js" data-cue="all">
<p>Interactive figure: ten switches over the same hundred animals, each for a way that can be laid over the others. It needs JavaScript.</p>
</div>

What about dissimilarity and outliers? Proximity and lines show them best: a large distance on the map, or no line at all. The scorpion is the outlier among these animals: no other animal matches it on more than 12 of the 16 traits, so it stands alone on the map and is the last animal that a line reaches. A boundary hides this, because the scorpion still falls inside one of the seven countries.

We're at the cusp of an age where AI prompts conjure up working code. So it is helpful to have a deeper understanding of **why** these similarity visualizations work, and exactly what to request when prompting.

*Thank you to Oh-hyeon and Wiktor for reviewing this article.*

<p class="sources">General references: for shape, color, texture and size, J. Bertin (1983), "Semiology of Graphics:
Diagrams, Networks, Maps" (in French, 1967), with an extract at <a class="doi" href="https://doi.org/10.1002/9780470979587.ch2">doi:10.1002/9780470979587.ch2</a>;
for proximity, lines, boundaries and shading, J. Wagemans and others (2012), "A Century of Gestalt Psychology in Visual
Perception: I. Perceptual Grouping and Figure-Ground Organization", <a class="doi" href="https://doi.org/10.1037/a0029333">doi:10.1037/a0029333</a>.</p>
