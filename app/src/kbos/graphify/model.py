"""The graph: typed nodes and typed edges, every edge labelled EXTRACTED (read straight from a file) or INFERRED
(a name match or a model's guess, with a confidence). Saved as graph.json (factory/contracts/graph.schema.json)."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

SCHEMA = "kbos.graph/1"
EXTRACTED, INFERRED = "EXTRACTED", "INFERRED"

NODE_KINDS = ("folder", "file", "module", "class", "function", "method", "table", "view", "script", "command",
              "package", "doc", "section", "image", "media", "concept", "wiki_page",
              "term")                                              # term: a vocabulary term (vocab/graph.py)
EDGE_TYPES = ("contains", "defines", "imports", "calls", "inherits", "defines_table", "references_table",
              "reads_table", "writes_table", "runs", "links_to", "mentions", "documents",
              "explains", "implements", "related_to", "depicts",
              # the business vocabulary (factory/config/vocabulary/relations.yaml) + a document tagged with a term
              "serves", "realizes", "accesses", "triggers", "flows-to", "assigned-to", "composed-of", "located-at",
              "influences", "associated-with", "broader", "tagged_with")


@dataclass
class Node:
    id: str
    kind: str
    label: str
    file: str = ""          # path relative to the scanned folder ("" for packages, commands, concepts)
    line: int = 0
    lang: str = ""
    summary: str = ""       # first docstring / heading line, short
    community: int = -1
    degree: int = 0


@dataclass
class Edge:
    src: str
    dst: str
    type: str
    provenance: str = EXTRACTED
    confidence: float = 1.0
    evidence: str = ""      # "path:line" where the link was seen, or the model's reason for an inferred one


@dataclass
class Graph:
    name: str
    root: str
    nodes: dict[str, Node] = field(default_factory=dict)
    edges: list[Edge] = field(default_factory=list)
    meta: dict = field(default_factory=dict)
    _seen: dict[tuple[str, str, str], int] = field(default_factory=dict, repr=False)

    def add_node(self, node: Node) -> Node:
        old = self.nodes.get(node.id)
        if old is None:
            self.nodes[node.id] = node
            return node
        for k in ("file", "line", "lang", "summary"):        # a placeholder (e.g. a package) gets filled in later
            if not getattr(old, k) and getattr(node, k):
                setattr(old, k, getattr(node, k))
        return old

    def add_edge(self, edge: Edge) -> None:
        """One edge per (src, dst, type): an extracted sighting beats an inferred one, else the higher confidence."""
        if edge.src == edge.dst or edge.src not in self.nodes or edge.dst not in self.nodes:
            return
        key = (edge.src, edge.dst, edge.type)
        i = self._seen.get(key)
        if i is None:
            self._seen[key] = len(self.edges)
            self.edges.append(edge)
            return
        old = self.edges[i]
        if (edge.provenance == EXTRACTED and old.provenance != EXTRACTED) or (
                edge.provenance == old.provenance and edge.confidence > old.confidence):
            self.edges[i] = edge

    def to_json(self) -> dict:
        return {"schema": SCHEMA, "name": self.name, "root": self.root, **self.meta,
                "nodes": [asdict(n) for n in self.nodes.values()],
                "edges": [asdict(e) for e in self.edges]}

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.to_json(), ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)

    @classmethod
    def load(cls, path: Path) -> "Graph":
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        g = cls(raw.get("name", ""), raw.get("root", ""),
                meta={k: v for k, v in raw.items() if k not in ("schema", "name", "root", "nodes", "edges")})
        for n in raw.get("nodes", []):
            g.nodes[n["id"]] = Node(**n)
        for e in raw.get("edges", []):
            g.edges.append(Edge(**e))
        return g
