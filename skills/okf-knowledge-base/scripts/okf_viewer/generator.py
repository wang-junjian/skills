# Vendored from github.com/GoogleCloudPlatform/open-knowledge-format
# (Apache License 2.0 - see LICENSE in this directory).
# Source tree: src/reference_agent/viewer/generator.py
# Local modifications vs upstream: internal imports rewritten to the
# self-contained `okf_viewer` package, plus the link-normalization patch
# in generator.py (_normalize_body_links/_normalize_resource, anchor-preserving;
# see ../../../references/generator-patch.md). Re-sync by re-applying.
# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#      http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from okf_viewer.document import (
    OKFDocument,
    OKFDocumentError,
    is_stale,
    normalize_verified,
    trust_tier,
)

_INDEX_NAME = "index.md"
_LINK_RE = re.compile(r"\]\(([^)\s]+\.md)(#[A-Za-z0-9_\-]*)?\)")
_TYPE_PALETTE = {
    "BigQuery Dataset": "#8b5cf6",
    "BigQuery Table": "#3b82f6",
    "Reference": "#10b981",
}
_DEFAULT_NODE_COLOR = "#94a3b8"


def _repo_root_abs(target: str, bundle_root: Path) -> "str | None":
    """Map a repo-root-absolute target (``/okf/partition/x.md``) to
    bundle-absolute form (``/partition/x.md``).

    Bundles conventionally live at ``<project>/okf/``; viewers rooted at the
    project (editors, repo-rooted previews) therefore use repo-root-absolute
    links. The bundled viewer resolves everything against the bundle root, so
    such targets must be stripped of the ``/{bundle_name}`` prefix — but only
    when the stripped path actually exists in the bundle (guards against a
    partition that happens to share the bundle directory's name).
    """
    prefix = "/" + bundle_root.name + "/"
    if target.startswith(prefix):
        rel = target[len(prefix):]
        if (bundle_root / rel).exists():
            return "/" + rel
    return None


def _rewrite_footnote_repo_paths(body: str, bundle_root: Path) -> str:
    """Rewrite repo-root-absolute paths in footnote definitions to
    bundle-relative form (``../src/...``).

    Footnote attribution lines like ``[^main-src]: /src/main.ts`` render as
    plain/linkified text whose base is viz.html's location (the bundle root).
    A leading ``/`` therefore resolves to the filesystem root — e.g.
    ``file:///src/main.ts`` — and a bare ``README.md`` would resolve inside
    the bundle where the file does not exist. Paths that exist relative to
    the bundle's parent (the host repository) but not inside the bundle are
    rewritten so they resolve from the bundle root. Only footnote-definition
    lines are touched, so code spans and prose mentioning ``/src/...`` stay
    intact.
    """
    repo_root = bundle_root.parent

    def _target(g: str) -> "str | None":
        p = g.lstrip("/")
        if (bundle_root / p).exists() or "://" in g:
            return None  # inside bundle, or a URL — leave alone
        if not (repo_root / p).exists():
            return None  # dangling path — leave as-is rather than guess
        rel = os.path.relpath((repo_root / p).resolve(), bundle_root.resolve())
        return rel.replace(os.sep, "/")

    def _rew(m: "re.Match[str]") -> str:
        mapped = _target(m.group(2))
        return m.group(0) if mapped is None else m.group(1) + mapped

    return re.sub(
        r"^(\[\^[A-Za-z0-9_\-]+\]: )(\S+)$", _rew, body, flags=re.MULTILINE
    )


def _normalize_body_links(body: str, doc_dir: Path, bundle_root: Path) -> str:
    """Rewrite doc-relative ``.md`` links in a body to bundle-absolute form.

    The viewer resolves links against the bundle root (viz.html's directory),
    while OKF concepts may use paths relative to their own directory. Rewriting
    to ``/partition/concept.md`` here lets the frontend's
    ``rewriteInternalLinks`` turn them into in-graph navigation and keeps
    ``_extract_links`` from dropping them.
    """
    root_resolved = bundle_root.resolve()

    def _abs(m: "re.Match[str]") -> str:
        target = m.group(1)
        if "://" in target or target.startswith("/"):
            mapped = _repo_root_abs(target, bundle_root) if target.startswith("/") else None
            if mapped is None:
                return m.group(0)
            return f"]({mapped})" + (m.group(2) or "")
        resolved = (doc_dir / target).resolve()
        try:
            rel = resolved.relative_to(root_resolved).as_posix()
        except ValueError:
            return m.group(0)  # link leaves the bundle; leave as-is
        return f"](/{rel})" + (m.group(2) or "")

    return _LINK_RE.sub(_abs, body)


