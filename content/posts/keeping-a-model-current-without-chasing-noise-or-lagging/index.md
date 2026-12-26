---
title: Keeping a Model Current Without Chasing Noise or Lagging
date: 2026-07-20
tags: [process monitoring, latent variable models, soft sensors]
summary: Adaptive PLS for a soft sensor that predicts between the lab results
original:
  site: Medium
  url: https://kgdunn.medium.com/keeping-a-model-current-without-chasing-noise-or-lagging-2edcd04843a7
---

> Building an adaptive PLS model for a soft sensor that predicts between the lab results.

Every process model starts out fresh and slowly goes stale.

Catalysts age, heat exchangers foul, feed and ambient conditions shift. The plant is still running in normal, common-cause operation, but the operating point has quietly moved, and a model that was fitted once and never touched again drifts out of step with it. Predictions pick up a systematic offset. Monitoring limits that were set on last year’s data start flagging today’s normal operation as abnormal.

I ran into this on a soft sensor: a model that predicts a hard-to-measure quality variable (the vapour pressure of a distillation product) from a couple of dozen ordinary process tags. Problem was that the lab could measure the true value only about three times a week, while the column runs around the clock. You predict continuously (as a soft sensor for feedback control), but only get to know the ground truth occasionally. Essentially you are flying blind for two days before those sparse lab values come in to keep you in check.

<figure>

![Prediction error over 26 months for the static and the adaptive PLS model. Once the testing data start, the static model's errors climb to around +10 kPa, while the adaptive model's stay near zero.](figures:monitoring/adaptive-softsensor-payoff.png)

</figure>

The fix sounds simple: let the model update itself as new data arrives. The reality is a Goldilocks problem.

## Not too fast, not too slow

Adapt too aggressively and the model chases every natural fluctuation. The parameters twitch with the noise and the predictions get jumpy. Adapt too sluggishly and you are back where you started: a growing bias, and a monitoring chart that raises alarm after alarm because the model cannot keep up with a genuine drift.

Somewhere in between is an adaptation rate that follows the slow drift and ignores the fast noise. Finding it is not guesswork; it is a set of tuning parameters you have to pin down deliberately.

<div class="demo" data-demo="adapt-rate.js">
<p>Interactive figure: a model that adapts to a drifting level, with its adaptation rate on a slider. It needs JavaScript.</p>
</div>
<p class="demo-caption">The idea in one variable, not the soft sensor itself. The dotted line is a level
that drifts; the dots are noisy measurements of it; the solid line is a model that moves a fraction of
the way to each new measurement. That fraction is the adaptation rate. Turn it down and the model lags
the drift; turn it up and it chases the noise. The small chart shows the prediction error at every
rate: lowest in between.</p>

## Several things adapt, and they interact

But what can trip you up is that “Adapting the model” is not one knob. At least two things are under your control: the preprocessing - centering the mean and scaling (spread) of each tag; and secondly, the covariance structure captured by the latent-variable model after said preprocessing.

These two are not independent. Covariance is always measured around some centre. Holding the mean fixed while the process shifts, makes the covariance appear to change even if the true correlations have not moved. You would be adapting to an artefact.

Flip it around and you get another failure mode. Adapt only the mean and scaling, never the covariance kernel, and you miss the real thing: genuine changes in how the variables relate to one another over time, and therefore poor soft sensor predictions.

To make it harder, these pieces move on different clocks. The mean and scale drift relatively quickly, with process fluctuations such as changing feed quality.

<figure>

![What drives the adaptation. Top: the correction to the prediction, split into a large preprocessing part and a smaller kernel part. Bottom: the centre migrates by several training standard deviations, while the subspace rotates by about one component.](figures:monitoring/adaptive-softsensor-decomposition.png)

</figure>

The correlation structure changes much more slowly, in the order of months. That difference in time scale is a feature, but it means you cannot tune the parameters one at a time. Set the centring rate, then the covariance rate, then return and the first is wrong again. They have to be estimated together, because each one changes what the right value of the others should be.

## Knowing when to look away

Adapting to drift is the goal. Adapting to garbage is the risk. During an upset, or a major maintenance shutdown, the incoming data is not representative of normal operation, and the last thing you want is to let it update the model. So a good adaptive scheme carries a second kind of rule entirely: when to learn from a new observation, and when to simply predict and move on. Watching, but not absorbing.

Two details worth noting that you don’t see in textbook examples.

First, the two halves of the model update on different cadences. The input covariance (the kernel that captures how the tags move together) is refreshed every hour, because the process data arrives every hour. But the piece that ties the inputs to the quality variable can only be refreshed when a lab value actually comes in, roughly three times a week. One part of the model breathes hourly; the other waits for the lab.

Second, during long quiet stretches when nothing much changes, a recursive model can slowly lose its numerical footing. To prevent that, a small amount of the original correlation structure is re-injected on every update: a gentle, perpetual reminder of where the model started, to keep it well-conditioned.

## Showing the adaptation, not just doing it

The part I find most useful is diagnostic. Rather than treat adaptation as a black box, you can track and plot each kind of adaptation separately, and the smoothness of those traces tells you immediately whether the tuning is right.

<figure>

![Subspace overlap with the training model over time, for two forgetting factors: the chosen value gives a smooth decline, the ten times larger one a jagged trace.](figures:monitoring/adaptive-softsensor-distance-roughness.png)

</figure>

If the adaptation is jittering all over the place, you are chasing noise and your rates are too high. If the model is sluggish, you see that too: repeated monitoring alarms and a predictive bias that cannot be reduced. The picture makes it plain which mistake you are making, rather than leaving you to guess.

And the tuning parameters are not hand-picked. They are chosen by optimising a concrete, leakage-free score: the one-step-ahead prediction error, measured the way the deployed sensor will actually be judged, on data the search never saw.

## The payoff

Done well, the adaptive model removes the drift bias without inflating the scatter, keeps the monitoring chart quiet during genuine common-cause operation, and keeps predicting sensibly in the long gaps between lab results. Not too fast, not too slow.

There’s a practical bonus: the model never stores the raw history. It keeps two small matrices whose size depends on the number of tags, not the number of hours, so it can run for years on the same, tiny memory budget.

If you want the full worked example, with the equations, the runnable code, and every figure reproduced from a public dataset, it is a new section in the Process Improvement using Data textbook, in the section on [adaptive software sensors](https://learnche.org/pid/product-development-product-improvement/adaptive-soft-sensor).
