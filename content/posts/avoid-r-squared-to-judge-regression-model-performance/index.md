---
title: Avoid R-squared to judge regression model performance
date: 2021-04-05
summary: Relying on R² to judge a regression model’s performance is misguided and misleading
tags:
- metrics
- least squares
- regression
- model interpretability
original:
  site: Medium
  url: https://medium.com/data-science/avoid-r-squared-to-judge-regression-model-performance-5c2bc53c8e2e
---

**Summary**

R² can be calculated ***before*** even fitting a regression model, which doesn’t make sense then to use it for judging prediction ability. Also you get the same R² value if you flip the input and output around. Again, this is nonsensical for a prediction metric.

The **intention** of your regression model is the important factor for choosing an appropriate metric, and a suitable metric is probably ***not*** R².

This article explains which better alternatives exist: the **standard error, confidence intervals and prediction intervals**.

## 1. Why do we build linear regression models?

Historical data is collected and a relationship between the input $x$ and the output $y$ is calculated. This relationship is often a linear regression model, written as $y = a + bx$, where the intercept is $a$ and the slope is $b$.

The purpose is most often to use that calculated relationship and make a prediction of some future output, called $\hat{y}$, given a new input: $\hat{y} = a + bx$.

Here are the two most common reasons for building a linear regression model:

1. to **learn more** about the relationship between input and output;
2. by far the most common usage is to **get predictions** of the output, based on the input.

Let’s look at each of these in turn.

### Learning more about the relationships

The coefficient, $b$ of the linear regression $y = a + bx$, shows what the average effect is on the output, $y$, for a one unit increase in the input $x$. This is called “learning about our system”.

<figure>

![The slope and intercept from a regression model provide learning, or insight, into the system. The figure also shows the terminology used here. ](figures:least-squares/ANOVA-graphically-article-no-annotation.png)

<figcaption>The slope and intercept from a regression model provide learning, or insight, into the system. The figure also shows the terminology used here. [Source: <a href="https://github.com/kgdunn/figures/tree/main/least-squares">own work</a>]</figcaption>
</figure>

For example, if you built a regression model between $x$ = temperature measured in Celsius of your system (input) and the $y$ = pH (the output) you might get a regression model of: $y = 4.5 + 0.12x$, from which you learn two things:

- that every 1 degree increase in temperature, leads, on average, to an increase of pH by 0.12
- that the expected or predicted pH when using a temperature of $x = 0$ degrees Celsius, is an output pH of 4.5 units.

But consider two cases: what if I told you the R² of this model was 0.2, or it was 0.94. How does this change your learnings? We will come to this in the next section, where we understand a bit more what R² is measuring.

### Using the model’s predictions

This scenario is the one most people are familiar with. Continuing the above, it is asking what the predicted pH would be for a given new input value of temperature, $x$. For example, at a new temperature that we have never used before of 13°C, we expect an output pH of 4.5+0.12×13=6.06 pH units.

And again, what value do we attach to such a prediction when the model has R² around 0.2, or if the model has R² of 0.94?

## 2. Background: what does R² actually measure?

