# Using LLMs (gemma, gemini, qwen) via the LiteLLM proxy

Josh-tutor routes **all** model calls through the **LiteLLM proxy** running on
b2studio. You pick a model by name — LiteLLM decides whether to call local omlx
(gemma, qwen) or Google Gemini, and we only ever hold a single key (the LiteLLM
master key).

## Available models

| Alias | Backend | Notes |
|---|---|---|
| `gemma-31b` | omlx (local MLX) | free; ~8-bit quant on b2studio |
| `qwen3-27b` | omlx (local MLX) | stronger reasoning; free; local |
| `gemini-2.5-flash` | Google Gemini 2.5 | balanced; stable GA |
| `gemini-2.5-flash-lite` | Google Gemini 2.5 | cheapest; fastest |
| `gemini-2.5-pro` | Google Gemini 2.5 | strongest 2.5; higher cost |
| `gemini-3-flash` | Google Gemini 3 (preview) | newer-gen flash; preview — may change |
| `gemini-3-pro` | Google Gemini 3 (preview) | newer-gen pro; preview |
| `gemini-3.1-flash-lite` | Google Gemini 3.1 (preview) | newest small/fast; preview |
| `gemini-3.1-pro` | Google Gemini 3.1 (preview) | newest-gen pro; preview — default for cloud |

Gemini-3 aliases map to the preview model IDs on Google's side. Google may
rename them at GA — the LiteLLM aliases are stable so your code isn't affected.

## Setup

1. Copy `backend/.env.example` → `backend/.env` (gitignored automatically).
2. Replace `sk-REPLACE_WITH_LITELLM_MASTER_KEY` with the current LiteLLM master
   key from `~/Developer/3rd_party/litellm/.env` on b2studio.
3. Pick the right `LLM_BASE_URL` based on where this backend runs:
   - Running **on b2studio** (recommended): `http://127.0.0.1:4000/v1`
   - Inside a **claude-sandbox container** on b2studio: `http://192.168.64.1:4000/v1`
   - From **any other tailnet device**: `https://b2studio.tail2e8f81.ts.net:8002/v1`

## Quick test with `curl`

```sh
curl -sS http://127.0.0.1:4000/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -H "Authorization: Bearer $LLM_API_KEY" \
  -d '{
    "model": "gemini-2.5-flash",
    "messages": [{"role": "user", "content": "Explain photosynthesis in one sentence."}],
    "max_tokens": 80
  }'
```

Swap `gemini-2.5-flash` → `gemma-31b` and you're on local hardware, no cloud
call at all. Same API shape either way.

## Python (existing `services/llm.py` client)

`backend/app/services/llm.py` already uses `openai.OpenAI(base_url=...,
api_key=...)`. It reads base_url/key/model from `settings` (which loads from
`.env` → `llm.yaml` → defaults). Nothing to change — just switch models:

```python
from backend.app.services import llm

# default (gemma-31b)
answer = llm.chat([{"role": "user", "content": "What is 9 × 12?"}])

# use Gemini for a more complex lesson plan
plan = llm.chat(
    [{"role": "user", "content": "Draft a 20-min lesson on photosynthesis."}],
    model="gemini-2.5-flash",
)

# use Qwen for a tough reasoning step
reasoned = llm.chat(
    [{"role": "user", "content": "Derive ideal gas law from first principles."}],
    model="qwen3-27b",
)
```

## Python streaming

```python
import asyncio
from backend.app.services import llm

async def demo():
    async for chunk in llm.stream_chat(
        [{"role": "user", "content": "Count to five."}],
        model="gemini-2.5-flash",
    ):
        print(chunk, end="", flush=True)
    print()

asyncio.run(demo())
```

## Model selection guidance

- **Default for lessons, explanations, quizzes:** `gemma-31b` — free, fast on
  Mac Studio, more than enough for CBSE-8 content.
- **When the response quality is not good enough** (math derivations, subtle
  language, advanced reasoning): bump to `gemini-2.5-flash` first, then
  `gemini-2.5-pro` if still lacking.
- **Heavy reasoning without leaving the LAN:** `qwen3-27b` as a local
  alternative to Gemini.

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `fetch failed` / `ENOTFOUND b2studio.tail2e8f81.ts.net` | Tailscale not connected on this device | `tailscale status` — reconnect |
| `401 Unauthorized` | `LLM_API_KEY` is wrong or empty | Re-copy from b2studio's `~/Developer/3rd_party/litellm/.env` |
| `502 Bad Gateway` | LiteLLM proxy is down | `ssh b2studio.local 'launchctl list \| grep litellm'` — kickstart if dead |
| 401 only on `gemini-*` models | Gemini key invalid/quota exhausted | Rotate on Google AI Studio, update b2studio's `GEMINI_API_KEY` |
| 401 only on `gemma-31b` / `qwen3-27b` | omlx gate key mismatch inside LiteLLM config | Edit `~/Developer/3rd_party/litellm/config.yaml` on b2studio |

## Rotating the LiteLLM master key

When the key needs to change, do it in one place and propagate:

```sh
# On b2studio
NEW_KEY="sk-$(openssl rand -hex 24)"
sed -i '' "s|^LITELLM_MASTER_KEY=.*|LITELLM_MASTER_KEY=$NEW_KEY|" \
  ~/Developer/3rd_party/litellm/.env
launchctl kickstart -k gui/$(id -u)/com.b2.litellm
echo $NEW_KEY
```

Then update `backend/.env` in every project using LiteLLM.
