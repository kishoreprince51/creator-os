# Defect Remediation Log

Date: 2026-12-16

## 1. Fixed defects

| ID | Area | Symptom | Root cause | Fix | Verification |
|---|---|---|---|---|---|
| D1 | Workflow publishing | A workflow could reuse another workflow's approval | Publish stage searched for any pending approval | Publish stage now uses the workflow's own approval from stage output or matching workflow id | `test_publish_stage_does_not_reuse_another_workflow_approval` |
| D2 | Creator brief/script | `AttributeError: 'list' object has no attribute 'get'` | LLM returned a JSON array instead of an object | Added `_as_dict` to normalise list and string answers | `test_model_list_answers_are_normalised` |
| D3 | Creator storyboard | `ValueError: could not convert string to float: '3s'` | Storyboard duration came from model as text | Added `_parse_duration` for `3s`, `1.5 min`, numbers, and invalid values | `test_storyboard_duration_parsing` |
| D4 | Media transcription | Transcription failed with missing `cublas64_12.dll` | Whisper selected CUDA although CUDA runtime was missing | Added CPU fallback at model load and during transcription | `test_media_upload_and_process` |
| D5 | Research page | Failed research request left the page in a broken state | No error handling around the request | Added try/catch, error message, and Retry button | Browser crawl and manual check |
| D6 | Next.js overlay | Full-screen validation overlay could block the page | Overlay validation was enabled by default | Set `experimental.instantInsights.validationLevel` to `manual-warning` | Browser crawl, 0 overlay errors |
| D7 | TikTok references | TikTok appeared after removal work | Old references remained in code, tests, docs, and startup cleanup | Removed TikTok from frontend, backend, tests, docs, and startup cleanup | `grep`, browser accounts page, tests |
| D8 | Next.js build | Export build needed a config flag | Build did not set export mode | Set `NEXT_OUTPUT_EXPORT` handling in `next.config.ts` | `npm run build` exit 0 |

## 2. Test script issue, not product defect

The first security probe run failed because it inserted a duplicate viewer email. The script was fixed to delete the old viewer row first. This was a test script issue, not an application defect.

## 3. Findings not fixed in this audit

| ID | Area | Finding | Status |
|---|---|---|---|
| F1 | Rate limiting | Configured but not enforced | Open |
| F2 | Security headers | Not returned | Open |
| F3 | Dashboard health | 8.19 s response time | Open |
| F4 | Worker isolation | Processing runs in API process | Open |
| F5 | Lint baseline | 590 problems | Open |
| F6 | External providers | Not configured or blocked | Open / external |

## 4. Regression tests added

- `backend/tests/test_workflow.py`: `test_publish_stage_does_not_reuse_another_workflow_approval`
- `backend/tests/test_creator.py`: `test_storyboard_duration_parsing`
- `backend/tests/test_creator.py`: `test_model_list_answers_are_normalised`

## 5. Verification summary

- Targeted backend suite: 13 passed, 0 failed.
- Media pipeline debug: all operations completed.
- Frontend type check: passed.
- Frontend production build: passed.
- Browser crawl: 0 page errors, 0 failed API responses.
- Playwright visual suite: 37 passed, 1 skipped.
