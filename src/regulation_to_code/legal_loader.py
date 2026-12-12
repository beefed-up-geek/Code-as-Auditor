"""Load a regulation tree + description and expose prompt-context strings."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

Node = Dict[str, Any]

_CANONICAL_REF = re.compile(r"^(LAW_[AS]\d+(?:_\d+)?)")


@dataclass
class Regulation:
    name: str
    display_name: str
    description: str
    articles: List[Node]
    _by_var: Dict[str, Node] = field(default_factory=dict, repr=False)
    _by_id: Dict[str, Node] = field(default_factory=dict, repr=False)
    _parent_of: Dict[int, Optional[Node]] = field(default_factory=dict, repr=False)

    @classmethod
    def load(
        cls,
        json_path: Path | str,
        description_path: Path | str,
    ) -> "Regulation":
        json_path = Path(json_path).expanduser().resolve()
        description_path = Path(description_path).expanduser().resolve()
        for label, path in (
            ("regulation", json_path),
            ("description", description_path),
        ):
            if not path.exists():
                raise FileNotFoundError(f"{label} file not found: {path}")

        with json_path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)

        for required in ("name", "display_name", "articles"):
            if required not in data:
                raise ValueError(f"Regulation JSON missing field '{required}': {json_path}")
        if not isinstance(data["articles"], list):
            raise ValueError(f"'articles' must be a list of nodes: {json_path}")

        reg = cls(
            name=data["name"],
            display_name=data["display_name"],
            description=description_path.read_text(encoding="utf-8").rstrip(),
            articles=data["articles"],
        )
        reg._index()
        return reg

    def _index(self) -> None:
        def walk(node: Node, parent: Optional[Node]) -> None:
            var = (node.get("var_name") or "").strip()
            nid = (node.get("id") or "").strip()
            if var:
                self._by_var[var] = node
            if nid:
                self._by_id[nid] = node
            self._parent_of[id(node)] = parent
            for child in node.get("children") or []:
                walk(child, node)

        for root in self.articles:
            walk(root, None)

    def top_level_var_names(self) -> List[str]:
        return [n.get("var_name", "").strip() for n in self.articles if n.get("var_name")]

    def find(self, var_name: str) -> Node:
        node = self._by_var.get(var_name.strip())
        if node is None:
            raise KeyError(f"var_name '{var_name}' not found in {self.name}")
        return node

    def iter_subtree(self, var_name: str) -> Iterable[Node]:
        root = self.find(var_name)

        def walk(node: Node) -> Iterable[Node]:
            yield node
            for child in node.get("children") or []:
                yield from walk(child)

        return walk(root)

    def parent_of(self, node: Node) -> Optional[Node]:
        return self._parent_of.get(id(node))

    def context_strings(self, var_name: str) -> Dict[str, str]:
        """Return ``{full_string, target_string, reference_string}`` for the
        enclosing article subtree, the target line, and any cross-referenced
        article subtrees (or ``"N/A"``)."""
        target = self.find(var_name)
        enclosing = self._enclosing_article(target)
        return {
            "full_string": _format_subtree(enclosing),
            "target_string": _format_line(target),
            "reference_string": self._format_references(target),
        }

    def _enclosing_article(self, node: Node) -> Node:
        article_classes = {"조", "article", "section"}
        cur: Optional[Node] = node
        while cur is not None:
            cls = (cur.get("class") or "").strip().lower()
            if cls in article_classes:
                return cur
            cur = self.parent_of(cur)
        return node

    def _format_references(self, node: Node) -> str:
        raw_refs = node.get("references") or []
        if not raw_refs:
            return "N/A"
        blocks: List[str] = []
        seen: set[str] = set()
        for raw in raw_refs:
            canonical = self._canonicalize_ref(raw)
            if not canonical or canonical in seen:
                continue
            ref_node = self._by_var.get(raw.strip()) or self._by_var.get(canonical)
            if ref_node is None:
                continue
            seen.add(canonical)
            blocks.append(_format_subtree(self._enclosing_article(ref_node)))
        return "\n\n".join(blocks) if blocks else "N/A"

    @staticmethod
    def _canonicalize_ref(value: str) -> Optional[str]:
        if not value:
            return None
        match = _CANONICAL_REF.match(value.strip())
        return match.group(1) if match else None


def _format_line(node: Node) -> str:
    nid = (node.get("id") or "").strip()
    var = (node.get("var_name") or "").strip()
    title = (node.get("title") or "").strip()
    content = (node.get("content") or "").strip()
    if title and content:
        text = f"({title}) {content}"
    elif title:
        text = f"({title})"
    else:
        text = content
    return f"{nid} | {var} | {text}".rstrip()


def _format_subtree(node: Node) -> str:
    lines = [_format_line(node)]
    for child in node.get("children") or []:
        lines.append(_format_subtree(child))
    return "\n".join(lines)
