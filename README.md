# Ox Alpha client

A dependency-free CLI for the **Ox Alpha** model (`stealth/ox-alpha`).

## Why there is no download

Ox Alpha ships as a hosted stealth preview: no weights, license, or model card
have been published, so there is nothing to run locally. Repositories on
Hugging Face carrying the name are unaffiliated with the model's provider and
their provenance is unverified — don't load them.

Access is over an OpenAI-compatible API. This client targets
[OpenRouter](https://openrouter.ai/stealth/ox-alpha); OpenCode Zen and Mercury
Cloud also serve the model and work via `--base-url`.

## Model facts

| | |
|---|---|
| Model id | `stealth/ox-alpha` |
| Context window | 1,048,576 tokens |
| Max output | 131,072 tokens |
| Input modalities | text, images, video |
| Price | free during the preview |

## Setup

```sh
export OPENROUTER_API_KEY=sk-or-...   # https://openrouter.ai/keys
```

Python 3.9+ and the standard library — nothing to install.

## Usage

```sh
./ox_alpha.py "summarize the CAP theorem"          # streams the answer
./ox_alpha.py "explain this" < traceback.txt        # stdin is appended to the prompt
./ox_alpha.py --image shot.png "what breaks here?"  # repeatable, inlined as a data: URL
./ox_alpha.py --system "answer in Russian" "hello"
./ox_alpha.py --no-stream --max-tokens 500 "..."
./ox_alpha.py --json "..."                          # raw API response
```

| Flag | Purpose |
|---|---|
| `--model` | override the model id (env: `OX_ALPHA_MODEL`) |
| `--base-url` | point at another provider (env: `OPENROUTER_BASE_URL`) |
| `--system` | system prompt |
| `--image PATH` | attach a local image, repeatable |
| `--temperature`, `--max-tokens` | sampling controls |
| `--no-stream` | wait for the whole response |
| `--json` | dump the raw JSON response |

`OPENROUTER_SITE_URL` and `OPENROUTER_SITE_NAME` set the optional OpenRouter
attribution headers.

## Using it from other tools

Any OpenAI-compatible client works — point it at
`https://openrouter.ai/api/v1`, use your OpenRouter key, and set the model to
`stealth/ox-alpha`.
