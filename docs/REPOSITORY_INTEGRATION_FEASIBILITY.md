# Repository Integration Feasibility Report

Date: 2026-12-16

## Hardware baseline

- Windows desktop, AMD64, 8 logical cores.
- RAM: about 5.88 GB total, about 0.61 GB available during audit.
- GPU: NVIDIA GeForce GTX 1050, 3 GB VRAM.
- FFmpeg/FFprobe available. NVENC reported available.
- No Docker daemon. No paid API credentials.

## Repository findings

| Repository | License | Real functionality | Hardware / dependency | Decision |
|---|---|---|---|---|
| ShortDeck | MIT | Article-to-vertical-video workflow, script, Edge TTS, stock matching, subtitles, FFmpeg, desktop app | Node/Remotion and Python server; no GPU needed | Reference workflow. We implemented native Creator OS equivalents; did not copy code. |
| Short-Video-Creator | CC-BY-NC-SA-4.0 | Existing video processing, local captions, background video | Python 3.11, Parakeet model about 600 MB, CPU | Non-commercial license. No code copied. Creator OS uses its own Whisper pipeline. |
| ATAS | MIT | World-state compiler, scene memory, event memory, cross-shot continuity | Agentic video generation pipeline; heavy generative stack | Architectural reference for Scene Bible and continuity. Full runtime not integrated. |
| MoCoGAN | No license file | Research motion/content separation | Old PyTorch stack; research-only quality | Optional research only. Excluded from production. |
| ConsisID | Apache-2.0 | Identity-preserving text-to-video with reference image | About 44 GB VRAM default, about 16 GB with offload/tiling | Adapter added. Local run blocked on 3 GB GPU. Remote optional. |
| Helios | Apache-2.0 | T2V, I2V, V2V, long video generation | H100-class GPU for reported real-time results | Adapter added. Local run blocked. Remote optional. |
| Open Director | LGPL-3.0 | 9-agent director pipeline, storyboard, characters, locations, voice, BGM, render | Docker-first, Node/MySQL/Redis/MinIO, paid WaveSpeed image API | Architectural reference. No LGPL code copied. Creator OS Director implements its own orchestration. |

## Compatibility problems

- Helios, ConsisID, and ATAS cannot run on the detected 3 GB GPU and 5.88 GB RAM.
- Full model weights are large and were not downloaded.
- Open Director requires Docker and a paid image API by default.
- Short-Video-Creator has a non-commercial license and cannot be merged into a commercial product.
- MoCoGAN has no license file and cannot be reused safely.
- Wikimedia live call was blocked in the earlier connectivity check.

## Implemented instead

- Independent engine adapters with honest blocked states.
- Character Bible and Scene Bible tables and API.
- AI Director project, script, storyboard, shot context, generation, selective regeneration, and timeline API.
- Hardware detection and VRAM checks.
- Provider Manager with cost and fallback reporting.
- FFmpeg timeline path through the existing editor service.
- New AI Director page and desktop Electron wrapper source.
- No model weights downloaded. No fake generation success.
