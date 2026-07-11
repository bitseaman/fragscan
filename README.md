# fragscan

Automated intelligence fragment scanning and deep analysis for global events and super trends.

## What is fragscan?

fragscan scans global information sources (RSS, web search, government contracts, SEC filings, manual input) for **important information fragments**, then uses an LLM to explain:

- **Why selected**: why this fragment is a signal rather than noise
- **Importance**: why it matters in the context of the current super trend
- **Impact**: likely subsequent effects and who will be affected

The current super trend is **Artificial Intelligence** and can be dynamically updated.

## Quick start

```bash
# Install dependencies
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Initialize default AI trend and sample sources
fragscan init

# Ingest a sample text file and analyze it
fragscan ingest samples/sample.txt

# Show the analyzed fragment
fragscan show-fragment 1

# Generate a report for the AI trend
fragscan report --trend ai
```

## Configuration

Copy `.env.example` to `.env` and set your LLM API key:

```bash
cp .env.example .env
```

```env
# Use mock for testing without an API key
LLM_PROVIDER=mock

# Or connect to a real LLM
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4o-mini

# DeepSeek also works via the OpenAI-compatible client
LLM_PROVIDER=deepseek
DEEPSEEK_API_KEY=...
```

## CLI usage

```bash
# Add a super trend
fragscan add-trend --id semiconductors --name "Semiconductors" \
  --keyword chip --keyword semiconductor --keyword GPU --priority 9

# Add a source
fragscan add-source --id rss-defenseone --name "Defense One" --type rss \
  --url https://www.defenseone.com/feed/ --domain military --domain technology

# Run the full pipeline
fragscan run

# List fragments
fragscan list-fragments --trend ai --limit 10

# Show statistics
fragscan stats
```

## API usage

Start the FastAPI server:

```bash
uvicorn fragscan.api.app:app --reload --host 0.0.0.0 --port 8000
```

Example endpoints:

```bash
curl http://localhost:8000/health
curl http://localhost:8000/fragments
curl -X POST "http://localhost:8000/analyze?title=Demo&content=AI+is+transforming..."
curl -X POST http://localhost:8000/run
```

## Architecture

```
┌─────────────┐   ┌─────────────┐   ┌─────────────┐   ┌─────────────┐
│   Sources   │──▶│   Scanners  │──▶│   Analyzer  │──▶│   Storage   │
│  RSS/Web/   │   │  (pluggable)│   │  LLM-based  │   │   SQLite    │
│  Manual/... │   │             │   │  fragment   │   │             │
└─────────────┘   └─────────────┘   │  analysis   │   └──────┬──────┘
                                    └─────────────┘          │
                                                               │
                                    ┌─────────────┐            │
                                    │ TrendMatcher│◀───────────┘
                                    │  correlate  │
                                    └─────────────┘
```

- **Models**: Pydantic models for sources, trends, raw items, fragments, events, and reports.
- **Storage**: SQLite with `BaseStore` abstraction for easy swapping.
- **Scanners**: pluggable `BaseScanner` with `RSSScanner`, `ManualScanner`, and `WebSearchScanner` placeholders.
- **LLM**: `BaseLLMClient` with `OpenAIClient` and `MockLLMClient` for testing.
- **Analysis**: `FragmentAnalyzer` produces structured analysis; `TrendMatcher` correlates fragments into events.
- **Outputs**: CLI (`fragscan`) and FastAPI (`fragscan.api.app`).

## Adding a new source

Implement `BaseScanner`:

```python
from fragscan.models import RawItem, Source
from fragscan.scanners.base import BaseScanner

class MyScanner(BaseScanner):
    async def scan(self, limit: int = 50) -> list[RawItem]:
        ...
```

Then register it in `fragscan/pipeline.py`:

```python
SCANNER_REGISTRY = {
    "my_source": MyScanner,
    ...
}
```

## Development

```bash
# Run tests
pytest -v

# Lint and type check
ruff check src tests
ruff format --check src tests
mypy src
```

## License

MIT
