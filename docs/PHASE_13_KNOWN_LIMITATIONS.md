# Phase 13 Known Limitations

- No platform upload, OAuth flow or token storage. No account is really connected.
- No platform policy was fetched or verified. Phase 12 sources start unverified.
- Rights consumes Phase 6 assessments but does not inspect every license field.
- Technical QA consumes the Phase 10 QA report; it does not rerun FFprobe.
- C2PA is optional and can produce an obligation, not a block, when absent.
- No PDF release report. JSON evidence package only.
- No signed evidence index.
- No exception creation API. The table exists.
- No rate limiting or second approver.
- Revalidation refreshes rights, safety, provenance, QA, policy and account. It does
  not refresh disclosure; a disclosure change needs a new clearance.
- Manager does not create release tasks yet.
- Full backend suite was not rerun.
