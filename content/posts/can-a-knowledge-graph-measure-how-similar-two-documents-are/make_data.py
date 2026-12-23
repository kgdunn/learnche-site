"""The data behind this article's two figures: map.json, written beside this file.

It is a summary of the concept map of the book's chapter on designed experiments (kgdunn/pid-book,
knowledge-graph/doe_kg_map.json), which also records what a second textbook says: for each term,
whether that textbook defines it as the chapter does (`also`), and the other names under which the
term was found (`found_as`). The textbooks are not named there, and their words are not kept.

    python make_data.py [path/to/doe_kg_map.json]
"""

import json
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent
MAP = "https://raw.githubusercontent.com/kgdunn/pid-book/HEAD/knowledge-graph/doe_kg_map.json"
TEXTBOOK = "reviewed_text_2"  # the general textbook on designed experiments: the one whose terms were compared
# Five of the chapter's terms that the textbook calls something else, for the reader to match.
PAIRS = ["Run", "Disturbance", "Standard order", "Interaction", "Model matrix X"]


def summary(graph: dict) -> dict:
    """Counts of terms and links, the pairs to match, and each topic with what only the chapter has on it."""
    terms, links = graph["nodes"], graph["edges"]
    by_name = {term["name"]: term for term in terms}
    topics = []
    for topic in graph["clusters"]:
        own = sorted((term for term in terms if term["cluster"] == topic["id"]), key=lambda term: term["order"])
        same = [term["name"] for term in own if TEXTBOOK in term["also"]]
        topics.append(
            {
                "name": topic["short"],
                "long": topic["name"],
                "terms": len(own),
                "same": len(same),
                "only": [term["name"] for term in own if term["name"] not in same],
            }
        )
    return {
        "terms": len(terms),
        "same": sum(TEXTBOOK in term["also"] for term in terms),
        "renamed": sum(bool(term["found_as"]) for term in terms),
        "links": len(links),
        "backed": sum(bool(link["also"]) for link in links),
        "pairs": [[name, by_name[name]["found_as"][0]] for name in PAIRS],
        "topics": topics,
    }


if __name__ == "__main__":
    if len(sys.argv) > 1:
        graph = json.loads(Path(sys.argv[1]).read_text())
    else:
        with urllib.request.urlopen(MAP, timeout=30) as response:
            graph = json.load(response)
    data = summary(graph)
    assert sum(topic["terms"] for topic in data["topics"]) == data["terms"]
    assert sum(topic["same"] for topic in data["topics"]) == data["same"]
    (HERE / "map.json").write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False) + "\n")
    print({key: data[key] for key in ("terms", "same", "renamed", "links", "backed")})
    print(data["pairs"])
    print([(topic["name"], topic["same"], topic["terms"]) for topic in data["topics"]])
