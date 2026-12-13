# C2PA Format Compatibility

Tested on Windows with c2pa-python 0.39.1 (c2pa-rs 0.39.x).

| Format | Sign and embed | Verify | Tested here |
|---|---|---|---|
| MP4 (H.264) | Supported by SDK | Yes | Yes |
| MOV | Reported supported by SDK | Expected | No |
| JPEG | Reported supported by SDK | Expected | No |
| PNG | Reported supported by SDK | Expected | No |
| WAV | Reported supported by SDK | Expected | No |
| MP3 | Reported supported by SDK | Expected | No |
| WebP | Not confirmed | Not confirmed | No |

`GET /c2pa/capabilities` returns the live MIME list from the SDK. Unsupported formats
must keep the internal passport and report embedding `UNSUPPORTED`.
