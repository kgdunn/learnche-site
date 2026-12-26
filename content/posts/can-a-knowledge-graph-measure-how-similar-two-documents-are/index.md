---
title: Can a knowledge graph measure how similar two documents are?
date: 2026-11-18
summary: I checked my chapter on designed experiments against two well-known textbooks, with a knowledge graph.
  It shows where their coverage intersects, also where the same idea goes by another name.
tags:
- knowledge graphs
- design of experiments
original:
  site: LinkedIn
  url: https://www.linkedin.com/feed/update/urn:li:ugcPost:7528964414352539648/
image: thumbnail.png
---

A few years ago I wanted to learn more about knowledge graphs.

I started to test the idea on my chapter on designed experiments. Then I forgot to finish it.

A former colleague (thanks for sending me down a rabbit hole Thomas Marlin) asked me about knowledge graphs recently, so I dusted it off and formalized it.

Then I got curious: can a graph like this measure how similar two documents are, and where their coverage intersects? Maybe even contradicts? I checked my chapter against two well-known textbooks on this topic.

<div class="demo" data-demo="same-idea.js">
<p>Interactive figure: five terms of the chapter, to match with the names that another textbook gives the same five ideas. It needs JavaScript.</p>
</div>
<p class="demo-caption">Why counting shared words is not enough. On the left are five terms as my chapter names them. On the
right is what one of the textbooks calls the same five ideas, in another order. Tap a term, then its other name.</p>

I ended up with this map: [factori.al/map](https://factori.al/map/)

<div class="demo" data-demo="coverage.js">
<p>Interactive figure: a bar for each topic of the map, filled by the number of its terms that the textbook defines the same way. It needs JavaScript.</p>
</div>
<p class="demo-caption">The map's 13 topics, from its data of 23 December 2026. A bar's length is the number of terms my
chapter has on the topic. Its filled part is the number that the general textbook defines as the chapter does. Tap a
topic to see what only the chapter has.</p>

How to do it with your own texts? [The steps, with the prompt for each](https://github.com/kgdunn/pid-book/blob/main/knowledge-graph/HOWTO.md).

Interested to learn how you compare and visualize document similarity. Please let me know, [under the post on LinkedIn](https://www.linkedin.com/feed/update/urn:li:ugcPost:7528964414352539648/).
