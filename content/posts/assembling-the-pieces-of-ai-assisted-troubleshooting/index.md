---
title: Assembling the pieces of AI-assisted troubleshooting
date: 2026-10-29
summary: Recent posts have each covered one part of AI-assisted troubleshooting. Then I imagine combining
  them, for the experienced engineer and for the junior one.
tags: [troubleshooting, process engineering, knowledge graphs, artificial intelligence]
original:
  site: LinkedIn
  url: https://www.linkedin.com/feed/update/urn:li:share:7521714124876328960/
---

It has been fun reading recent posts that have each covered one part of AI-assisted troubleshooting:

Scott Duncan on [root cause analysis](https://www.linkedin.com/posts/scottduncanai_i-used-claude-code-to-simulate-a-chemical-share-7521230894255235072-a6rz/), Artur Schweidtmann on [chatting with P&IDs](https://www.linkedin.com/posts/schweidtmann_chemicalengineering-processengineering-graphrag-ugcPost-7478749948956717056-AHWq/), and Jonathan Alexander on [a graph that links the data, the plant and the sensors](https://www.linkedin.com/posts/jonathan-alexander1_i-recently-asked-claude-code-copilot-to-share-7518660172332912640-VQ5i/).

Then I imagine combining them.

- The agent follows the piping on the P&ID and pulls only causal historian tags, not every tag or feature or alarm that happens to correlate with it. This alone solves the biggest bottleneck for an operator: lack of time to get - and join - the relevant data from multiple data systems.
- It searches years of incident reports and shift logs for similar cases, with the terms unified, so "FV-02 overflow" and "foaming on fermenter 2" are findable and filterable as the same event. Fixes that did not work are kept too. Prior cases tell you what sort of data you need for the previous bullet point.
- For the experienced engineer, it argues against the first hypothesis and suggests the cheapest check that could rule it out. We all tend to reach for what worked last time. All leads get checked quick.
- For the junior engineer, it suggests a systematic method, like [one developed at McMaster University](https://learnche.org/wiki_4N4/images/5/54/4N04-2013-Troubleshooting-filled-in.pdf) by Thomas Marlin and Don Woods, so they learn the method on a real problem guided interactively with the flowsheet.

<div class="demo" data-demo="case-file.js">
<p>Interactive figure: a search of a shift log, as it was written and with its terms unified, and what the log says against a first hypothesis. It needs JavaScript.</p>
</div>
<p class="demo-caption">The second and third points, on a made-up log of 2021 to 2024. The fermenter foamed over seven
times, and each time someone wrote it down in other words. Search for it as the words were written, then with the terms
unified. Then name your first hypothesis, and see what the log holds against it.</p>

Once an engineer confirms the root cause, it goes back into the knowledge graph for the next time. Every claim linked to its source with common terminology.

Love to hear thoughts, [under the post on LinkedIn](https://www.linkedin.com/feed/update/urn:li:share:7521714124876328960/), on assembling these known pieces of the puzzle.
