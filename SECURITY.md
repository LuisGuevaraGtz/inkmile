# Security policy

Experimental alpha, no supported public binaries yet. Report issues privately to the maintainer; after publication use GitHub private vulnerability reporting if enabled. Do not post documents, logs with paths, models, database files or personal data. Include version, platform, impact and a minimal synthetic example.

Use a private local data directory and trusted inputs only. SQLite, preferences, pasted text, temporary audio and output are not encrypted. Files may survive crashes, deletion is not secure erasure. Do not point the data directory or executable search path at shared or untrusted locations. Input limits and safe XML handling do not sandbox PDF, OCR, image codecs or ONNX. Do not open untrusted files with elevated privileges. Download models only through the explicit pinned catalog. No update service, telemetry, document upload or DRM removal.
