# Phase 12 Known Limitations

- No AI classifier. Detection uses deterministic regular expressions and context terms.
- Visual moderation is not implemented (`NOT_CONFIGURED`).
- Audio moderation uses a supplied transcript only. No speech analysis runs here.
- No platform policy was fetched or verified. All sources start `NOT_VERIFIED`.
- No publisher exists. The gate API is ready but nothing calls it automatically.
- No separate reviewer role. Review actions require the Boss role.
- No second-review approval flow beyond recording a flag.
- No rate limits, malware scan or upload scanner.
- No evaluation dataset or measured precision and recall.
- Evidence redaction covers privacy, CSM and sexual categories only.
- Manager adds a moderation subtask but cannot run the gate itself.
- The full backend suite was not rerun after Phase 12.
