---
title: A trade-off table for OMARS designs
date: 2026-10-06
summary: A fractional factorial table shows resolution against runs. Building the same table for definitive
  screening and OMARS designs has unexpected twists, such as 4 factors needing 21 runs to fit a model of 15 terms.
tags:
- design of experiments
- experimental design
- statistics
original:
  site: LinkedIn
  url: https://www.linkedin.com/feed/update/urn:li:share:7513143501614936064/
image: thumbnail.png
---

I've been fascinated by definitive screening and OMARS designs since I first learned about them in the work of Peter Goos and Jose Núñez Ares.

There is a beautiful continuity from the DSD, through OMARS, up to Box-Behnken designs. Once you see that, you want to also see what is being traded off, the way a fractional factorial table shows resolution against runs.

Building that table for quadratic models has some unexpected twists. Resolution can't be the cell entry: in an OMARS design the main effects are clean at every size. D- or I-optimality seem reasonable, but they mostly restate the run count. Power needs an effect size and differs by type of term. The degree of entanglement between coefficients, counterintuitively, may sometimes get worse when you add runs.

<div class="demo" data-demo="cell-entry.js">
<p>Interactive figure: one column of the table, for three factors, and what each candidate would print in its cells. It needs JavaScript.</p>
</div>
<p class="demo-caption">What should a cell say? Pick a candidate, and one column of the table fills with it: three factors,
from 9 runs to all 27 points of the cube. Each number is the best that any OMARS design of that size reaches, with one
centre run. DSD and BBD mark the sizes of the definitive screening and Box-Behnken designs.</p>

A [new book section](https://learnche.org/pid/design-analysis-experiments/omars-designs) and [source code](https://github.com/kgdunn/process-improve) explores nine metrics, with a [case study](https://kgdunn.github.io/process-improve/user_guide/case_studies/design-analysis-experiments/screen-then-optimise.html), that puts a number on the loss when you choose fewer runs.

Each cell in the table shows the possible fit, and the spare runs left to test it. There are surprises: with four factors the full quadratic model has 15 terms, but you need 21 runs to estimate them at all, not the bare minimum of 15. So you do need some metrics and source code to help choose between designs.

<div class="demo" data-demo="staircase.js">
<p>Interactive figure: the trade-off table. Each cell says which model its runs can fit, and how many runs are left over. It needs JavaScript.</p>
</div>
<p class="demo-caption">The table. Tap a cell to see why it says what it says. Each dot is a run, and each square is a term that
the runs must tell apart: first the intercept, then the quadratics and the interactions. An ochre outline marks the
smallest design in each column that fits the full model.</p>

The table and its cells come with the code, and run here in your browser:

```python run
from process_improve.experiments import get_omars_trade_off_table_entry, omars_trade_off_table

table = omars_trade_off_table(anchors=True)  # prints it, and returns it as a DataFrame

# Four factors: the full quadratic model has 15 terms.
for runs in (15, 19, 21):
    cell = get_omars_trade_off_table_entry(runs, 4, display=False)
    print(runs, cell.tag, cell.error_df)
# 15 Quad 6
# 19 Quad 10
# 21 Full 6
```
