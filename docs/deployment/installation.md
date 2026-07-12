# Installation Guide

## Prerequisites

- Python 3.11+
- pip 23+
- 4 GB RAM minimum (8 GB recommended)
- Linux, macOS, or WSL2

## Install from Source

```bash
git clone <repository-url>
cd Discovery-Engine
pip install -e .
```

## Verify Installation

```bash
python -c "from synthera.workflow import build_workflow; wf = build_workflow(); print(f'Workflow built: {len(wf.nodes)} nodes')"
# Expected: Workflow built: 27 nodes
```

## Run Tests

```bash
python -m pytest tests/ -q
# Expected: 863 passed in X.XXs
```

## Dependencies

All Python dependencies are declared in `pyproject.toml`:

- `langgraph` — Workflow orchestration
- `pydantic` — State schema and validation
- `pytest` — Test framework
- `fpdf2` — PDF report generation
- `python-docx` — DOCX report generation

Install with optional report dependencies:

```bash
pip install -e ".[reports]"
```

## Next Steps

- [Run the demo workflow](../workflows/quickstart.md)
- [Deploy to production](deployment.md)
- [Configure the platform](../configuration/README.md)
