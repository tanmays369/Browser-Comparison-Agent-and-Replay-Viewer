# Session 9 — Browser Comparison Agent + Replay Viewer

Comparison task run end-to-end through the Session 8 DAG runtime using the
new Browser skill, plus an 8-section replay report.

## Task

> Compare the top 3 most-liked Hugging Face models tagged for text-generation
> built on the Transformers library. For each: model name, parameter count,
> likes, and a one-line description. Return a structured comparison.

This is a task `web_search` + `fetch_url` cannot do reliably: the result list
only exists after applying two filters and a sort, and the sorted listing is
re-rendered by client-side JavaScript.

## Result (run `s9-hf-final`)

| Model | Parameters | Likes | Description |
|---|---|---|---|
| deepseek-ai/DeepSeek-R1 | 685B | 13.4k | Text Generation model, 685B params |
| meta-llama/Meta-Llama-3-8B | 8B | 6.57k | Text Generation model, 8B params |
| meta-llama/Llama-3.1-8B-Instruct | 8B | 6.04k | Text Generation model, 8B params |

Final URL reached: `https://huggingface.co/models?pipeline_tag=text-generation&library=transformers&sort=likes`

## DAG

```
n:1 planner (recipe)  →  n:2 browser  →  n:3 distiller  →  n:4 formatter
```

- `n:2 browser` — Layer 2a deterministic, 4 clicks, 0 LLM calls
- `n:3 distiller` — ollama qwen2.5:7b, structured top-3 extraction
- `n:4 formatter` — cerebras gpt-oss-120b, renders the comparison table

## Browser actions (4 visible, ≥ 3 required)

| turn | action | selector |
|------|--------|----------|
| 1 | click | `a:has-text('Text Generation')` (Tasks filter) |
| 2 | click | `a:has-text('Transformers')` (Libraries filter) |
| 3 | click | `button:has-text('Sort:')` (open sort dropdown) |
| 4 | click | `button:has-text('Most likes')` (sort option) |

After the 4th click the helper waits `networkidle` so the post-XHR sorted
listing is captured, then extracts the top model cards structurally from the
`<article>` DOM (slugs survive the boundary; trafilatura alone dropped them).

## Cost (V9 ledger, this run)

| agent | provider | calls | in_tok | out_tok | $ |
|-------|----------|-------|--------|---------|---|
| distiller | ollama | 1 | 3327 | 244 | 0.0000 |
| formatter | cerebras | 1 | 706 | 265 | 0.0005 |
| **total** | — | **2** | **4033** | **509** | **$0.0005** |

The browser node made 0 LLM calls — the deterministic Layer 2a path is free.

## Files added / changed (no orchestrator edits)

- `code/compare_hf.py` — recipe entry point. Seeds the four-node plan on disk
  and hands off to `Executor.run(resume=True)`; `flow.py` is untouched.
- `code/browser/skill.py` — `_try_deterministic` extended: per-step screenshots
  under `state/sessions/<sid>/browser/browser_*/deterministic/`, `networkidle`
  wait after the click chain, structured `<article>` extraction, and per-step
  action records on `output.actions`.
- `code/report.py` — replay report generator. Emits the 8 required sections to
  `code/reports/<sid>/report.md` (+ `--html`).
- `llm_gatewayV9/agent_routing.yaml` — `formatter` pinned to a cloud model
  (cerebras): qwen2.5:7b emitted the comparison table as a JSON string with
  unescaped newlines (invalid JSON → empty `final_answer`). The fix routes the
  formatter to a cloud model rather than loosening the orchestrator's JSON
  parser.

## Replay report (8 sections)

`code/reports/s9-hf-final/report.md` (and `report.html`) contains:

1. Original user goal
2. Planner DAG (mermaid + ascii)
3. Browser path chosen (`deterministic`)
4. Browser actions taken (4 clicks)
5. Page-state screenshots (`reports/s9-hf-final/screens/`)
6. Extracted data (raw `<article>` listing + distiller JSON)
7. Final comparison table
8. Turn count + V9 cost ledger

## How to run

```bash
# 1. start the V9 gateway (port 8109)
cd llm_gatewayV9 && .venv/bin/python3 main.py &

# 2. run the comparison recipe (fresh session id)
cd code && uv run python compare_hf.py --sid s9-hf-final

# 3. generate the replay report
uv run python report.py s9-hf-final --html
```

Requires a local Ollama (`qwen2.5:7b`) for distiller and a reachable Cerebras
key (in `.env`) for the formatter. Playwright Chromium must be installed
(`uv run playwright install chromium`).
