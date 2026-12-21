# Optional Piper voices

No weights or configs ship with InkMile. Only an explicit download fetches a selected pair from `rhasspy/piper-voices` on Hugging Face. Keep downloaded files out of releases and source control. `__init__.py` pins the revision and both SHA-256 digests per voice (ONNX LFS object ID and hash of raw JSON). Integrity checks are not license checks.

**Read the individual cards before downloading.** The license entries below appear under **Dataset**. None of these four cards separately establishes a license for weights, configuration or synthesized output. Do not assume the dataset terms, repository label or Piper software license grants those rights. Confirm terms with the rightsholder before publication, commercial use or redistribution. Check rights to the narrated text and any applicable voice/personality rights separately.

- `es_MX-ald-medium`: [Ald Mexican Spanish dataset](https://huggingface.co/datasets/rmcpantoja/Ald_Mexican_Spanish_speech_dataset), [Unlicense](https://unlicense.org/). Fine-tuned from rdh (listed as CC0); requires Piper ≥1.5.[1]
- `es_MX-claude-high`: Apache-2.0 per card. Its dataset link points to a [Hugging Face Space](https://huggingface.co/spaces/HirCoir/Piper-TTS-Spanish), not a separate corpus license. Verify scope and any notice obligations.[2]
- `en_US-ljspeech-medium`: [LJ Speech](https://keithito.com/LJ-Speech-Dataset/) listed as public domain. Card describes training from scratch. Public-domain status can depend on jurisdiction.[3]
- `en_US-joe-medium`: [OHF voice datasets](https://github.com/OHF-Voice/voice-datasets), CC0 per card. Fine-tuned from rdh (listed as CC0); requires Piper ≥1.5.[4]

## Sources

[1] https://huggingface.co/rhasspy/piper-voices/raw/496a42ec36e99a5b544de784a102fbbb35b9967d/es/es_MX/ald/medium/MODEL_CARD

[2] https://huggingface.co/rhasspy/piper-voices/raw/496a42ec36e99a5b544de784a102fbbb35b9967d/es/es_MX/claude/high/MODEL_CARD

[3] https://huggingface.co/rhasspy/piper-voices/raw/496a42ec36e99a5b544de784a102fbbb35b9967d/en/en_US/ljspeech/medium/MODEL_CARD

[4] https://huggingface.co/rhasspy/piper-voices/raw/496a42ec36e99a5b544de784a102fbbb35b9967d/en/en_US/joe/medium/MODEL_CARD
