# Platform Policy Sources

The system seeds three official source URLs:

- YouTube Community Guidelines
- Instagram Community Guidelines
- TikTok Community Guidelines

All start as `NOT_VERIFIED`. No page was fetched, scraped or interpreted in this
phase. No platform rule is active until a Boss verifies a version through
`POST /moderation/platform-policies/verify`.

The publishing gate denies a destination when its policy is missing or unverified.
This is deliberate. Do not treat API upload success as policy compliance.
