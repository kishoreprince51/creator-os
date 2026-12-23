# Hardware Compatibility Report

Date: 2026-12-16

## Detected hardware

- CPU: AMD64, 8 logical cores.
- RAM: 6,311,735,296 bytes total (about 5.88 GB).
- GPU: NVIDIA GeForce GTX 1050, 3,072 MiB VRAM, 2,981 MiB free.
- CUDA detected through `nvidia-smi`; `nvcc` not found.
- FFmpeg and FFprobe present. NVENC, QSV, VAAPI reported.
- Free disk: about 9.0 GB.

## Engine compatibility

| Engine | Minimum VRAM (adapter rule) | Local status | Reason |
|---|---:|---|---|
| Helios | 24 GB | BLOCKED_HARDWARE | 3 GB GPU is too small. Reported real-time performance uses H100-class GPU. |
| ConsisID | 16 GB | BLOCKED_HARDWARE | Default needs about 44 GB; optimized path needs about 16 GB. 3 GB is too small. |
| ATAS | 16 GB | BLOCKED_NOT_INSTALLED | Package absent and GPU too small. |
| MoCoGAN | 2 GB | BLOCKED_NOT_INSTALLED | Package absent; excluded from production due to license and quality. |
| ShortDeck | 0 GB | REFERENCE_ONLY | Workflow reference, no copied runtime. |
| Short-Video-Creator | 0 GB | REFERENCE_ONLY | Non-commercial license. No copied runtime. |
| Open Director | 0 GB | REFERENCE_ONLY | LGPL/Docker reference. No copied runtime. |
| Local FFmpeg fallback | 0 GB | AVAILABLE | Used for editing and export when generative engines are unavailable. |

## Safe behavior

- No model checkpoint was downloaded.
- No model was loaded.
- Engine health checks report blocked states.
- The generation API writes a BLOCKED job with a clear error.
- The app stays usable through scripts, storyboards, captions, voiceover, licensed media, and FFmpeg editing.
