"""Replay report generator for a Session-9 browser-comparison run.

Reads a persisted session under `state/sessions/<sid>/` and emits a
single Markdown file at `reports/<sid>.md` that surfaces the eight
sections the brief asks for:

  1. Original user goal
  2. Planner DAG (mermaid)
  3. Browser path chosen
  4. Browser actions taken (per-turn table)
  5. Page-state screenshots (copied into the report dir)
  6. Extracted data (raw browser content + distiller fields)
  7. Final comparison table (formatter output)
  8. Turn count + V9 cost ledger by agent

Usage:
    uv run python report.py <session_id>          # emits reports/<sid>.md
    uv run python report.py <session_id> --html   # also emits reports/<sid>.html

The orchestrator is not touched; this is a read-only walker over
the same on-disk artefacts replay.py uses, plus the V9 cost-by-agent
endpoint.
"""
from __future__ import annotations

import argparse
import html
import json
import shutil
import sys
from pathlib import Path
from typing import Any

import httpx
import networkx as nx

from persistence import SessionStore, SESSIONS_ROOT
from schemas import NodeState

REPORTS_ROOT = Path(__file__).parent / "reports"
GATEWAY_URL = "http://localhost:8109"


# ── helpers ─────────────────────────────────────────────────────────────────
def _load_graph(sid: str) -> nx.DiGraph | None:
    g_path = SESSIONS_ROOT / sid / "graph.json"
    if not g_path.exists():
        return None
    payload = json.loads(g_path.read_text())
    return nx.node_link_graph(payload, edges="edges", directed=True)


def _cost_by_agent(session: str) -> dict[str, Any] | None:
    try:
        with httpx.Client(timeout=5.0) as c:
            r = c.get(f"{GATEWAY_URL}/v1/cost/by_agent", params={"session": session})
            if r.status_code != 200:
                return None
            return r.json()
    except Exception:
        return None


def _browser_state_dir(sid: str) -> Path | None:
    """`browser/browser_<unix-ts>/` is the per-run artefacts dir for the
    Browser skill — find the most recent one for this session."""
    root = SESSIONS_ROOT / sid / "browser"
    if not root.exists():
        return None
    dirs = sorted(root.glob("browser_*"), key=lambda p: p.stat().st_mtime)
    return dirs[-1] if dirs else None


def _shorten(s: str | None, n: int = 400) -> str:
    if not s:
        return ""
    s = s.replace("\r", "")
    return s if len(s) <= n else s[:n] + "…"


# ── section renderers ──────────────────────────────────────────────────────
def render_dag_mermaid(g: nx.DiGraph) -> str:
    """Mermaid graph: nodes coloured by skill, edges directed."""
    lines = ["```mermaid", "graph LR"]
    for nid, d in g.nodes(data=True):
        skill = d.get("skill", "?")
        status = d.get("status", "?")
        safe = nid.replace(":", "_")
        label = f"{nid}<br/>{skill}<br/>{status}"
        lines.append(f"    {safe}[\"{label}\"]")
    for u, v in g.edges:
        lines.append(f"    {u.replace(':', '_')} --> {v.replace(':', '_')}")
    lines.append("```")
    return "\n".join(lines)


def render_dag_ascii(g: nx.DiGraph) -> str:
    """Plain-text fallback if mermaid isn't rendered."""
    lines = []
    for nid in nx.topological_sort(g):
        d = g.nodes[nid]
        preds = list(g.predecessors(nid))
        line = f"  {nid:<6s} {d.get('skill','?'):<18s} {d.get('status','?'):<10s}"
        if preds:
            line += f"  ⟵ {', '.join(preds)}"
        lines.append(line)
    return "```\n" + "\n".join(lines) + "\n```"


def find_browser_node(states: list[NodeState]) -> NodeState | None:
    """Pick the LAST complete browser node — recovery may have queued
    multiple, the final one is the one whose output the formatter used."""
    browsers = [s for s in states if s.skill == "browser" and s.status == "complete"]
    if browsers:
        return browsers[-1]
    failed = [s for s in states if s.skill == "browser"]
    return failed[-1] if failed else None


