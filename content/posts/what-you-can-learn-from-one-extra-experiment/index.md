---
title: What you can learn from one extra experiment
date: 2021-04-27
summary: You may miss useful knowledge if you are only doing A/B testing, or following the Change One
  Single Thing (COST) approach to experimentation. Alternatives that provide more insight into your process
  are shown, and the costs of obtaining that insight are discussed.
tags:
- notes from industry
- experimentation
- experimental design
- experiment
- a b testing
original:
  site: Medium
  url: https://medium.com/data-science/what-you-can-learn-from-one-extra-experiment-c14e3b0d2232
---

**Summary**

The COST (change one single thing) approach to experimentation has been shown, at [least 100 years ago](https://en.wikipedia.org/wiki/Design_of_experiments), to be an ineffective approach to experimentation. Yet it persists. Why? The A/B testing approach is a variant of COST, but with fewer drawbacks, though still inefficient in capturing all there is to learn. Let’s dive in by introducing common terminology to see why. If *design of experiments* is a familiar topic for you, please skip on to section 3.

> Experiments can be applied wherever you might imagine, so the examples used below come from baking, learning a new language, the sciences, machine learning (ML), and website optimization. But don’t let these examples limit you.

## 1. Some common language/terms

<figure>

![Illustration of the concepts which will be explained below  own work ](figures:doe/interaction-plot-2-factors-terminology.png)

<figcaption>Illustration of the concepts which will be explained below [<a href="https://github.com/kgdunn/figures/tree/main/doe">own work</a>]</figcaption>
</figure>

- ***Factor***: a thing you are changing in your experiment: such as font size, temperature of the system, amount of baking powder, supplier of an ingredient, or colour of your background for a website. It is on the horizontal axis in the figure above, for example, temperature, **T**.
- ***Numeric factor*** allows ranking and quantifying, such as: speed level 1, 2, 3 on the mixer; number of new words to learn; pH; width of an image; a tuning parameter in your ML model.
- A ***categorical factor*** represents an alternative and while it can sometimes be ranked, it might be easier to consider it simply as a choice. For example: using supplier R or supplier Q for plastic packaging; using a paddle mixer vs a dough hook for bread making; using font T with serifs or font A without serifs; using text D, E or F (each text is written in a different tone) for your *call to action*; studying vocabulary lists with classical music, C, or pop music, P; using robust or regular regression for model building. Categorical factors can also be shown on the horizontal axis above, in any order.
- ***Level***: the value you choose for a factor. A font size of 22 is a level for a numeric factor - you could have used size 18 as a different level of this same factor. Using *Arial* or *Times New Roman* are two possible levels for a categorical factor. Two levels are shown in the figure above: 21℃ and 27℃.
- ***Response***(s): what you measure after an experiment is complete, and is almost always quantifiable. For example: profit per customer within a 50 day period; fraction of random vocabulary words you correctly recall; classification accuracy of your ML model. Most experimental systems measure multiple responses. In the figure above there is an (invisible) vertical axis showing the two responses: €320 profit/day and €390 profit/day.
- ***Optimization objective***: knowing which direction you want to move the *response* in: is it up, or down? Sometimes we want to keep it the same, while investigating the sensitivity of the factor levels.
- And lastly, an ***experiment***: at least one independent run, at a specified combination of the factors, from which you measure the response(s). Loosely speaking I will also consider as “one experiment” when multiple runs are required and then we use the average response. Strictly speaking those multiple runs are repeats at the same combination of conditions. The distinction doesn’t change most of the interpretation below, as long as you know what the typical noise is in the system. In the illustration we expect that response values of ±5 units are more or less the same. You can use ranges or standard deviations for noise - just work consistently.

## 2. Why changing one single thing (COST) seems like the right thing to do

The immediate reaction I most often get when recommending changing two or more factors simultaneously is that it goes against the scientific method: “how will I know which factor caused the change in response?” People have been taught since school that single factor changes are the only way to confirm cause and effect.

Even outside academic settings, the COST approach is validated over and over in our daily life. Consider getting a software package to work properly. You change setting D and, no luck, it is still not working as you want. Change D back to where it was, and trying changing setting E; still nothing, change E back to what it was; finally changing setting F gets the software to work.

This is not wrong, and this article is not claiming COST is wrong. Single factor experiments are embedded inside a well thought-out experimental design.

Let’s see how, by example.

## 3. What can we learn from one extra experiment?

This is from an actual example, and ***not*** contrived to make a point; only the scenario has been changed. We are baking. We have a factor B=grams of butter and a factor F = type of flour. The response is the time in minutes for the oven baked product to reach a specific brown colour. All other conditions are kept as similar as possible.

At the baseline, with B=200g butter and using F=whole-wheat (w-w) flour we repeat the experiment twice, with response of 16 and then 14 minutes browning time (with its corresponding energy usage). We illustrate it like this:

<figure>

![The first experiment, repeated twice, with an outcome of 15 minutes  own work ](figures:doe/interaction-plot-2-factors-Baseline-experiment.png)

<figcaption>The first experiment, repeated twice, with an outcome of 15 minutes [<a href="https://github.com/kgdunn/figures/tree/main/doe">own work</a>]</figcaption>
</figure>

Then we experiment with 240g butter (B=+1), keeping the flour factor constant at whole-wheat; so only one factor was changed; namely factor B. The average response now is 16 minutes (two repeats, both of 16 minutes).

<figure>

![Adding the next two experiments. The result of changing the butter factor, B, is shown on the right  own work ](figures:doe/interaction-plot-2-factors-Baseline-with-2-expts.png)

<figcaption>Adding the next two experiments. The result of changing the butter factor, B, is shown on the right [<a href="https://github.com/kgdunn/figures/tree/main/doe">own work</a>]</figcaption>
</figure>

So from a scientific perspective, we can conclude: extra butter has not really changed the response much; it is within the noise range. Now try the flour factor. Go back to the baseline, but switch from whole-wheat to regular flour. Changing only this factor increased the response to 20 minutes baking time.

So, from these 3 data points we have learnt that:

- We can use less butter (200g) and get roughly the same browning with lower energy usage;
- Baking takes about 5 minutes longer with regular flour compared to whole-wheat to achieve the same browning. So unless the cost saving of regular flour outweighs the energy use of 5 minutes extra oven time, stick to whole-wheat.

<figure>

![The result of changing the flour factor, F, is shown on the right  own work ](figures:doe/interaction-plot-2-factors-Baseline-with-2-expts-F-interaction.png)

<figcaption>The result of changing the flour factor, F, is shown on the right [<a href="https://github.com/kgdunn/figures/tree/main/doe">own work</a>]</figcaption>
</figure>

Many experimenters stop here after these 3 runs.

Before reading on, make your own prediction for the fourth.

<div class="demo" data-demo="guess-fourth.js">
<p>Interactive figure: predict the outcome of the fourth experiment, then run it. It needs JavaScript.</p>
</div>
<p class="demo-caption">The three experiments so far: 15 minutes at the baseline, 16 with more butter, 20
with regular flour. Drag the open circle to your prediction for more butter and regular flour together,
then bake it.</p>

Let’s **add one more experiment**: relative to the baseline point, use extra butter ***and*** simultaneously switch over to regular flour. We obtain a baking time of 25 minutes. Let’s interpret what extra learnings we can make (illustrated in the plot to help us):

<figure>

![The results from all 4 scenarios, with a full interaction plot on the right  own work ](figures:doe/interaction-plot-2-factors-Baseline-with-2-expts-full-interaction.png)

<figcaption>The results from all 4 scenarios, with a full interaction plot on the right [<a href="https://github.com/kgdunn/figures/tree/main/doe">own work</a>]</figcaption>
</figure>

- We thought amount of butter had no effect on baking time, but that is only true for whole-wheat, not for regular flour! With regular flour, extra butter ***increases*** the baking time by a significant amount. Said another way: “*the effect of butter, depends on the flour type*”.
- Symmetrically to the above statement: “*the effect of changing flour type depends on the amount of butter used*”. The divergent lines in the plot reflects both these statements which are in quotation marks.
- The above two bullet points are a statement that there is an interaction present in the system. Interactions are symmetric. Mathematically, let $x_B$ be the butter effect, coded as $x_B=-1$ (200g) and $x_B=+1$ (240g); and $x_F=-1$ for whole-wheat and $x_F=+1$ is for regular flour. Then we can predict the baking time, $y$, from:

$$y = 19 + 1.5\,x_B + 3.5\,x_F + 1\,x_B x_F$$

The four coefficients come from the four experiments, one equation for each. Run it to check:

```python run
import numpy as np

x_B = np.array([-1, +1, -1, +1])  # 200g or 240g butter
x_F = np.array([-1, -1, +1, +1])  # whole-wheat or regular flour
y = np.array([15, 16, 20, 25])  # baking time [minutes]

X = np.column_stack([np.ones(4), x_B, x_F, x_B * x_F])
b = np.linalg.solve(X, y)
print(", ".join(f"{coef:g}" for coef in b))  # 19, 1.5, 3.5, 1
```

- That last term is the interaction term, and since it is non-zero and significant, we know that the lines in the interaction plot are not parallel. If that last term fell away because it is zero, then the interaction plot has parallel lines and the 4th experiment didn’t add much new knowledge (other than confirming what we knew already).
- Besides learning about the interaction, we also see where to experiment next, to even further reduce the baking time: try using less butter and definitely stick to whole-wheat flour. However, there is a limit, since we will likely start to change other outcomes in the system if we go too far. But that is precisely what designed experiments are there for. To discover these trade-offs in a systematic way.

Interactions are a very normal, and almost expected learning from any factorial experiment. I very seldom work with experiments where the interaction term is zero.

Here’s an everyday example of interactions: washing your hands with cold or warm water - that’s one factor. Washing your hands with and without soap - that’s a second factor. But washing hands with warm water and soap: now there’s a strong interaction, since soap modifies the effect of warmer water, and warmer water modifies the effect of using soap. You see the symmetry again.

This ***learning from data*** is extremely valuable. Interactions can enhance your response, like the soap-water example, or sometimes they can work against you, like in the example above, undoing the improvement from the individual factors.

## 4. Extending this to multiple factors

The approach described above is the core of ***designed experiments*** and is referred to as a factorial design. It scales to multiple factors and handles factors at multiple levels. It is combinatorial: if every factor has 2 levels, then you need $2^n$ experiments, for $n$ factors. But there are alternative design approaches, which still maintain the desirable characteristics of factorial experiments, while requiring far fewer than $2^n$ experiments.

What is really great about these fractional factorial experiments is that there is a built-in collapsibility. If a factor turns out to be unimportant, you still recover the knowledge from the other factors. There is also a degree of redundancy, so that if something goes wrong with one of the combinations, your other experiments contain at least some information to recover most of the learning.

To learn about these advantages, and more, you can take a [**free course on experimental design**](https://yint.org/experiments) [note: I do not earn anything from this course - it is completely free to audit].

## 5. How A/B tests are a variant of the COST approach

So what do you miss out on if you only use A/B testing?

A/B tests are a [form of experimentation](https://www.optimizely.com/optimization-glossary/ab-testing/) where one has a base case set of parameters (B, *before*, or *baseline* let’s say) and another set of parameters to compare it to (A, *after*, or *alternative*). The responses are compared between the two scenarios and a choice is made for sticking with the better scenario: A or B. Usually a large number of runs at the B and A scenarios are required to overcome diversity in the system: especially with website optimization, where you cannot always control the audience using your site. [In laboratory experiments those disturbances (as they are called) can be controlled and therefore fewer replicate runs are needed.] Furthermore, what you call A and B can be switched, just remain consistent.

If you were to run an A/B test where you are testing font size, font type, and text location on your webpage, each at two levels, you could visualize it as follows:

<figure>

![An A/B experiment: baseline vs alternative  own work ](figures:doe/AB-test-jump.png)

<figcaption>An A/B experiment: baseline vs alternative [<a href="https://github.com/kgdunn/figures/tree/main/doe">own work</a>]</figcaption>
</figure>

The other 6 combinations of the cube are not checked in a classical A/B test: only the 2 scenarios marked A and B. Very occasionally the one-factor experiments along the thicker lines are added. Leaving out these other 6 combinations is done for expedience because the number of tests to see a reliable difference (power analysis) can be quite high, and acquiring data at all combinations could take prohibitively long.

Continuing with the above illustration, after an A/B test we cannot be sure which of the 3 factors had the most effect, nor if there are interactions, nor have we really learned anything about our system, other than knowing if A or B is better. We don’t get a feeling for directionality, via a contour plot, nor is it clear where the next set of experiments should be. Do we go with an even bigger font? Do we shift the text more to the right on the page? Which factor are we most sensitive to?

I wonder when I read reports of failed A/B tests, which other combinations of the factors would have been successful. Was it maybe an interaction in the system that undid the gains of the individual factors?

Conversely, for successful tests, was it just luck/good intuition that the alternative scenario was better? How much else could have been learned at the other combinations?

Of course there is no free-lunch: those extra learnings do come at the expense of extra tests and longer run times to acquire data at the other combinations.

## 6. Sequential experimentation

Why does this all matter? Experimentation is by nature sequential. You learn from a set of experiments, modify the system and move on, adding or deleting factors, and/or changing their levels. You almost never land up at an optimum first time. The illustration here shows 2 factors, price and throughput, being changed, starting with a blue set, then a green set (both are classical factorial designs) and finally an orange set of experiments (showing a response surface optimization design with axial points, the star shape). Each set is moved towards the optimum response.

<figure>

![Sequence of 3 sets of experiments showing an optimum being approached own work.](figure-08.png)

<figcaption>Sequence of 3 sets of experiments showing an optimum being approached [own work].</figcaption>
</figure>

Learning about the interactions and nonlinearities in your system is essential. As you approach an optimum you must level off and then the gradient changes sign. That means, initially the contour lines may be parallel far away from the optimum, but as you approach an optimum, you see curvature and nonlinearities. Here are the contours for the baking example:

<figure>

![Contour plot for the baking example, using coded variables on the x- and y-axes  own work ](figures:doe/contour-plots-interaction-example.png)

<figcaption>Contour plot for the baking example, using coded variables on the x- and y-axes [<a href="https://github.com/kgdunn/figures/tree/main/doe">own work</a>]</figcaption>
</figure>

All the above learnings for the baking example can be seen back in this contour plot, including a feeling for where to plan the next round of experiments.

You can learn more about the general approach to designed experiments in this [**(free) textbook chapter**](https://yint.org/doe).

## 7. Summary

- Experiments often take a long time, and each data point is valuable. Proper planning, using a structured approach is therefore essential to extract the most learning possible from a limited experimental budget.
- Use theory about your system, or prior knowledge, to inform on which factors to include, and again, fractional factorials, or similarly structured designs, can be used to screen for variables which have an impact.
- After a set of experiments is done, complement your existing knowledge with the new discoveries made. Don’t just jump to the new, better performing scenario: try to understand why the changes were observed and learn from the interactions and nonlinearities present.
- Lastly, not all experiments lead to optimization. Often learning which factors have an effect, and by how much, is all that is needed. But make sure you use a structured approach, which allows you to build on prior work, and to go ahead later with the optimization step, if necessary.

---
