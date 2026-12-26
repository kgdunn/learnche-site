---
title: Batch processes can be mysterious
date: 2026-09-14
summary: Put things in a vessel, close the valves, come back N hours later and something different leaves.
  The data from a batch process is not a table, but a cube. Unfold it, and it shows which batches went
  wrong, and warns you while a batch still runs.
tags:
- batch processes
- process monitoring
- multivariate analysis
original:
  site: LinkedIn
  url: https://www.linkedin.com/feed/update/urn:li:share:7505326646766432256/
image: thumbnail.png
---

Put things in a vessel, close the valves, come back N hours later and something different leaves.

They have always fascinated me. And their data analysis too, partially because the data is not a 2D table, but a cube.

<div class="demo" data-demo="unfold.js">
<p>Interactive figure: the data of 55 nylon batches, as a cube that unfolds into a table and then becomes a map of the batches. It needs JavaScript.</p>
</div>
<p class="demo-caption">Real data from an industrial nylon reactor, the <a href="https://learnche.org/pid/product-development-product-improvement/batch-case-study-dupont">first case study</a>: 55 batches, 10 sensors, and 100 moments in each batch.
Move the slider, or tap the picture. Three of the poor batches look normal on the map: the sensors
did not record what went wrong in them.</p>

I've added 3 case studies to [my book](https://learnche.org/pid/product-development-product-improvement/batch-process-monitoring). They rebuild industrial studies published two decades ago, from start to finish.

Using [public batch datasets](https://openmv.net/tag/batch), we show how to detect and diagnose problems with batches, monitor them in real time, and even forecast final quality before the batch is finished.

<div class="demo" data-demo="watch.js">
<p>Interactive figure: four batches of rubber run, and you stop the ones that go wrong. It needs JavaScript.</p>
</div>
<p class="demo-caption">You are watching the rubber reactor of the <a href="https://learnche.org/pid/product-development-product-improvement/batch-case-study-sbr">second case study</a>. Can you stop a bad batch before the model does? The model
follows six measurements, of which two are shown, and it learnt from 51 normal batches. Its alarm needs three
samples in a row outside a 99% limit; even so, it also went off in 13 of those 51. The forecast is of branching, the
quality that the model predicts best. These batches are simulated, so what went wrong is known.</p>

Every case can be run as you read it: the code sits in the text beside the results it produces. [The code](https://github.com/kgdunn/process-improve) is free and commercially reusable. The map in the first figure, for example, takes a few lines of Python code:

```python run
import pandas as pd
from process_improve.batch import BatchPCA

# The file has a row for each moment of each batch, and a column for each sensor.
nylon = pd.read_csv("https://openmv.net/file/polymerization.csv")
sensors = nylon.columns.drop(["batch_id", "time"])
batches = {batch: rows[sensors].reset_index(drop=True) for batch, rows in nylon.groupby("batch_id")}
print(len(batches), len(sensors), len(batches[1]))  # 55 10 100

model = BatchPCA(n_components=2).fit(batches)  # unfolds the cube, and scales each column
print(f"{model.r2_cumulative_.iloc[-1]:.3f}")  # 0.559

# The batches that lie far from the others: outside the ellipse.
distance = model.hotellings_t2_.iloc[:, -1]
limit = model.hotellings_t2_limit(conf_level=0.95, judged_rows="fitted")
print(list(distance.index[distance > limit]))  # [50, 52, 53, 54, 55]
```

Between them the cases build up: first batch PCA, then cross-validated batch PLS and finally multiblock PLS models. The [last of them](https://learnche.org/pid/product-development-product-improvement/batch-case-study-fmc) handles missing data, which is a part of life in a factory, and they all plot the results so anyone can act on them. Removing at least some of the mystery...