def render_browser_path(browser: NodeState | None) -> str:
    if not browser:
        return "_no browser node in this session_"
    out = (browser.result.output if browser.result else {}) or {}
    err_code = browser.result.error_code if browser.result else None
    path = out.get("path") or "—"
    final_url = out.get("final_url") or "—"
    turns = out.get("turns", 0) or 0
    status = browser.status
    err = browser.result.error if browser.result else None
    lines = [
        "| field | value |",
        "|-------|-------|",
        f"| node id | `{browser.node_id}` |",
        f"| status | `{status}` |",
        f"| cascade layer | **`{path}`** |",
        f"| turns | {turns} |",
        f"| final URL | {final_url} |",
        f"| goal | {out.get('goal','—')} |",
    ]
    if err_code:
        lines.append(f"| error_code | `{err_code}` |")
    if err:
        lines.append(f"| error | `{_shorten(err, 200)}` |")
    return "\n".join(lines)


def render_browser_actions(browser: NodeState | None) -> str:
    if not browser or not browser.result:
        return "_no browser actions captured_"
    actions = (browser.result.output or {}).get("actions") or []
    if not actions:
        return "_no per-turn actions persisted on this node (skill returned early)_"
    lines = ["| turn | action(s) | outcome |", "|------|-----------|---------|"]
    for entry in actions:
        turn = entry.get("turn", "?")
        acts = entry.get("actions") or []
        acts_str = ", ".join(_fmt_action(a) for a in acts[:3]) or "—"
        outcome = _shorten(str(entry.get("outcome", "")), 80)
        lines.append(f"| {turn} | `{acts_str}` | {outcome} |")
    return "\n".join(lines)


def _fmt_action(a: dict) -> str:
    """Render one action across both record shapes the Browser skill
    emits: the a11y / vision drivers log `{type, mark|value}`; the
    Layer-2a deterministic path logs `{action, selector|value}`."""
    kind = a.get("type") or a.get("action") or "?"
    arg = (a.get("mark") or a.get("selector") or a.get("value") or "")
    return f"{kind}({arg})"


