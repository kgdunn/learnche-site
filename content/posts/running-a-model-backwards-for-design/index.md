---
title: Running a model backwards for design
date: 2026-07-30
tags: [product design, latent variable models, model inversion]
original:
  site: Medium
  url: https://kgdunn.medium.com/running-a-model-backwards-for-design-6e15e5b986d0
---

Every model you fit points one way. Measurements go in, a prediction comes out. Give it the acid content of a cheese and it answers the question: “*what will this taste like?*”

Turn it around and you get an answer to an extremely powerful question: “*what should I do to make it taste like this?*”

That reversal has a name, **model inversion**, and it goes back to Jaeckle and MacGregor in 2000 (reference below). It works. Surprisingly you don’t get one recipe, you get a whole continuum of them.

## One target, many recipes

Ask a fitted model for the inputs that give a chosen quality and it hands you a whole line of recipes. Every point on that line is a different set of inputs, and every point predicts what you asked for.

Picture that output prediction as a hill standing over the space of your inputs. Some directions take you uphill quickly. Asking for a specific output is like asking to stand at a specific height. But at that height is a contour line. Walk along the contour and your coordinates change while your altitude does not. Different inputs, same predicted result.

<figure>

![Each dot is a cheese. The orange line holds every set of inputs the model says will give the same predicted taste.](figures:pls/pls-model-inversion-null-space.png)

<figcaption><em>Each dot is a cheese. The orange line holds every set of inputs the model says will give the same predicted taste.</em></figcaption>
</figure>

In the cheddar-cheese example from the book [see link below], 18.3% of everything that varies in the three inputs - acetic acid, hydrogen sulfide and lactic acid - moves you along that contour and doesn’t change the predicted taste. That variation is systematic and repeatable, well beyond anything measurement noise would account for, and it has no bearing on the outcome.

<div class="demo" data-demo="null-walk.js">
<p>Interactive figure: moving along the null space changes the three inputs and leaves the predicted taste where it was. It needs JavaScript.</p>
</div>
<p class="demo-caption">The cheddar-cheese model from the book. Each dot is a cheese, and each line joins
the points that predict one taste. Move the handle along the ochre line: three different recipes at every
step, and a predicted taste of 20.9 throughout. Move it across the lines and the taste changes at once.
Each bar spans the range of that input in the cheeses used to build the model.</p>

This is worth having for two reasons. It tells you what you do **not** have to control tightly. And it means the model has handed you a choice: many recipes reach the same target, so you can *make additional choices based on safety, costs, whichever raw material you can actually get this week, alternatives suited to regional preferences and regulations, process robustness, and so on*. Aspects not taken into account during the original model-building stage now come to light.

## Two fields found it, and gave it two names

People inverting models to design products called that freedom the ***null space***.

Chemometricians had arrived at the same place from an unrelated direction. They wanted models that were easier to read, so they separated the inputs into the part that drives the response and the part that does not, and called the second the ***orthogonal space***. For them it was filtered out to tidy the model up.

It is the same space. García-Carrión and co-authors proved it last year for a single response. One piece of geometry, discovered twice by two communities solving two different problems, one of them filtering out what the other was designing with.

## Stepping it up: turn it into a specification

Change a single target into a range and the contour sweeps out a region instead: the set of all inputs you would accept. That is what a (multivariate) specification is.

It is how you judge an incoming lot of raw material, transfer a product to another site, or state a design space.

So write that region down the way specifications are usually written, as an acceptable range for each input.

<figure>

![The specification region, and the box of three ranges around it](figures:pls/pls-specification-region.png)

<figcaption>The specification region, and the box of three ranges around it</figcaption>
</figure>

The region is a thin slanted slice. A list of ranges describes the box around it. In the cheese example, every one of the eight corners of that box sits inside all three ranges; however, not one of them is a cheese you would accept.

Most would taste outside the window you specified. The rest would taste fine, but are multivariately inconsistent with the training data, so the model has no evidence about them. Showing once again that with multivariate systems, the process moves within a smaller embedded subspace.

## One realization of many

Equally interesting is to refit the model many times, bootstrap style. The refits agree closely on where the design sits. Where they disagree is on exactly which direction the line runs through it, typically by about twenty degrees.

<figure>

![The null space from each of 2000 refits of the model](figure-03.jpeg)

<figcaption>The null space from each of 2000 refits of the model</figcaption>
</figure>

So next time, take a walk along your contours, but recognize it is just one realization of many potential options.

## Read the chapter

The worked example, the geometry, the specification region and the uncertainty analysis are written up in full, with every figure reproducible from the code in the text: [Using a PLS model backwards: model inversion and the null space](https://learnche.org/pid/latent-variable-modelling/projection-to-latent-structures/pls-model-inversion-and-the-orthogonal-space)

**PLS.invert()** and the **OPLS** estimator are in the free Python library: [process-improve](https://pypi.org/project/process-improve/).

### References

C. M. Jaeckle and J. F. MacGregor, “[Industrial applications of product design through the inversion of latent variable models](https://literature.learnche.org/item/180/industrial-applications-of-product-design-through-the-inversion-of-latent-variable-models)”, Chemometrics and Intelligent Laboratory Systems, 50 (2000): 199–210.

S. García-Carrión, F. Sartori, J. Borràs-Ferrís, P. Facco, M. Barolo and A. Ferrer, “On the equivalence between null space and orthogonal space in latent variable regression modeling”, Journal of Chemometrics, 39 (2025): e70057. doi:[10.1002/cem.70057](https://doi.org/10.1002/cem.70057) (open access).
