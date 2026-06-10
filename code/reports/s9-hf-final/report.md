# Session 9 — Browser Comparison Agent Replay

_session id_: `s9-hf-final`

---

## 1. Original user goal

> Compare the top 3 most-liked Hugging Face models tagged for text-generation built on the Transformers library. For each, give the model name, parameter count or size, the number of likes, and a one-line description. Return a structured comparison.

## 2. Planner DAG

```mermaid
graph LR
    n_1["n:1<br/>planner<br/>complete"]
    n_2["n:2<br/>browser<br/>complete"]
    n_3["n:3<br/>distiller<br/>complete"]
    n_4["n:4<br/>formatter<br/>complete"]
    n_1 --> n_2
    n_2 --> n_3
    n_3 --> n_4
```

Plain-text fallback:

```
  n:1    planner            complete  
  n:2    browser            complete    ⟵ n:1
  n:3    distiller          complete    ⟵ n:2
  n:4    formatter          complete    ⟵ n:3
```

## 3. Browser path chosen

| field | value |
|-------|-------|
| node id | `n:2` |
| status | `complete` |
| cascade layer | **`deterministic`** |
| turns | 4 |
| final URL | https://huggingface.co/models?pipeline_tag=text-generation&library=transformers&sort=likes |
| goal | Click filter `Text Generation`, click filter `Transformers`, open Sort dropdown, click `Most likes`; extract the top 3 model cards. |

The Browser skill walks a four-layer cascade `extract → deterministic → a11y → vision`. The layer reported above is the one that produced the answer; the cascade stops at the first layer that succeeds.

## 4. Browser actions taken

| turn | action(s) | outcome |
|------|-----------|---------|
| 1 | `click(a:has-text('Text Generation'))` | ok |
| 2 | `click(a:has-text('Transformers'))` | ok |
| 3 | `click(button:has-text('Sort:'))` | ok |
| 4 | `click(button:has-text('Most likes'))` | ok |

## 5. Page-state screenshots

![deterministic_final](screens/deterministic_final.png)

*deterministic_final*

![deterministic_turn_02_after](screens/deterministic_turn_02_after.png)

*deterministic_turn_02_after*

![deterministic_turn_04_after](screens/deterministic_turn_04_after.png)

*deterministic_turn_04_after*


## 6. Extracted data

**Browser raw content (truncated 1500 chars):**

```
STRUCTURED_LISTING (top items pulled from <article> DOM):
1. deepseek-ai/DeepSeek-R1 | deepseek-ai/DeepSeek-R1 | Text Generation | • | 685B | • | Updated Mar 27, 2025 | • | 5.35M | • | • | 13.4k
2. meta-llama/Meta-Llama-3-8B | meta-llama/Meta-Llama-3-8B | Text Generation | • | 8B | • | Updated Sep 27, 2024 | • | 1.3M | • | • | 6.57k
3. meta-llama/Llama-3.1-8B-Instruct | meta-llama/Llama-3.1-8B-Instruct | Text Generation | • | 8B | • | Updated Sep 25, 2024 | • | 10M | • | • | 6.04k
4. bigscience/bloom | bigscience/bloom | Text Generation | • | 176B | • | Updated Jul 28, 2023 | • | 6.12k | • | 5.01k
5. openai/gpt-oss-120b | openai/gpt-oss-120b | Text Generation | • | 120B | • | Updated Aug 26, 2025 | • | 4.01M | • | • | 4.87k
6. meta-llama/Llama-2-7b-chat-hf | meta-llama/Llama-2-7b-chat-hf | Text Generation | • | 7B | • | Updated Apr 17, 2024 | • | 252k | • | 4.77k
7. deepseek-ai/DeepSeek-V4-Pro | deepseek-ai/DeepSeek-V4-Pro | Text Generation | • | 862B | • | Updated 2 days ago | • | 4.3M | • | • | 4.74k
8. openai/gpt-oss-20b | openai/gpt-oss-20b | Text Generation | • | 22B | • | Updated Aug 26, 2025 | • | 6.75M | • | • | 4.69k
9. meta-llama/Meta-Llama-3-8B-Instruct | meta-llama/Meta-Llama-3-8B-Instruct | Text Generation | • | 8B | • | Updated Jun 19, 2025 | • | 1.36M | • | • | 4.58k
10. mistralai/Mistral-7B-v0.1 | mistralai/Mistral-7B-v0.1 | Text Generation | • | 7B | • | Updated Jul 24, 2025 | • | 532k | • | • | 4.11k

TRAFILATURA_EXTRACT:
deepseek-ai/DeepSeek-R1
Text Generat…
```

**Distiller structured output:**

```json
{
  "models": [
    {
      "model_name": "deepseek-ai/DeepSeek-R1",
      "parameter_count": "685B",
      "likes": "13.4k",
      "one_line_description": "Text Generation model with 685B parameters"
    },
    {
      "model_name": "meta-llama/Meta-Llama-3-8B",
      "parameter_count": "8B",
      "likes": "6.57k",
      "one_line_description": "Text Generation model with 8B parameters"
    },
    {
      "model_name": "meta-llama/Llama-3.1-8B-Instruct",
      "parameter_count": "8B",
      "likes": "6.04k",
      "one_line_description": "Text Generation model with 8B parameters"
    }
  ],
  "source_evidence": {
    "active_filters": "Active filters: text-generation, transformers\n",
    "final_url": "https://huggingface.co/models?pipeline_tag=text-generation&library=transformers&sort=likes"
  }
}
```

## 7. Final comparison table

**Formatter final_answer:**

| model_name | parameter_count | likes | description |
|---|---|---|---|
| deepseek-ai/DeepSeek-R1 | 685B | 13.4k | Text Generation model with 685B parameters |
| meta-llama/Meta-Llama-3-8B | 8B | 6.57k | Text Generation model with 8B parameters |
| meta-llama/Llama-3.1-8B-Instruct | 8B | 6.04k | Text Generation model with 8B parameters |

---

**Raw formatter output:**

```json
{
  "final_answer": [
    {
      "model_name": "deepseek-ai/DeepSeek-R1",
      "parameter_count": "685B",
      "likes": "13.4k",
      "description": "Text Generation model with 685B parameters"
    },
    {
      "model_name": "meta-llama/Meta-Llama-3-8B",
      "parameter_count": "8B",
      "likes": "6.57k",
      "description": "Text Generation model with 8B parameters"
    },
    {
      "model_name": "meta-llama/Llama-3.1-8B-Instruct",
      "parameter_count": "8B",
      "likes": "6.04k",
      "description": "Text Generation model with 8B parameters"
    }
  ]
}
```

## 8. Turn count and cost summary

**Browser turns:** 4

| agent | provider | calls | in_tok | out_tok | latency_ms | ok | err | $ |
|-------|----------|-------|--------|---------|------------|----|-----|---|
| distiller | ollama | 1 | 3327 | 244 | 19303 | 1 | 0 | 0.0000 |
| formatter | cerebras | 1 | 706 | 265 | 1096 | 1 | 0 | 0.0005 |
| **total** | — | **2** | **4033** | **509** | **20399** | — | — | **$0.0005** |

---

## Appendix: full per-node trace

| node | skill | status | elapsed | provider | inputs |
|------|-------|--------|---------|----------|--------|
| `n:1` | planner | complete | — | recipe | USER_QUERY |
| `n:2` | browser | complete | 17.3s | — | USER_QUERY, n:1 |
| `n:3` | distiller | complete | 19.3s | ollama | n:2 |
| `n:4` | formatter | complete | 1.1s | cerebras | USER_QUERY, n:3 |