def copy_screenshots(sid: str, report_dir: Path,
                     limit: int = 6) -> list[Path]:
    """Copy the first/last few turn screenshots into reports/<sid>/screens/."""
    src_root = _browser_state_dir(sid)
    if not src_root:
        return []
    dst = report_dir / "screens"
    dst.mkdir(parents=True, exist_ok=True)
    copied: list[Path] = []
    for layer_dir in sorted(src_root.iterdir()):
        if not layer_dir.is_dir():
            continue
        # a11y / vision drivers write `turn_NN_raw.png`; the Layer-2a
        # deterministic path writes `turn_NN_after.png` plus a
        # `turn_00_initial.png` and a `final.png`. Accept all of them so
        # the report shows evidence whatever layer the cascade landed on.
        pngs = sorted(
            list(layer_dir.glob("turn_*_raw.png"))
            + list(layer_dir.glob("turn_*_after.png"))
            + list(layer_dir.glob("turn_*_initial.png"))
            + list(layer_dir.glob("final.png"))
        )
        # First, middle, last — keeps the report short but representative.
        picks = []
        if pngs:
            picks.append(pngs[0])
            if len(pngs) > 2:
                picks.append(pngs[len(pngs) // 2])
            if len(pngs) > 1:
                picks.append(pngs[-1])
        for p in picks[:limit]:
            target = dst / f"{layer_dir.name}_{p.name}"
            shutil.copy(p, target)
            copied.append(target)
    return copied


def render_screenshots(sid: str, report_dir: Path) -> str:
    pics = copy_screenshots(sid, report_dir)
    if not pics:
        return "_no screenshots captured (cascade returned at Layer 1 / failed before Playwright launch)_"
    blocks = []
    for p in pics:
        rel = p.relative_to(report_dir).as_posix()
        blocks.append(f"![{p.stem}]({rel})\n\n*{p.stem}*\n")
    return "\n".join(blocks)


def render_extracted(browser: NodeState | None,
                     distiller: NodeState | None) -> str:
    blocks = []
    if browser and browser.result:
        content = (browser.result.output or {}).get("content")
        if content:
            blocks.append("**Browser raw content (truncated 1500 chars):**\n\n```\n"
                          + _shorten(content, 1500) + "\n```")
    if distiller and distiller.result:
        try:
            blocks.append("**Distiller structured output:**\n\n```json\n"
                          + json.dumps(distiller.result.output, indent=2, default=str)[:3000]
                          + "\n```")
        except Exception as e:
            blocks.append(f"_distiller output not JSON-serialisable: {e}_")
    return "\n\n".join(blocks) or "_no extracted data on this run_"


def render_comparison_table(formatter: NodeState | None) -> str:
    if not formatter or not formatter.result:
        return "_no formatter output on this run_"
    out = formatter.result.output or {}
    fa = out.get("final_answer")
    if fa is None:
        fa = out.get("answer") or ""
    # The Formatter is free to return final_answer as either a ready
    # markdown-table string OR a list of row-objects (cloud models pick
    # either shape run-to-run). Render both into a markdown table so §7
    # is always a real comparison table, not a raw list repr.
    rendered = _as_markdown_table(fa)
    return (f"**Formatter final_answer:**\n\n{rendered}\n\n---\n\n"
            f"**Raw formatter output:**\n\n```json\n"
            f"{json.dumps(out, indent=2, default=str)[:3000]}\n```")


def _as_markdown_table(fa: Any) -> str:
    """Coerce a formatter `final_answer` into markdown. Strings pass
    through (already a table or prose); a list of dicts becomes a
    pipe table keyed on the union of the rows' fields."""
    if isinstance(fa, str):
        return fa
    if isinstance(fa, list) and fa and all(isinstance(r, dict) for r in fa):
        cols: list[str] = []
        for row in fa:
            for k in row:
                if k not in cols:
                    cols.append(k)
        header = "| " + " | ".join(cols) + " |"
        sep = "|" + "|".join("---" for _ in cols) + "|"
        body = [
            "| " + " | ".join(str(row.get(c, "")) for c in cols) + " |"
            for row in fa
        ]
        return "\n".join([header, sep, *body])
    return f"```json\n{json.dumps(fa, indent=2, default=str)[:1500]}\n```"


def render_cost_summary(states: list[NodeState], browser: NodeState | None,
                       cost_payload: dict | None) -> str:
    total_turns = 0
    if browser and browser.result:
        total_turns = (browser.result.output or {}).get("turns", 0) or 0
    lines = [f"**Browser turns:** {total_turns}\n"]
    if not cost_payload:
        lines.append("_V9 cost ledger unavailable for this session (gateway down or "
                     "session never tagged its calls)_")
        return "\n".join(lines)
    lines.append("| agent | provider | calls | in_tok | out_tok | latency_ms | ok | err | $ |")
    lines.append("|-------|----------|-------|--------|---------|------------|----|-----|---|")
    grand_in = grand_out = grand_calls = grand_lat = 0
    grand_dollar = 0.0
    for agent, rows in cost_payload.items():
        for r in rows:
            lines.append(
                f"| {r['agent']} | {r['provider']} | {r['calls']} | "
                f"{r['in_tok']} | {r['out_tok']} | {r['total_latency_ms']} | "
                f"{r['ok']} | {r['errors']} | "
                f"{r['dollars']:.4f} |"
            )
            grand_in += r["in_tok"]
            grand_out += r["out_tok"]
            grand_calls += r["calls"]
            grand_lat += r["total_latency_ms"]
            grand_dollar += r["dollars"]
    lines.append(f"| **total** | — | **{grand_calls}** | **{grand_in}** | "
                 f"**{grand_out}** | **{grand_lat}** | — | — | **${grand_dollar:.4f}** |")
    return "\n".join(lines)


# ── report assembly ────────────────────────────────────────────────────────
def render_report(sid: str) -> Path:
    store = SessionStore(sid)
    query = store.read_query()
    states = store.read_all_nodes()
    graph = _load_graph(sid)
    if graph is None:
        raise SystemExit(f"report: no graph.json under state/sessions/{sid}/")

    REPORTS_ROOT.mkdir(parents=True, exist_ok=True)
    report_dir = REPORTS_ROOT / sid
    report_dir.mkdir(parents=True, exist_ok=True)

    browser = find_browser_node(states)
    distiller = next((s for s in states if s.skill == "distiller" and s.status == "complete"), None)
    formatter = next((s for s in reversed(states) if s.skill == "formatter" and s.status == "complete"), None)
    cost = _cost_by_agent(sid)

    md = []
    md.append(f"# Session 9 — Browser Comparison Agent Replay")
    md.append("")
    md.append(f"_session id_: `{sid}`")
    md.append("")
    md.append("---")
    md.append("")

    md.append("## 1. Original user goal")
    md.append("")
    md.append(f"> {query}")
    md.append("")

    md.append("## 2. Planner DAG")
    md.append("")
    md.append(render_dag_mermaid(graph))
    md.append("")
    md.append("Plain-text fallback:")
    md.append("")
    md.append(render_dag_ascii(graph))
    md.append("")

    md.append("## 3. Browser path chosen")
    md.append("")
    md.append(render_browser_path(browser))
    md.append("")
    md.append("The Browser skill walks a four-layer cascade "
              "`extract → deterministic → a11y → vision`. The layer reported "
              "above is the one that produced the answer; the cascade stops "
              "at the first layer that succeeds.")
    md.append("")

    md.append("## 4. Browser actions taken")
    md.append("")
    md.append(render_browser_actions(browser))
    md.append("")

    md.append("## 5. Page-state screenshots")
    md.append("")
    md.append(render_screenshots(sid, report_dir))
    md.append("")

    md.append("## 6. Extracted data")
    md.append("")
    md.append(render_extracted(browser, distiller))
    md.append("")

    md.append("## 7. Final comparison table")
    md.append("")
    md.append(render_comparison_table(formatter))
    md.append("")

    md.append("## 8. Turn count and cost summary")
    md.append("")
    md.append(render_cost_summary(states, browser, cost))
    md.append("")

    md.append("---")
    md.append("")
    md.append("## Appendix: full per-node trace")
    md.append("")
    md.append("| node | skill | status | elapsed | provider | inputs |")
    md.append("|------|-------|--------|---------|----------|--------|")
    for st in states:
        r = st.result
        elapsed = f"{r.elapsed_s:.1f}s" if r and r.elapsed_s else "—"
        provider = (r.provider or "—") if r else "—"
        inputs = ", ".join(st.inputs) or "—"
        md.append(f"| `{st.node_id}` | {st.skill} | {st.status} | {elapsed} | "
                  f"{provider} | {inputs} |")
    md.append("")

    out_path = report_dir / "report.md"
    out_path.write_text("\n".join(md))
    return out_path


def md_to_html(md_path: Path) -> Path:
    """Minimal HTML wrapper. Keeps mermaid + images viewable in a browser
    without pulling a markdown-to-HTML library."""
    html_path = md_path.with_suffix(".html")
    body = md_path.read_text()
    safe = html.escape(body).replace("\n", "<br>\n")
    html_path.write_text(
        "<!DOCTYPE html>\n<html><head><meta charset='utf-8'>"
        "<title>S9 replay</title>"
        "<style>body{font-family:sans-serif;max-width:960px;margin:auto;"
        "padding:1.5em;line-height:1.5}img{max-width:100%}</style>"
        "</head><body>\n"
        f"<pre style='white-space:pre-wrap;font-family:sans-serif'>{safe}</pre>"
        "</body></html>"
    )
    return html_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("session_id")
    parser.add_argument("--html", action="store_true",
                        help="also emit reports/<sid>/report.html")
    args = parser.parse_args()
    out = render_report(args.session_id)
    print(f"report: {out}")
    if args.html:
        h = md_to_html(out)
        print(f"html:   {h}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
