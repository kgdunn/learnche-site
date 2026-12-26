---
title: Same performance, different operating point
date: 2026-07-13
tags: [design of experiments, model inversion, product design]
original:
  site: Medium
  url: https://kgdunn.medium.com/same-performance-different-operating-point-6dffd728d3d9
---

Not surprisingly, many processes can produce the same product under different conditions. We like this. It is what we call flexibility.

As an example, imagine a system where the outcome is a color curve, given by 10 correlated numbers. But a key compound that produces this color is too expensive and needs to be replaced; there are 5 candidates that are close, but not drop-in replacements. We can tune 4 process parameters to compensate.

<figure>

![Colour depth over time for the incumbent compound A, the target, and five candidate compounds whose curve tails fan out. Running the model backwards goes from the goal to the settings of four dials: concentration and pH, easy to change; co-solvent and temperature, hard to change.](figures:doe/colour-hero.png)

</figure>

The general aim is “how do we compensate the other process settings in a different way to the current baseline to achieve a desired result”.

The example here is with chemistry and colors, but we see this in different guises all the time. Tasting panels, petrochemicals, fine chemicals, biotechnology, and so on.

You could start twisting knobs at random. **Please don’t.** This is exactly what design of experiments is for: a small, deliberate set of runs that squeezes the most learning out of the fewest experiments. And it is a tool that shows **where** you should augment your knowledge if you have prior information.

In our example we’ve added all the features you commonly encounter:

- Four continuous variables: two of which are hard to change (temperature and co-solvent) next to two others that are easy to change per experiment (pH and concentration).
- A categorical “which compound” factor with six levels, where the textbook examples usually have just two.
- The need to later investigate other compounds should these 5 new alternatives not succeed.
- A response curve of 10 points per experiment.
- The choice of several design options, such as factorial, optimal designs, and response surface designs.
- And a budget of course. About 60 to 70 experiments max.

Everything is a trade-off. Do you want the design that pins down each effect most precisely, or the one that predicts best across the whole operating range? Sixty runs or forty-eight? There’s no free lunch: each design wins on its own scorecard.

| Design | ↑ D-eff | ↓ Average prediction variance | ↑ G-eff | ↓ FDS median | ↓ FDS max |
|---|--:|--:|--:|--:|--:|
| I-optimal, n = 60 | 58.9 | 0.410 | 40.5 | 0.39 | 1.65 |
| I-optimal, n = 48 | 54.5 | 0.600 | 26.9 | 0.55 | 3.10 |
| D-optimal, n = 60 | 68.3 | 0.625 | 62.2 | 0.62 | 1.07 |
| D-optimal, n = 48 | 63.9 | 1.49 | 30.5 | 1.47 | 2.74 |

<figure>

![Fraction-of-design-space curves for the four designs: the I-optimal design at 60 runs has the lowest scaled prediction variance over most of the region.](figures:doe/colour-fds-curves.png)

<figcaption>Fraction-of-design-space curves: the fraction of the region (horizontal) whose scaled prediction variance is at or below a given level (vertical).</figcaption>
</figure>

The winner isn’t the biggest number in the table; it’s the design that matches what you’re actually trying to do. We care about predicting and comparing color across the whole range, so we take the I-optimal design, with 60 runs, knowing we’re giving a little away on the other columns. It is always a trade-off. [This chapter](https://learnche.org/pid/design-analysis-experiments/judging-and-comparing-designs) goes into how to interpret the table.

## The plot twist

What I did not expect while working on this was that the choice of how you represent the compound in the model impacts the result. It sounds like bookkeeping, but it is not.

There are several standard ways to encode six compounds as numbers, called ***codings***. They all describe the same six compounds. And yet the coding you pick can change which candidate looks reachable, and can even mark a perfectly innocent compound as a weird outlier.

## The false alarm

The first model flagged compound F as an outlier. In a real project that’s the moment someone says “drop F, it’s misbehaving,” and moves on.

Except F wasn’t misbehaving. F just happened to land in the far corner of the math, every time. Rewriting the model but flipping the coding made A the outlier. With yet a different coding the outliers disappeared entirely.

The lesson is clear: rewrite the model a different way to validate your answer, and always verify it in the raw data. F, as it turns out, was one of the best matches in the whole set, and it was nearly discarded over a bookkeeping quirk.

## Running the model backwards

Now the fun part. Instead of asking “what color does this candidate give at these settings?”, we ask the reverse: “what settings would make this candidate mimic the desired color profile?” That’s ***model inversion***: running a model backwards, going from the goal back to the input parameters that could get you there.

And because this whole study was simulated, we did something you rarely get to do in real life: we knew the true answer, and could check the recipes the model predicted.

The payoff came in two parts. First, finding compound B as the closest match, within statistical noise, and a close backup should compound B be ruled out on other grounds (lab handling convenience, procurement, legal issues, etc).

Second, the four knobs move the height of the color curve, but not its drifting tail. This is invaluable knowledge (design rules, uncovered). The shape is baked into the molecule. So if a candidate’s curve has the wrong shape, no amount of knob-twiddling will fix it. You can make the color deeper or shallower, but you cannot make a drifting curve not drift.

<div class="demo" data-demo="match-curve.js">
<p>Interactive figure: four dials and a candidate compound, to match a target curve. It needs JavaScript.</p>
</div>
<p class="demo-caption">The simulation behind the case study, without measurement noise. The dashed curve is
the target: the incumbent, compound A, with every dial at its middle. Choose a candidate and move the four
dials, or run the model backwards. Compound B comes within half the measurement noise of the target. D and E
do not, whatever the settings. Run the model backwards more than once: the dials move to other settings,
and the curve stays where it is.</p>

Since it is all expressed as an optimization, you can add and remove constraints. Let the inverted recipe explore out into spaces away from the model, just as a look-see to find out what can be achieved. Spoiler: it couldn’t reach the target for every chemical.

## The seventh reagent

Just as everyone’s ready to sign off, your subject matter expert uncovers a seventh candidate from a late literature search. Start the whole study over?

No. You already know how the chemicals and parameters interact with the curve. All you need are a few more anchoring points to add knowledge to the model about compound G.

Borrow everything from the first sixty runs, and in the full case study we show how to pick between 4 to 8 new runs.

Classic augmentation using designed experiments.

## The takeaways

- Choosing a design is a trade-off, so pick the one that fits your goal.
- How you encode a category can change your answer; never exclude something on a single coding.
- When you’re matching a target, you have degrees of freedom, and not everything is captured by numbers. All roads lead to Rome, but some are more scenic, convenient, cheaper, faster, … it’s a trade-off.

The whole case study runs end to end in open-source Python, and every number and figure regenerates from committed scripts. If you want the actual machinery, the design, the model, the inversion, and exactly why the coding matters, it’s all written up in my [free book here](https://learnche.org/pid/product-development-product-improvement/mixed-level-profile-case-study) (brace yourself, it’s a long read).
