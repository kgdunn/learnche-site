---
title: "You keep hearing it: run experiments"
date: 2026-11-15
summary: The textbook stops helping once you analyse the results, and the software needs a licence and speaks a
  language of its own. About a year ago, I set out to build something different.
tags:
- design of experiments
- software
original:
  site: LinkedIn
  url: https://www.linkedin.com/feed/update/urn:li:share:7527737723105820672/
image: thumbnail.png
---

So you reach for a textbook and run them. Then you start to analyse the results, and the textbook stops helping. (I can say that. I wrote [one of those textbooks](https://learnche.org/pid/).)

So you reach for a software tool. But it needs a licence, the licence needs a purchase order, and the install needs an IT ticket. And if you get past all that, the software speaks a language of its own.

About a year ago, I set out to build something different:

- Free, and it stays free. No trial that runs out.
- Runs in your browser. Nothing to install, and your data never leaves your laptop. Runs completely offline for moments when you’re offline.
- Plain words. It plans a designed experiment with you, then tells you what your results mean.
- Auditable and credible. Every step in the app is converted to Python code as you go. Building the DoE, the analysis, and visualizations. Copy it, verify it yourself, share it, tweak it, reuse it.

<div class="demo" data-demo="plan.js">
<p>Interactive figure: name what you can change in an experiment, and read the plan in plain words and as Python code. It needs JavaScript.</p>
</div>
<p class="demo-caption">A small taste of the last two points, and not the app itself. Name what you can change, and between
which values. The plan follows in plain words, with a run sheet. The article's block of Python code changes as you type.</p>

The figure's plan as Python code. Run it, and the run sheet is made in your browser:

```python run
from process_improve.experiments import Factor, generate_design

factors = [
    Factor(name="Temperature", low=160, high=180, units="°C"),
    Factor(name="Time", low=10, high=14, units="min"),
    Factor(name="Butter", low=200, high=240, units="g"),
]
design = generate_design(factors, design_type="full_factorial", n_center_points=2, random_state=1)
print(design.design_actual)
print(design.n_runs)  # 10
```

I have not launched it yet. If you run experiments, in a company, a university, a research lab or anywhere else, I would like you to try it first, and to try hard to break it.

The price: 5 minutes of your honest feedback.

DM me with the words "Experiments!" and I will send you the link and details.

*Added on 23 December 2026: the app is now open to everyone, at [factori.al](https://factori.al/).*