Be warned: searching for a phrase like “[*R2 interpretation*](http://www.google.com/search?q=R2+interpretation)”, or something similar, returns many sites with faulty reasoning.

In its simplest form, R² is nothing more than a measure of how strongly two variables are correlated. It is the square of the correlation coefficient between $x$ and $y$.

$$
\sqrt{R^2} = r(x, y)
  = \frac{\mathcal{E}\left\{(x - \overline{x})(y - \overline{y})\right\}}{\sqrt{\mathcal{V}\{x\}\,\mathcal{V}\{y\}}}
  = \frac{\operatorname{Cov}\{x, y\}}{\sqrt{\mathcal{V}\{x\}\,\mathcal{V}\{y\}}}
$$

where the fancy “E{…}” is the “expected value of” operation, the fancy “V{…}” is the “variance of”, and $\operatorname{Cov}\{x, y\}$ is the “covariance of” operation. The horizontal lines above $x$ and $y$ tell you to use the average value of those data columns.

A **second interpretation** is that R² is the ratio of the Regression Sum of Squares (RegSS) to the Total Sum of Squares (TSS). Any “sum of squares” value is just a rescaled variance, so the formula here shows R² is just the ratio of two variances:

$$
R^2 = \frac{\text{RegSS}}{\text{TSS}} = \frac{\sum_i \left(\hat{y}_i - \overline{y}\right)^2}{\sum_i \left(y_i - \overline{y}\right)^2}
$$

An R² value of 1.0 means the numerator and denominator are exactly the same, or in other words, the predictions, $\hat{y}_i$, are identically equally to the original values, $y_i$. Conversely to make R² have a value of 0.0 the numerator must equal zero, which says the predictions are simply equal to a flat line, the average value of $y$, no matter what the input value of $x$. This is the worst model you can have: it says that in the case of R²=0, the best prediction you can make for $y$ is just to return the average value of the training $y$ values.

It is from this equation where the common interpretation of R² comes from: that is the percentage variation explained. The denominator is proportional to the total variation, and the numerator is the explained variation, leading to a fraction (percentage) between 0 and 1.

<figure>

![Open circles are used to calculate (build) the model; while the single closed circle shows how the model is used later on to make a prediction. RegSS, RSS and TSS are calculated from the data points represented by open circles. ](figures:least-squares/ANOVA-graphically-article-with-annotation.png)

<figcaption>Open circles are used to calculate (build) the model; while the single closed circle shows how the model is used later on to make a prediction. RegSS, RSS and TSS are calculated from the data points represented by open circles. [Source: <a href="https://github.com/kgdunn/figures/tree/main/least-squares">own work</a>].</figcaption>
</figure>

Related to the prior interpretation is that $R^2 = 1 - \text{RSS}/\text{TSS}$, coming from that fact that for a simple regression model we have $\text{TSS} = \text{RegSS} + \text{RSS}$.

Build it up yourself in the next figure, one layer at a time. The points are yours to move: drag
one, or click to add another.

<div class="demo" data-demo="r2-build.js">
<p>Interactive figure: the total variation, split into what the line explains and what stays in the errors. It needs JavaScript.</p>
</div>
<p class="demo-caption">Watch R² in the first layer. It is there before any line is drawn, because it
needs only the data: section 3 returns to this. Now drag one point far from the others and see how much
of R² a single observation carries.</p>

Scroll through the next figure. The line turns about the centre point $(\overline{x}, \overline{y})$, and the
total variation of 400 units is split into the part the line explains and the part left in the errors.
The least-squares line is the one that explains the most.

<div class="scrolly">

![A flat line at the average explains none of the 400 units of variation.](figures:least-squares/ANOVA-graphically-animation-01.png)
![A steeper line through the centre point: 50 explained, 350 left in the errors.](figures:least-squares/ANOVA-graphically-animation-02.png)
![A steeper line through the centre point: 120 explained, 280 left in the errors.](figures:least-squares/ANOVA-graphically-animation-03.png)
![A steeper line through the centre point: 190 explained, 210 left in the errors.](figures:least-squares/ANOVA-graphically-animation-04.png)
![A steeper line through the centre point: 230 explained, 170 left in the errors.](figures:least-squares/ANOVA-graphically-animation-05.png)
![A steeper line through the centre point: 280 explained, 120 left in the errors.](figures:least-squares/ANOVA-graphically-animation-06.png)
![A steeper line through the centre point: 310 explained, 90 left in the errors.](figures:least-squares/ANOVA-graphically-animation-07.png)
![The least-squares line explains the most: 330 of 400, so R² = 330/400 = 0.825.](figures:least-squares/ANOVA-graphically-animation-08.png)
![Steeper than the least-squares line: less is explained again, 300 of 400.](figures:least-squares/ANOVA-graphically-animation-09.png)
![Steeper than the least-squares line: less is explained again, 260 of 400.](figures:least-squares/ANOVA-graphically-animation-10.png)
![Steeper than the least-squares line: less is explained again, 190 of 400.](figures:least-squares/ANOVA-graphically-animation-11.png)

</div>

The RSS is the Residual Sum of Squares (RSS), or mathematically

$$
\text{RSS} = \sum_i \left(y_i - \hat{y}_i\right)^2
$$

This shows nicely that to get $R^2 = 1$ you must have no residuals ($\text{RSS} = 0$); and that $R^2 = 0$ means that $\text{TSS} = \text{RSS}$, in other words, your residuals have the same variance as the raw data.

More details and illustrations to explain this are in my free book: [https://learnche.org/pid/least-squares-modelling/least-squares-model-analysis](https://yint.org/least-squares)

### Summary so far

It is very fruitful to understand the above formulas and to try interpret them yourself, in plain language. It is not easy at first, but it pays off understanding how you can make each part of the equations bigger and smaller, and how you can obtain the extreme values of 0.0 and 1.0.

## 3. Why R² is not sufficient to judge a model’s regression performance

From the above, here are two very simple reasons why R² is almost never the correct metric to judge how well you can predict a new output, $y$, from a new input $x$:

1. If you switch the historical data around, and make $y$ the $x$ and let $x$ become $y$, then you get ***exactly the same*** R² value. How does that make sense even? A metric of a model’s prediction ability **must** depend on what is the input and what is the output.
2. What if I told you that I can tell you what the R² value will be ***before*** calculating the model’s slope and intercept? Again, that does not make sense. How can a good metric of prediction performance be calculated before even fitting the prediction model?

The above would be the equivalent of calculating the prediction ability of a neural network before even fitting it; or flipping the input and outputs around for that neural network and getting the same performance metric.

So how do we make these two very strong statements about R²? Look back at the first formula:

$$
\sqrt{R^2} = r(x, y)
  = \frac{\mathcal{E}\left\{(x - \overline{x})(y - \overline{y})\right\}}{\sqrt{\mathcal{V}\{x\}\,\mathcal{V}\{y\}}}
  = \frac{\operatorname{Cov}\{x, y\}}{\sqrt{\mathcal{V}\{x\}\,\mathcal{V}\{y\}}}
$$

### Switching $x$ and $y$ around

The numerator is symmetrical. If you switch the roles of $x$ and $y$ you get the same numerator value. This also holds for the denominator. Please confirm this for yourself in Python, Excel, R, MATLAB, or whatever tool you use for linear regression. Here is some R code for fitting a linear model (lm):

```r
x = c(10, 8, 13, 9, 11, 14, 6, 4, 12, 7, 5)
y = c( 8, 7,  8, 9,  8, 10, 7, 4, 11, 5, 6)
summary(lm(y ~ x))  # R^2 = 0.691 (adjusted R^2 = 0.657)
summary(lm(x ~ y))  # R^2 = 0.691 (adjusted R^2 = 0.657)
```

The same check in Python, which you can run here in your browser:

```python run
import numpy as np

x = np.array([10, 8, 13, 9, 11, 14, 6, 4, 12, 7, 5])
y = np.array([8, 7, 8, 9, 8, 10, 7, 4, 11, 5, 6])


def r_squared(inputs, outputs):
    """R² and adjusted R² of the straight line that predicts outputs from inputs."""
    slope, intercept = np.polyfit(inputs, outputs, deg=1)
    rss = np.sum((outputs - (intercept + slope * inputs)) ** 2)
    tss = np.sum((outputs - outputs.mean()) ** 2)
    n = len(outputs)
    return 1 - rss / tss, 1 - (rss / (n - 2)) / (tss / (n - 1))


for direction, (inputs, outputs) in {"y from x": (x, y), "x from y": (y, x)}.items():
    r2, adjusted = r_squared(inputs, outputs)
    print(f"Predict {direction}: R² = {r2:.3f}, adjusted {adjusted:.3f}")  # 0.691, adjusted 0.657
print(f"Correlation squared: {np.corrcoef(x, y)[0, 1] ** 2:.3f}")  # 0.691, and no model is fitted
```

See it happen. The model that predicts $x$ from $y$ is a different line, with different errors,
in different units. Only R² is unmoved.

<div class="demo" data-demo="r2-swap.js">
<p>Interactive figure: swapping x and y changes the fitted line and its standard error, but not R². It needs JavaScript.</p>
</div>
<p class="demo-caption">The ochre bars are the errors, always measured along the variable being
predicted. The slope goes from 0.518 to 1.334 and the standard error from 1.21 to 1.94, and R² stays
at 0.691.</p>

The table in the figure shows why R² cannot notice the swap: it is the product of the two slopes.

```python run
slope_y_from_x = np.polyfit(x, y, deg=1)[0]
slope_x_from_y = np.polyfit(y, x, deg=1)[0]
print(f"{slope_y_from_x:.3f} x {slope_x_from_y:.3f} = {slope_y_from_x * slope_x_from_y:.3f}")  # 0.518 x 1.334 = 0.691
```

### Able to calculate R² before even fitting the model

Again, take a second look at the above formula. Does it depend on:

- the model’s residuals? ***no***
- any of the model’s coefficients, such as the slope or intercept? ***no***

So it is possible to calculate R² without even fitting a regression model. The formula depends only on the raw data and not on any model! This is not some mathematical trick because things cancel out or simplify in some special way. It is just a fact of what R² is designed to measure: the degree of correlation between two sequences, $x$ and $y$.

So quite simply, that last sentence indicates when R² should be used: only as a measure of correlation between two sequences.

## 4. OK, I’ve been convinced. But which metrics should be used instead?

Let’s look back at the two use cases:

1. learning from the model
2. making predictions from the model

### Learning from the model

If your goal is to interpret the slope or intercept, then use a metric related to that, and not R². In this case the **confidence intervals** for the slope and intercept are informative. The confidence interval is two numbers, a **range**. Within this range you can expect, with a specified degree of confidence, that it contains the true value of the parameter (e.g. the slope). Let’s return to our temperature and pH example, and only consider the slope. The same idea holds for the intercept.

Remember that $y = 4.5 + 0.12x$, meaning that every 1 degree increase in temperature, leads, on average, to an increase of pH by 0.12 units. A 95% confidence interval for the true (but unknown) slope might have been [0.09; 0.15], meaning that we have 95% probability that this range contains the true slope. Note, ***it is not*** the probability that the true slope is within this range; a subtle, but important distinction. There is ***no probability*** associated with the true value; the probability is **related to the range** containing the true slope, which is a fixed, but unknown, value.

**Why use confidence intervals?** The main reason is that the values are in the units that you care about, and not an abstract ratio of two variances, such as R². Secondly, the wider the range, the poorer the model. Imagine the confidence interval for the slope is either [0.09; 0.15] or [0.03; 0.21]; which would you rather have?

There is a direct relationship between the width of the intervals and the value of R², but this connection is non-linear, and has a different shape for different models.

Here is some R code you might use. Similar code is possible with Python:

```r
x = c(10, 8, 13, 9, 11, 14, 6, 4, 12, 7, 5)
y = c( 8, 7,  8, 9,  8, 10, 7, 4, 11, 5, 6)
```

```r
linmod = lm(y ~ x) # predict y from x
summary(linmod)
confint(linmod) # confidence interval
```

And in Python, to run here:

```python run
from scipy import stats

n = len(x)
slope, intercept = np.polyfit(x, y, deg=1)
standard_error = np.sqrt(np.sum((y - (intercept + slope * x)) ** 2) / (n - 2))
t = stats.t.ppf(0.975, df=n - 2)  # for a 95% interval
x_spread = np.sum((x - x.mean()) ** 2)

half = t * standard_error / np.sqrt(x_spread)
print(f"Slope: {slope:.3f}, from {slope - half:.3f} to {slope + half:.3f}")  # 0.518, from 0.257 to 0.779
half = t * standard_error * np.sqrt(1 / n + x.mean() ** 2 / x_spread)
print(f"Intercept: {intercept:.2f}, from {intercept - half:.2f} to {intercept + half:.2f}")  # 2.88, from 0.39 to 5.37
```

A confidence interval also rewards you for the right thing. Collect more data and the interval narrows.
R² and the standard error do not improve: they only settle at their values.

<div class="demo" data-demo="r2-more-data.js">
<p>Interactive figure: with more experiments the confidence interval for the slope narrows, while R² and the standard error stay where they are. It needs JavaScript.</p>
</div>
<p class="demo-caption">Every point comes from the dotted line, <i>y</i> = 3 + 0.4<i>x</i>, with the same noise. The
shaded band is the confidence interval for the line, and it closes in on the truth as experiments arrive.
The dashed band, where a new observation is expected, keeps its width: more data teaches you about the
line, and cannot remove the noise.</p>

### Making predictions from the model

If you want to judge the model’s predictions use either the **standard error** (SE) or the prediction interval, not R². Why SE?

The standard error is the standard deviation of the residuals. This sounds more complex than R², but it isn’t. Firstly, the standard error has units of the output variable. In other words, it has units of the quantity you actually care about, the prediction’s units! If your residuals are normally distributed (a quick and easy check with a [q-q plot](https://en.wikipedia.org/wiki/Q–Q_plot)) then you know approximately 70% of of the residuals lie within the range [−SE; +SE], and 95% of residuals within [−2SE; +2SE]. This is what I personally use the most: calculate SE and multiply it by 4 to get an idea of the “bandwidth” of my typical residuals. It is not exact, but it is good enough to judge “is my prediction model good enough?” If you are comfortable that predictions have a spread of between [−2SE; +2SE], then you can be satisfied with your model.

You will read on countless blogs and textbooks that a low R² is not necessarily bad, and a high R² isn’t necessarily good. That’s correct. That is because I’ve seen cases with an R² exceeding 0.99, but the standard error was still too large to be useful for what was required by the end user.

<div class="demo" data-demo="r2-spread.js">
<p>Interactive figure: the same line and the same noise, with only the spread of x changing. It needs JavaScript.</p>
</div>
<p class="demo-caption">Drag the slider. The points scatter around the same line with the same noise at every
setting, so the standard error does not change. R² climbs from near 0 to above 0.9 only because the x values
spread wider.</p>

Even better than using the standard error calculated when you built (trained) the model is to rather use the standard deviation of the residuals from predictions on an entirely new testing dataset. This is the same metric, but just calculated from testing data, or via cross-validation if you cannot keep testing data aside.

Another option, related to the standard error, is to use the **prediction interval**. It is like a confidence interval, but for an entirely new prediction. In the above example, we might have had:

- a new temperature measurement, $x = 10$ degrees Celsius, leading to a predicted pH of 5.7±0.4
- in other words, the predicted pH lies in a bound from [5.3 to 6.1] with 95% confidence.

<figure>

![The prediction interval (exaggerated for illustration) is the shaded region. It is narrowest at center of the training data and becomes wider the further away you go. ](figures:least-squares/ANOVA-graphically-article-with-annotation-and-prediction-interval.png)

<figcaption>The prediction interval (exaggerated for illustration) is the shaded region. It is narrowest at center of the training data and becomes wider the further away you go. [Source: <a href="https://github.com/kgdunn/figures/tree/main/least-squares">own work</a>]</figcaption>
</figure>

Such an interval is extremely informative; right away we get a range, in the units we care about, namely the units of the output variable, $y$. The prediction interval is the shaded region in the illustration, and is nonlinear. It is wider the further away you go from the model center point. While this interval is not always readily available from some software packages (e.g. Excel), you can use, as an approximate rule, that the shaded area covers ±2SE.

```r
x = c(10, 8, 13, 9, 11, 14, 6, 4, 12, 7, 5)
y = c( 8, 7,  8, 9,  8, 10, 7, 4, 11, 5, 6)
```

```r
linmod = lm(y ~ x) # predict y from x
```

```r
# Get the prediction interval for 3 new values of x:
newdata = data.frame(x=c(1, 8, 15))
predict(linmod, newdata, interval="predict")
```

The same three prediction intervals in Python:

```python run
for new_x in [1, 8, 15]:
    predicted = intercept + slope * new_x
    half = t * standard_error * np.sqrt(1 + 1 / n + (new_x - x.mean()) ** 2 / x_spread)
    print(f"x = {new_x}: {predicted:.2f}, from {predicted - half:.2f} to {predicted + half:.2f}")
# x = 1: 3.40, from -0.14 to 6.94
# x = 8: 7.03, from 4.15 to 9.90
# x = 15: 10.65, from 7.39 to 13.92
```

The interval at $x = 8$, near the centre of the data, is 5.7 units wide; at $x = 1$ and $x = 15$ it is
7.1 and 6.5 units wide.

As before, the higher the value of R², the smaller the prediction interval width, proving intuitively that a higher R² is better, but you cannot derive any cut-off limit, ahead of time, of what is “a good R²”, since it depends on the data measured, and of course on what is acceptable for your purpose.

### ***Wrapping up***

Ask yourself why you are building the linear regression model:

- “I want to know more about my slope or intercept”. Use the confidence interval for them, not R². A higher R² is related to a smaller confidence interval.
- “I want to be able to judge predictions from my model”. Use the prediction interval, or the model’s standard error. A higher R² is related to smaller prediction intervals and lower standard error.

All alternatives described are more interpretable than R², and are in units you care about. If you’ve made it this far, and want to read more, please see my [free book](https://yint.org/least-squares).

---
