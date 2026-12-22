"""The data behind this article's two figures: omars.json, written beside this file.

The table comes from process-improve. The column of three factors comes from the numbers behind the
book's figure of nine measures (kgdunn/figures, doe/omars-metric-choice.py): the best value that any
OMARS design of each size reaches, found there by listing every design. Both are explained in
https://learnche.org/pid/design-analysis-experiments/omars-designs

    uv run --with "process-improve[all]" make_data.py [path/to/omars-metric-choice.py]
"""

import ast
import json
import sys
import urllib.request
from pathlib import Path

from process_improve.experiments import get_omars_trade_off_table_entry, omars_trade_off_table
from scipy import stats

HERE = Path(__file__).parent
BOOK_FIGURE = "https://raw.githubusercontent.com/kgdunn/figures/HEAD/doe/omars-metric-choice.py"
RUNS = range(9, 28, 2)  # the column of three factors, with one centre run: 9 runs to all 27 points
SIZES = [0.5, 0.75, 1, 1.25, 1.5, 1.75, 2, 2.5, 3]  # effect sizes for power, in units of the noise
TERMS = 10  # the full second-order model in three factors


def literals(source: str, *names: str) -> list:
    """The values of the module-level names in `source`, read without running it."""
    found = {}
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", None) in names:
            found[node.targets[0].id] = ast.literal_eval(node.value)
    return [found[name] for name in names]


def power(variance: float, spare: int, size: float, alpha: float = 0.05) -> float:
    """The chance that a coefficient of `size` noise standard deviations tests as significant."""
    critical = stats.f.ppf(1 - alpha, dfn=1, dfd=spare)
    return float(1 - stats.ncf.cdf(critical, dfn=1, dfd=spare, nc=size**2 / variance))


def column(source: str) -> dict:
    """What each candidate would write in the cells of the three-factor column."""
    best, entangled, variances = (series[1] for series in literals(source, "BEST", "MAX_R", "POWER_C"))
    cells = [get_omars_trade_off_table_entry(n, 3, display=False) for n in RUNS]
    return {
        "runs": list(RUNS),
        "D": [round(best[n][1], 3) for n in RUNS],
        "I": [round(best[n][3], 4) for n in RUNS],
        "entangled": [round(entangled[n], 2) for n in RUNS],
        "fit": [{"tag": cell.tag, "spare": cell.error_df} for cell in cells],
        "sizes": SIZES,
        # power[term][size][run]; None where the full model cannot be fitted
        "power": {
            term: [
                [round(power(variances[n][t], n - TERMS, s), 2) if n in variances else None for n in RUNS]
                for s in SIZES
            ]
            for t, term in enumerate(("main effect", "interaction", "quadratic"))
        },
    }


def table() -> dict:
    """The trade-off table: for each run count and number of factors, the fit and the spare runs."""
    printed = omars_trade_off_table(anchors=True, display=False)
    rows = []
    for runs, labels in printed.iterrows():
        cells = []
        for factors, label in labels.items():
            if not label:
                cells.append(None)
                continue
            cell = get_omars_trade_off_table_entry(int(runs), int(factors), display=False)
            mark = label.partition(" | ")[2]  # DSD or BBD: a standard design of this size
            cells.append(
                {
                    "tag": cell.tag,
                    "spare": cell.error_df,
                    "full": cell.min_runs_full,
                    **({"mark": mark} if mark else {}),
                }
            )
        rows.append({"runs": int(runs), "cells": cells})
    return {"factors": [int(k) for k in printed.columns], "rows": rows}


if __name__ == "__main__":
    if len(sys.argv) > 1:
        source = Path(sys.argv[1]).read_text()
    else:
        with urllib.request.urlopen(BOOK_FIGURE, timeout=30) as response:
            source = response.read().decode()
    data = {"column": column(source), "table": table()}
    (HERE / "omars.json").write_text(json.dumps(data, separators=(",", ":")) + "\n")
    c = data["column"]
    print("D / runs:", [round(d / n, 2) for d, n in zip(c["D"], c["runs"], strict=True)])
    print("I x runs:", [round(i * n, 1) for i, n in zip(c["I"], c["runs"], strict=True)])
    print("entangled:", dict(zip(c["runs"], c["entangled"], strict=True)))
    print("fit:", [f"{f['tag']} {f['spare']}" for f in c["fit"]])
    print(
        "power of a quadratic at 19 runs, effect size 1:", c["power"]["quadratic"][SIZES.index(1)][c["runs"].index(19)]
    )