def _normalize_resource(value: str, doc_dir: Path, bundle_root: Path) -> str:
    """Normalize a frontmatter path so it resolves against the bundle root.

    URLs and already-absolute paths pass through untouched. Paths that stay
    inside the bundle become bundle-root-relative (``tables/events_.md``);
    paths outside it keep the right number of ``../`` hops from the bundle
    root, so viz.html can follow them to the host repository.
    """
    if not value or "://" in value or value.startswith("/"):
        return value
    resolved = (doc_dir / value).resolve()
    root_resolved = bundle_root.resolve()
    try:
        return resolved.relative_to(root_resolved).as_posix()
    except ValueError:
        return Path(os.path.relpath(resolved, root_resolved)).as_posix()


@dataclass
class Concept:
    id: str
    type: str
    title: str
    description: str
    resource: str
    tags: list[str]
    body: str
    status: str = "stable"
    generated: dict[str, Any] = field(default_factory=dict)
    verified: list[dict[str, Any]] = field(default_factory=list)
    stale_after: str = ""
    sources: list[dict[str, Any]] = field(default_factory=list)
    trust_tier: str = "unverified"
    stale: bool = False
    links_to: list[str] = field(default_factory=list)

    def to_node(self) -> dict[str, Any]:
        color = _TYPE_PALETTE.get(self.type, _DEFAULT_NODE_COLOR)
        return {
            "data": {
                "id": self.id,
                "label": self.title or self.id,
                "type": self.type,
                "description": self.description,
                "resource": self.resource,
                "tags": self.tags,
                "status": self.status,
                "generated": self.generated,
                "verified": self.verified,
                "stale_after": self.stale_after,
                "sources": self.sources,
                "trust_tier": self.trust_tier,
                "stale": self.stale,
                "color": color,
                "size": 30 + min(60, len(self.body) // 200),
            }
        }


def _extract_links(body: str, doc_dir: Path, bundle_root: Path) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    bundle_root_resolved = bundle_root.resolve()
    for m in _LINK_RE.finditer(body):
        target = m.group(1)
        if "://" in target:
            continue
        if target.startswith("/"):
            # Repo-root-absolute form (/okf/...) first; fall back to
            # bundle-absolute form (SPEC §6.1).
            mapped = _repo_root_abs(target, bundle_root)
            rel = (mapped or target).lstrip("/")
        else:
            try:
                rel = (
                    (doc_dir / target).resolve().relative_to(bundle_root_resolved).as_posix()
                )
            except ValueError:
                continue
        if rel.endswith(".md"):
            rel = rel[:-3]
        if rel and rel not in seen:
            seen.add(rel)
            out.append(rel)
    return out


def _walk_concepts(bundle_root: Path) -> list[Concept]:
    concepts: list[Concept] = []
    for md_path in sorted(bundle_root.rglob("*.md")):
        if md_path.name == _INDEX_NAME:
            continue
        rel = md_path.relative_to(bundle_root).with_suffix("")
        concept_id = "/".join(rel.parts)
        try:
            doc = OKFDocument.parse(md_path.read_text(encoding="utf-8"))
        except OKFDocumentError:
            continue
        fm = doc.frontmatter or {}
        tags = fm.get("tags") or []
        if not isinstance(tags, list):
            tags = [str(tags)]
        generated = fm.get("generated") if isinstance(fm.get("generated"), dict) else {}
        sources = fm.get("sources")
        if isinstance(sources, dict):
            sources = [sources]
        elif not isinstance(sources, list):
            sources = []
        body = _rewrite_footnote_repo_paths(
            _normalize_body_links(doc.body or "", md_path.parent, bundle_root),
            bundle_root,
        )
        sources = [
            {
                **s,
                **(
                    {"resource": _normalize_resource(str(s.get("resource")), md_path.parent, bundle_root)}
                    if isinstance(s.get("resource"), str)
                    else {}
                ),
            }
            for s in sources
            if isinstance(s, dict)
        ]
        concept = Concept(
            id=concept_id,
            type=str(fm.get("type") or "Unknown"),
            title=str(fm.get("title") or concept_id),
            description=str(fm.get("description") or ""),
            resource=_normalize_resource(str(fm.get("resource") or ""), md_path.parent, bundle_root),
            tags=[str(t) for t in tags],
            body=body,
            status=str(fm.get("status") or "stable"),
            generated=generated or {},
            verified=normalize_verified(fm),
            stale_after=str(fm.get("stale_after") or ""),
            sources=sources,
            trust_tier=trust_tier(fm),
            stale=is_stale(fm),
            links_to=_extract_links(body, md_path.parent, bundle_root),
        )
        concepts.append(concept)
    return concepts


def _build_graph(concepts: list[Concept]) -> dict[str, Any]:
    ids = {c.id for c in concepts}
    nodes = [c.to_node() for c in concepts]
    edges: list[dict[str, Any]] = []
    seen_edges: set[tuple[str, str]] = set()
    for c in concepts:
        for target in c.links_to:
            if target == c.id or target not in ids:
                continue
            key = (c.id, target)
            if key in seen_edges:
                continue
            seen_edges.add(key)
            edges.append({
                "data": {
                    "id": f"{c.id}__{target}",
                    "source": c.id,
                    "target": target,
                }
            })
    bodies = {c.id: c.body for c in concepts}
    types = sorted({c.type for c in concepts})
    return {
        "nodes": nodes,
        "edges": edges,
        "bodies": bodies,
        "types": types,
        "palette": _TYPE_PALETTE,
    }


def _load_template() -> str:
    template_path = Path(__file__).parent / "templates" / "viz.html"
    return template_path.read_text(encoding="utf-8")


def _load_asset(name: str) -> str:
    asset_path = Path(__file__).parent / "static" / name
    return asset_path.read_text(encoding="utf-8")


def _load_vendor_js(name: str) -> str:
    """Load a vendored library for inlining into the single-file viz.html.

    Escapes ``</script`` (string/regex-safe: ``\\/`` === ``/`` in JS) so the
    inlined content cannot close its host <script> tag early.
    """
    path = Path(__file__).parent / "static" / "vendor" / name
    if not path.exists():
        raise FileNotFoundError(
            f"Vendored library missing: {path} — see static/vendor/PROVENANCE.md"
        )
    return path.read_text(encoding="utf-8").replace("</script", "<\\/script")


def generate_visualization(
    bundle_root: Path,
    out_path: Path,
    *,
    bundle_name: str | None = None,
) -> dict[str, int]:
    """Walk a bundle and write a single self-contained HTML visualization.

    Returns counts: {'concepts': N, 'edges': M, 'bytes': K}.
    """
    bundle_root = Path(bundle_root)
    out_path = Path(out_path)
    if not bundle_root.is_dir():
        raise FileNotFoundError(f"Bundle directory not found: {bundle_root}")

    concepts = _walk_concepts(bundle_root)
    graph = _build_graph(concepts)
    template = _load_template()
    css = _load_asset("viz.css")
    js = _load_asset("viz.js")
    name = bundle_name or bundle_root.resolve().name

    html = (
        template
        .replace("/*__VENDOR_CYTOSCAPE__*/", _load_vendor_js("cytoscape.min.js"))
        .replace("/*__VENDOR_MARKED__*/", _load_vendor_js("marked.min.js"))
        .replace("/*__VIZ_CSS__*/", css)
        .replace("/*__VIZ_JS__*/", js)
        .replace("__BUNDLE_NAME__", json.dumps(name))
        .replace("__BUNDLE_DATA__", json.dumps(graph, default=str))
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8")

    return {
        "concepts": len(concepts),
        "edges": len(graph["edges"]),
        "bytes": len(html.encode("utf-8")),
    }
