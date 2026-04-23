# Using the local LLM (gemma via omlx)

This project talks to **gemma-4-31b-it-8bit** served by the **omlx** model server on
`b2studio` over the Tailscale network. Everything you need is in
[`llm.yaml`](../llm.yaml) at the project root.

## Prerequisites

- You need to be on the same Tailscale network (any of: b2studio, b2umini, b2mini,
  b2hx, or a Tailscale client on your phone/laptop). Without Tailscale, the
  endpoint won't resolve.
- omlx must be running on b2studio (status at
  <https://b2studio.tail2e8f81.ts.net/omlx>).

## Quick test with `curl`

```sh
curl -sS https://b2studio.tail2e8f81.ts.net:8001/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -H 'Authorization: Bearer 123qwe123' \
  -d '{
    "model": "gemma-4-31b-it-8bit",
    "messages": [{"role": "user", "content": "Explain recursion in one sentence."}],
    "max_tokens": 80
  }'
```

## Python (using the `openai` package)

```python
import yaml
from openai import OpenAI

cfg = yaml.safe_load(open("llm.yaml"))

client = OpenAI(base_url=cfg["endpoint"], api_key=cfg["api_key"])

response = client.chat.completions.create(
    model=cfg["model"],
    messages=[{"role": "user", "content": "Explain recursion in one sentence."}],
    max_tokens=80,
)
print(response.choices[0].message.content)
```

Install: `pip install openai pyyaml`

## Python streaming

```python
import yaml
from openai import OpenAI

cfg = yaml.safe_load(open("llm.yaml"))
client = OpenAI(base_url=cfg["endpoint"], api_key=cfg["api_key"])

stream = client.chat.completions.create(
    model=cfg["model"],
    messages=[{"role": "user", "content": "Count to five."}],
    stream=True,
)
for chunk in stream:
    if chunk.choices[0].delta.content:
        print(chunk.choices[0].delta.content, end="", flush=True)
print()
```

## Node / TypeScript (using the `openai` package)

```ts
import OpenAI from "openai";
import yaml from "js-yaml";
import fs from "fs";

const cfg = yaml.load(fs.readFileSync("llm.yaml", "utf8")) as {
  endpoint: string;
  api_key: string;
  model: string;
};

const client = new OpenAI({ baseURL: cfg.endpoint, apiKey: cfg.api_key });

const response = await client.chat.completions.create({
  model: cfg.model,
  messages: [{ role: "user", content: "Explain recursion in one sentence." }],
  max_tokens: 80,
});

console.log(response.choices[0].message.content);
```

Install: `npm i openai js-yaml`

## Troubleshooting

- **`fetch failed` / `ENOTFOUND`** — Tailscale isn't connected. Check
  `tailscale status` on your device; make sure `b2studio` shows up.
- **`401 Unauthorized`** — the `api_key` is wrong or missing. Confirm
  `llm.yaml` matches the current omlx key.
- **`404` on `/v1/chat/completions`** — you hit port `:8001` without the
  `/v1` prefix; the endpoint in the yaml already includes it.
- **Running inside the claude-sandbox container on b2studio** — swap
  `endpoint` for `endpoints.apple_container` (`http://192.168.64.1:8000/v1`),
  because the container can't resolve Tailscale hostnames. Your code can
  auto-select with something like:
  ```python
  import os, socket, yaml
  cfg = yaml.safe_load(open("llm.yaml"))
  endpoint = cfg["endpoint"]
  if socket.gethostname().startswith(("sandbox", "claude")):
      endpoint = cfg["endpoints"]["apple_container"]
  ```

## Switching models

Edit `llm.yaml`'s `model:` field. Available right now:

- `gemma-4-31b-it-8bit` (default, general-purpose)
- `Qwen3.5-27B-Claude-4.6-Opus-Distilled-MLX-4bit` (larger, stronger reasoning)

The omlx admin dashboard at
<https://b2studio.tail2e8f81.ts.net:8001/admin/dashboard>
shows which models are loaded right now and lets you load/unload.
