# Video Quality Report

Date: 2026-12-16

## 1. Basic checks

- Resolution.
- Frame rate.
- Duration.
- Audio presence.
- Video stream presence.

## 2. Advanced checks

- Black-frame detection.
- Frozen-frame detection.
- Loudness validation.
- Scene boundaries.
- Word-level alignment.
- Subtitle synchronization.

## 3. Implementation

- `app/services/media_quality.py` provides `quality_report(path)`.
- FFprobe supplies technical metadata.
- FFmpeg supplies black-frame checks.
- PySceneDetect and whisperX are optional.

## 4. Output

A quality report includes:
- path
- duration
- width and height
- stream counts
- issues
- passed status
- black-frame result
- scene detection result
- word alignment result
