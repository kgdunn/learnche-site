---
title: Interviewing my house
date: 2026-11-28
summary: A renovated house, a new heat pump, and a heating bill that made no sense. So the house was
  interviewed, one suspect at a time, until it told where its heat goes, and that its floors are batteries.
tags:
- process control
- energy
- data science
original:
  site: LinkedIn
  url: https://www.linkedin.com/feed/update/urn:li:share:7532577201771327489/
image: thumbnail.png
---

Our house was renovated from top to bottom, and a heat pump moved in last year. It came with no explanation. It just hummed. Expensively. Cutting off the gas was not supposed to lead to €1,500 of electricity for heating, at only 2 kWh heat/kWh, where similar homes reach about 3.

So this winter Claude Fable 5.2 and I sat the house down for an interview. I got a list of questions to answer, sent photos, added temperature readings, architect drawings, insulation thicknesses, U-values, and glass specifications.

## Where does the heat go?

The suspects: a shared wall with the empty house next door, cold bridges in the old construction, uninsulated ducts, and draughts through the window frames.

<div class="demo" data-demo="suspects.js">
<p>Interactive figure: six suspects in a drawing of the house, and the heat that each one lets out. It needs JavaScript.</p>
</div>
<p class="demo-caption">Each number is an area times a U-value times a temperature difference, for rooms at 19.5 °C.
They are estimates of November 2026, from the drawings, the glass labels, and an infrared thermometer
pointed at the walls. The neighbour and the flat upstairs also take some heat: that part is not measured yet.</p>

## Where does the heat come from?

The heat pump, sun beaming through the windows, the hot-water tank, and sometimes the flat upstairs.

Plotting temperatures against setpoints and electricity found the clue: two control loops, not on speaking terms, one with a far too steep heating curve. Flattening it saves about €300 a winter: that quickly paid for the Anthropic subscription.

## The floors are batteries

Then last weekend I realised I could run a live energy balance every hour, like any chemical process: what goes in, what comes out, what leaks and what is stored. That last one was the key: the floors are batteries. The bedroom floor alone holds about 5 kWh, enough to keep the room warm for ten hours.

A Raspberry Pi, languishing in early retirement, got sent back to work by Claude. It now reads nearly 90 columns of sensor data, outside and weather data and forecasts courtesy of the Dutch government (KNMI, the Royal Netherlands Meteorological Institute, and RIVM, the National Institute for Public Health and the Environment).

The code is all here: [github.com/kgdunn/heatpi](https://github.com/kgdunn/heatpi). Point your favourite agent at it to use it as starting inspiration for your own project.

## Heating ahead of the weather

This coming weekend the plan is to add a model predictive controller for the whole house, minimising the total cost.

It will use the 48-hour weather forecast and the house's lumped energy balance to heat ahead of time and store the heat in the floors. So the heat pump makes the most heat per euro when it is mildest outside.

<div class="demo" data-demo="heat-ahead.js">
<p>Interactive figure: draw when the heat pump works, and see the room, the floor and the cost of the day. It needs JavaScript.</p>
</div>
<p class="demo-caption">Your turn as the controller. It is −1 °C outside before dawn and 8 °C in the afternoon, and every day
is the same. A kilowatt-hour of heat costs 17 cents in the coldest hour (ochre bars) and 10 cents in the mildest (teal
bars). Keep the room in the shaded band for less than the thermostat. The house is a simplified model, with numbers from
the heatpi project.</p>

The best plan in the figure comes from this Python code. It gives the model house 1 kW in each hour of the day in turn, notes what that does to the room, and then finds the cheapest day that stays comfortable:

```python run
import numpy as np
from scipy.optimize import linprog

hour = np.arange(24)
outdoors = 3.5 + 4.5 * np.cos(2 * np.pi * (hour - 15) / 24)  # °C
cop = np.interp(outdoors, [-4, 2, 8], [1.96, 2.4, 3.7])  # kWh of heat per kWh used
price = 0.37 / cop  # euro per kWh of heat


def room(heat):
    """The room after each hour [°C] for a day's heat [kW], when every day is the same."""
    floor, air, day = 20.0, 20.0, np.zeros(24)
    for quarter in range(20 * 96):
        h = quarter // 4 % 24
        up = 0.95 * (floor - air)  # from the floors into the rooms [kW]
        lost = 0.18 * (air - outdoors[h]) - 0.45  # less people and appliances [kW]
        floor += (heat[h] - up) / 3.42 / 4  # the floors store 3.42 kWh per degree
        air += (up - lost) / 2.6 / 4  # and the rooms 2.6 kWh
        day[h] = air
    return day


unheated = room(np.zeros(24))
effect = np.column_stack([room(one) - unheated for one in np.eye(24)])  # of 1 kW, per hour

steady = np.linalg.solve(effect, 19 - unheated)  # a thermostat at 19 °C
ahead = linprog(  # the cheapest heat that keeps the room between 19 and 21 °C
    price,
    A_ub=np.vstack([-effect, effect]),
    b_ub=np.concatenate([unheated - 19, 21 - unheated]),
    bounds=(0, 4.3),  # kW
).x
print(f"Thermostat: {price @ steady:.2f} euro a day")  # 7.97
print(f"Heating ahead: {price @ ahead:.2f} euro a day")  # 7.57
```

On this day, heating ahead saves 5%. An hour of heat costs up to 40% less in the afternoon, but a house that is kept warmer also loses more of it.

Finally: I learnt control engineering at university (thanks McMaster Chemical Engineering Advanced Control Consortium) and even taught it, but this is the first time I get to build my own loop, on my own plant, with my own money on the line.
