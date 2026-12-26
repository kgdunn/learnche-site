---
title: 6 designs, 5 factors, 4 candidates, 3 minutes to evaluate them!
date: 2026-06-22
summary: How to compare experimental designs
tags:
- statistics
- design of experiments
- data science
- experiment
sections: [Power, Precision, Prediction]
original:
  site: Medium
  url: https://kgdunn.medium.com/6-designs-5-factors-4-candidates-3-minutes-to-evaluate-them-08ebbef032ab
---

You’re about to run a designed set of experiments to (screen and) optimize a process. Exciting! But you are confronted with multiple design options. Which design do you pick?

Imagine a response-surface study with **five factors** and a model with **eleven terms**: an intercept, five linear effects, and five pure quadratics, with the two-factor interactions set aside\*.

Several designs could be selected and they come in various formats:

- The **Box-Behnken** design uses 46 runs.
- A **face-centered central composite** design uses 32, while
- an **OMARS** (Orthogonal Minimally Aliased Response Surface) design could use 25, and
- the **DSD** (Definitive Screening Design) only 13.

\*Some might find the level of detail unsatisfying in this short post. The [fully worked out explanations](https://learnche.org/pid/design-analysis-experiments/judging-and-comparing-designs) are in my book chapter though, together with a [full comparison](https://learnche.org/pid/design-analysis-experiments/comparing-design-families). And read on to the end below for a bonus.

The interesting part is that the order you might rank these four designs in depends entirely on which number you compare them by, and two perfectly standard metrics will flip that order exactly.

But wait a second, “*you only mentioned four response-surface designs, not the promised six!*”. The full and fractional two-level factorial are considered, but cannot fit this model at all: at two levels every quadratic term’s column equals one, and at a center point it equals zero, so all five quadratic columns become identical and the eleven-term model collapses to rank seven. Centre runs help though, supplying an estimate of the noise variance, residual degrees of freedom, a drift check, and ability to test overall curvature, but they cannot separate the five quadratics.

That single curvature signal is the cue to add axial runs, which is how candidate 2, the face-centered composite design was inspired. So having eliminated those two factorial designs, we are down to four full-rank candidate designs which we compare from here onwards.

<div class="demo" data-demo="design-cube.js">
<p>Interactive figure: the design families drawn as runs on a cube, with the variance and the efficiency of each. It needs JavaScript.</p>
</div>
<p class="demo-caption">The same families in three factors, where the runs can be drawn. The model has
seven terms: an intercept, three linear effects and three pure quadratics. The variance is the average
variance of a prediction over the cube, in units of the noise variance, so lower is better. The efficiency
is the D-efficiency, which divides by the number of runs. Fill a 13-run design up to all 27 points: the
variance falls from 0.5 to 0.19, and the efficiency stays between 41% and 44%.</p>

There are 3-Ps: power, precision, and prediction.

## 1. Power

<figure>

![Power to detect both a one-standard-deviation main effect and quadratic effect, for 4 designs on a five-factor model.](figures:doe/power-comparison-six-designs.png)

<figcaption>Power to detect both a one-standard-deviation main effect and quadratic effect, for 4 designs on a five-factor model.</figcaption>
</figure>

Start with power, since detecting a real effect is what the experiment is for. Against an effect of one noise standard deviation at the 5% level, the three run-richer designs all clear a 0.96 chance on a main effect; the thirteen-run definitive screening design sits at 0.42. Curvature is the harder target: the 46-run Box-Behnken design reaches 0.82 on a one-sigma quadratic, the OMARS design 0.53, the composite design 0.32, and the definitive screening design 0.15.

More runs buy more power. One caveat belongs with the DSD’s stark numbers: it is built on an assumption of effect sparsity, not for a saturated eleven-term fit. Its design intent is to project onto the few factors that turn out to be active and estimate their quadratics cleanly, not to test all five quadratics at once with thirteen runs. Held to the full model here, it is being asked for more than it was built to give.

## 2. Precision

There are two D-metrics and both try to capture how precisely we can estimate - jointly (that means, all at once) - all the regression coefficients in the model.

D-efficiency takes the determinant of the [information matrix](https://learnche.org/pid/design-analysis-experiments/optimal-designs), raises it to the power one over the number of coefficients to put it on a per-coefficient scale, and then divides by the run count, reported as a percentage:

$$\text{D-efficiency} = 100\% \times \frac{\left|X^\top X\right|^{1/p}}{N}$$

where $X$ is the model matrix with one row for each of the $N$ runs and one column for each of the $p = 11$ coefficients. That division by run count is the primary message we focus on next.

The unscaled determinant [ranks](https://learnche.org/pid/design-analysis-experiments/comparing-design-families#id3) the Box-Behnken design highest at 14.0, then OMARS at 10.0, the composite design at 8.97, and the definitive screening design lowest at 5.19. Divide that same determinant through by the run count and the order flips: per-run D-efficiency puts the OMARS and the small definitive screening designs on top, at 40.1% and 39.9% respectively, ahead of the Box-Behnken and composite designs that predict better, test better, and detect curvature far better.

The numbers are not wrong, nor contradictory. They answer different questions. Dividing by the run count measures information per experiment; *what is the additional gain eked out of every additional run?*

## 3. Prediction

<figure>

![FDS curves, scaled (per run) on the left, unscaled (sigma-squared units) on the right](figures:doe/fds-plot-six-designs.png)

<figcaption>FDS curves, scaled (per run) on the left, unscaled ($\sigma^2$ units) on the right</figcaption>
</figure>

Scaled prediction variance and the [fraction-of-design-space](https://learnche.org/pid/design-analysis-experiments/judging-and-comparing-designs#the-fraction-of-design-space-fds-plot) (FDS) plot shows how well you can predict. Intuitively one expects that your prediction precision is not the same everywhere. Have you got more runs at the same location? … Better (more precise) predictions. Extrapolating, or moving near the extremes? … Then poorer. The FDS plots help understand that distribution.

On the scaled (or normalized per run) left panel, the thirteen-run definitive screening design’s curve sits among the rest, and its worst-case scaled value (the maximum scaled prediction variance, G) is in fact the second lowest of the four at 13.6, after the OMARS design at 12.7, and against 38.8 for the Box-Behnken design. On the unscaled panel on the right, in real noise-variance units, the order reverses: the definitive screening design’s curve is the highest and the 46-run Box-Behnken design’s the lowest. The two panels are the same designs and differ only in how they put them on a common footing. Adding runs lowers the variance you actually obtain while leaving the per-run (left panel) figure roughly fixed, which is exactly why the two views diverge.

So which metrics do you read?

Read the quantity that matches what you will do with the design. The numbers in real units, average prediction variance (0.18 for Box-Behnken up to 0.71 for the definitive screening design), the summed coefficient variance, and power, all reward the larger design, because that is the precision and detection you obtain at the bench, in the factory or lab.

The “normalized per-run” figures reward spending fewer experiments. Both are legitimate; but they answer different questions. This is the point made in the design literature for the fraction-of-design-space comparison: absolute efficiencies and scaled prediction variance can mislead when designs differ in run size, while power and unscaled prediction variance are the comparisons that hold up across sizes.

<figure>

![Absolute correlation (entanglement) among the model-effect columns for the 4 designs. Lower values are desired.](figures:doe/correlation-colormap-four-designs.png)

<figcaption>Absolute correlation (entanglement) among the model-effect columns for the 4 designs. Lower values are desired.</figcaption>
</figure>

Two practical rules close the loop. First, use D for estimation and I (the average prediction variance over the region) for prediction; they frequently disagree, so choose by what you will do with the fitted model. Second, compare D-efficiency only between designs of the same run count: across different run counts it favors the smaller design, so judge larger against smaller on the quantities that carry real units, namely average coefficient variance, prediction variance, power, and residual degrees of freedom.

A last point keeps this in proportion. The families overlap rather than compete: a composite design built on a resolution-V fraction is itself a strong OMARS design, and a DSD is a special case within the OMARS family, so these sit on a spectrum rather than being disjoint.

<figure>

![The design families on one spectrum: the definitive screening design, then mid-sized OMARS designs, then the central composite and Box-Behnken designs. To the right the number of runs increases; to the left the aliasing among second-order effects increases.](figures:doe/design-spectrum.png)

</figure>

***Modifications within a particular design family change it further still***. For example, add more edge or center points to the base design, or choosing a different variant from the OMARS catalog (there are 41 variants alone for the OMARS design in 4 factors).

What you should take away here is not the ranking process but the method: build the information matrix, and read precision, separability, bias, and power from it [[all details are here](https://learnche.org/pid/design-analysis-experiments/judging-and-comparing-designs)], choosing the comparison that matches the decision in front of you.

**Bonus**

So while preparing this post and expanding my book chapter, it was surprising being unable to find code that evaluates experiments across multiple metrics. So I have added it now to [process_improve](https://kgdunn.github.io/process-improve/user_guide/design_evaluation.html):

```python run
from process_improve.experiments import generate_design, evaluate_design, Factor

factors = [Factor(name=n, low=-1, high=1) for n in "ABCDE"]
design = generate_design(factors, design_type="box_behnken", n_center_points=6)

# Main effects plus pure quadratics (no 2 fi).
model = "A+B+C+D+E+I(A**2)+I(B**2)+I(C**2)+I(D**2)+I(E**2)"

metrics = evaluate_design(
    design,
    model=model,
    metric=["d_efficiency", "fds"],  # try metric="all" for fun
)
print(f"{metrics['d_efficiency']:.2f}")  # 30.52
```

Returns:

```text
{
  'd_efficiency': 30.52,
  'fds': {                    
     'region': 'cuboidal',
     'n_samples': 100000, 
     'include_vertices': True,
     'random_seed': 42, 
     'fds_resolution': None,
     'quantiles': {'0': 0.1106, '0.01': 0.1161, …
                   '0.99': 0.3775, '1': 0.84375},
     'average_prediction_variance': 0.177,
     'max_prediction_variance': 0.84375,
     'scaled_average_prediction_variance': 8.1403,
     'scaled_max_prediction_variance': 38.8125,
  }
}
```

So with that starting attempt … hopefully you are on your way to evaluating and comparing experimental design. More to come here, especially around OMARS designs.
