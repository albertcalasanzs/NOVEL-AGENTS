# Novel Agents

Novel Agents is a local reading, writing, and research workbench for Open WebUI. It uses MTPLX for inference and exposes its tools through a FastAPI server. The macOS launchers and preset tags retain the original Quality Agents name.

## What you can do

| Work | What the tools return |
| --- | --- |
| Read a novel or draft | Import Word, text, or Markdown. Get chapter readings with quotations, then map chronology, viewpoint, causal links, and promises across the work. |
| Read affect | Trace cues in a passage through appraisal, emotion, and action. The Explorer preset also supports reflective conversation. |
| Write or read verse | Generate short forms or examine what the imagery, rhythm, and line breaks do. |
| Research a question | Search SearXNG for snippets, or plan queries, read sources, and produce a cited report that identifies gaps and disagreements. |

Chapter analysis uses McKee for dramatic structure, Genette for narrative order and focalization, and affect theory for emotional dynamics. Findings distinguish quotation (`[TEXT]`), inference (`[INFER]`), interpretation (`[READ]`), and missing evidence (`[GAP]`). The analysis preserves disagreements between readings and gives no overall quality score.

For examples and a walkthrough, open [HANDBOOK.html](HANDBOOK.html) from your checkout.

## Setup

Use Python 3.10 or later and an existing MTPLX and Open WebUI installation. SearXNG is needed for search and deep research. The defaults target [MTPLX 2.13.3](https://github.com/youssofal/MTPLX/releases/tag/v2.13.3) with the Qwen3.8 Flash-Next Heretic-2 profile.

| Service | Default |
| --- | --- |
| MTPLX OpenAI API | `http://127.0.0.1:8000/v1` |
| Open WebUI | `http://127.0.0.1:8080` |
| SearXNG | `http://127.0.0.1:8888` |
| Novel Agents OpenAPI | `http://127.0.0.1:8090/openapi.json` |

1. From the repository directory, install the tool server dependencies and start it.

   ```bash
   python3 -m venv .venv
   .venv/bin/python -m pip install -r requirements.txt
   bin/stack.sh up
   ```

2. In your running Open WebUI, add an OpenAI-compatible connection to MTPLX with your engine's API key. Under **Admin Settings → Integrations → Tools**, add an OpenAPI server named **Novel Agents** with base URL `http://127.0.0.1:8090` and spec path `openapi.json`. Enable it from the chat's tools menu. These loopback addresses assume the services run on the same host. [Open WebUI setup guide](https://docs.openwebui.com/features/extensibility/plugin/tools/openapi-servers/open-webui/)
3. Optionally install the **Narrative analyst**, **Explorer**, **Poet**, and **Researcher** presets after Open WebUI has created its database and first user. This updates those four model records in the local SQLite database. Reload Open WebUI afterwards.

   ```bash
   .venv/bin/python bin/install-presets.py
   ```

On macOS, **Start Quality Agents.command** starts the tool server and opens Open WebUI. **Stop Quality Agents.command** stops the tool server started from this checkout. Manage MTPLX, Open WebUI, and SearXNG separately. If you have the `open-webui` executable on your path, `bin/open-webui.sh` can start it in the foreground.

### Configuration

Export overrides in the shell that launches the server or installs presets. Restart the tool server to apply changes.

| Variable | Purpose |
| --- | --- |
| `QA_LLM_BASE_URL` | MTPLX OpenAI-compatible endpoint, including `/v1` |
| `QA_LLM_MODEL` | Model ID advertised by MTPLX. Defaults to `qwen3.8-flash-next-heretic-2-mtplx-optimized-speed` |
| `QA_LLM_API_KEY` or `QA_LLM_API_KEY_FILE` | Engine credential. The file defaults to MTPLX's standard local key file |
| `QA_SEARX_URL` | SearXNG base URL. Enable JSON search on the instance |
| `QA_OWUI_DATA` | Open WebUI data directory for uploads and presets. Defaults to `~/open-webui-data`. Use `$HOME/.open-webui-mtplx` for an older installation |
| `QA_OWUI_URL` | URL opened by the macOS launcher |
| `QA_PORT` and `QA_TIMEOUT` | Tool server port and model request timeout in seconds |

Research can use web, small-web, academic, primary-text, news, and code indexes. Results depend on which engines SearXNG enables. Configure Open WebUI's own Web Search switch in Open WebUI.

## Try it with a manuscript

1. Attach the original `.docx` or give the tools its filename or full path. Ask to import it under a short name such as `draft`. The import reads original Word heading styles, which can disappear when an attachment is flattened into chat text.
2. Ask for a chapter reading, for example “Read chapter 4 of draft and show me where the protagonist's objective changes.” Use `deep` for one chapter or `fast` for a batch.
3. Ask to map the sequence across the manuscript. The first pass reads each chapter. Subsequent passes can reuse cached chapter readings. Use `analysis_status` to see which chapters have cached results.

Manuscripts and analysis caches live in `var/corpora/`. The tools accept filesystem paths and can read Open WebUI uploads, so keep the unauthenticated tool server on loopback. With local MTPLX, model requests stay on the host. Web research sends queries to search providers and fetches source pages.

## Project layout

- [qagents/server/app.py](qagents/server/app.py) defines the OpenAPI tools and request schemas.
- [qagents/prompts/](qagents/prompts/) holds the task prompts, critical lenses, and evidence rules.
- [qagents/llm.py](qagents/llm.py) handles MTPLX requests, reasoning modes, and JSON recovery.
- [qagents/narrative/](qagents/narrative/), [qagents/affect/](qagents/affect/), [qagents/poetics/](qagents/poetics/), and [qagents/research/](qagents/research/) implement the workflows.
- [bin/](bin/) contains launchers, the preset installer, and optional SearXNG Docker controls. Server logs go to `var/server.log`.
