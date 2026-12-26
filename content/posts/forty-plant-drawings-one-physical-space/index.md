---
title: Forty plant drawings, one physical space
date: 2026-12-05
summary: A small plant easily runs to 40 sheets of drawings (P&IDs). But the plant itself is one physical space,
  and rebuilding that in your mind from flat 2D sheets is hard. New AI skills and tools, combined, could do it for you.
tags: [process engineering, troubleshooting, knowledge graphs, artificial intelligence]
original:
  site: LinkedIn
  url: https://www.linkedin.com/feed/update/urn:li:ugcPost:7535129921980018688/
---

It feels like Christmas already, with so many new AI skills and tools to unwrap.

Each one is valuable, but together we see magic happening. Let me explain with the video below.

<figure class="video">
<video controls preload="none" playsinline muted poster="factory.jpg" width="1280" height="720" aria-label="An animation of a chocolate factory: 44 flat drawings become one 3D model, in which a troubleshooting question is followed in six steps.">
<source src="factory.mp4" type="video/mp4">
</video>
<figcaption><em>The concept, in 82 seconds, on a made-up chocolate factory. It has no sound, and it downloads only when you press play: 2 MB.</em></figcaption>
</figure>

My biggest struggle with plant drawings (P&IDs) has always been that there are so many of them.

A small plant easily runs to 40 sheets, covering each main unit, the utilities, headers and service units.

But the plant itself is one physical space, and rebuilding that in your mind from flat 2D sheets is hard. It is even worse when you are troubleshooting under pressure.

<div class="demo" data-demo="follow-pipe.js">
<p>Interactive figure: one pipe, followed across four drawings, and then the same four drawings as one space. It needs JavaScript.</p>
</div>
<p class="demo-caption">Try it, on one question from the video's factory. The chocolate bars leave the cooling tunnel
soft, although its chilled-water valve is fully open. Where does that water come from? Follow the pipe: it leaves each
drawing at a flag.</p>

Here are the separate Christmas gifts:

- The [anatomy skill](https://github.com/wheresryan22/anatomy) builds a 3D isometric world from a few labelled photos. Highly recommended.
- Scott Duncan’s [open-source skills](https://github.com/ScottDuncanAI/PID-to-Knowledge-Graph) pull P&IDs into a knowledge graph.
- [ChatP&ID](https://arxiv.org/abs/2603.22528), from Artur Schweidtmann’s group at TU Delft, lets an agent answer questions over such a graph, built on the DEXPI e.V. standard.
- Anthropic [Claude for Manufacturing](https://claude.com/resources/articles/claude-for-manufacturing) skills supports the troubleshooting itself.

The video concept shows what combining them could look like, where flatland turns into 3D space, matching how humans think.

- you can instantly trace color-coded fluids across several sheets
- valves, sensors and live historian readings show where they are measured
- you can go back in time and replay the lead-up to an event
- mass and energy balances that do not reconcile can be highlighted, pointing to potential problems
- the knowledge graph case history finds when it happened before, and pulls from the data historian to create relevant visualizations
- you start to see what no drawing or graph shows: which units are physical neighbours in a geometric realistic world.

In short, what takes an engineer hours to assemble becomes possible in seconds and in a way that maps closer to reality.
