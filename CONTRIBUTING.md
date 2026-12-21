# Development

Use Python 3.11 in an isolated environment. Install `python -m pip install -r dev.txt`. Run `python -m ruff check .`, `python -m pytest -q` and `QT_QPA_PLATFORM=offscreen python main.py --smoke`. See [live tests](docs/ingenieria.md). Use synthetic fixtures, not real books or local data. Add failing regression tests first. Keep extraction independent of inference, avoid network dependencies at runtime, document licensing and update both languages. Submit focused pull requests. No weights, build products, local directories or user identifiers in patches.
