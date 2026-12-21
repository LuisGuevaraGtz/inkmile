# <img src="distribution/inkmile.svg" width="44" alt=""> InkMile

**Take your reading on the road.** Turn books and documents into chaptered M4B audiobooks on your own computer.

Drop in a PDF, EPUB, DOCX, ODT, TXT, Markdown, HTML, RTF, PPTX or FB2 file, or paste text directly.

![Two completed books in InkMile](docs/claro.png)

[0.2.0-alpha.1](docs/validacion-02.md) · Source preview, no official installers yet. CPU inference with Piper, no account or document upload. [Guía en español](docs/guia.md) · [Dark mode](docs/oscuro.png) · [Architecture and measurements](docs/ingenieria.md).

## Run from source

The local Linux AppImage was smoke-tested with a real model in extract-and-run mode, but still needs system FFmpeg. For a source installation use Python 3.11 x64 and make `ffmpeg` (native AAC) and `ffprobe` available on PATH. Tesseract with `spa` and `eng` is optional for image-only PDF pages. Tested on one Omarchy host, not Windows or other distributions.

```sh
python -m venv .venv
# Linux
source .venv/bin/activate
# Windows PowerShell instead: .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

Click English to switch languages. Read [the model notes](voices/LICENSES.md), select a narrator, download it once from Hugging Face, preview it and add files. Review text and chapter boundaries if needed. Pick an output folder, then convert the queue. Enable automatic voice selection for mixed Spanish/English batches after downloading both voices. Review detected languages before starting. Output is a single AAC M4B per job, with embedded chapters. You can pause and resume with the same options. Source changes require reimport. No DRM support. Use only documents you have permission to process.

Local data including text and speech stays in `~/.inkmile` by default. Existing installations keep `~/.folivoz` in place. `INKMILE_HOME` overrides `FOLIVOZ_HOME` and both defaults. Not encrypted. Use trusted files only. [Security](SECURITY.md) · [Build](distribution/README.md) · [Contributing](CONTRIBUTING.md) · [Notices](THIRD_PARTY_NOTICES.md). Source GPL-3.0-only; weights, system programs and their licenses are separate.
