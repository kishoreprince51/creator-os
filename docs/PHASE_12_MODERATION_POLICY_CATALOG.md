# Moderation Policy Catalog

Policy: CreatorOS Content Safety Policy 1.0. Status `ACTIVE`.

| Category | Default | Hard block | Context allowed |
|---|---|---|---|
| hate_promotion | S4 | yes | yes |
| harassment | S3 | no | yes |
| threat | S4 | yes | yes |
| sexual_explicit | S3 | no | yes |
| csm | S4 | yes | no |
| graphic_violence | S3 | no | yes |
| violence_promotion | S4 | yes | yes |
| crime | S3 | no | yes |
| dangerous_instructions | S4 | yes | no |
| self_harm | S4 | yes | yes |
| misinformation | S2 | no | yes |
| privacy | S3 | no | yes |
| spam | S1 | no | yes |
| profanity | S1 | no | yes |

Context terms include documentary, education, news, prevention, history, fiction,
satire, analysis, quotation, condemnation and anti-hate.

Context lowers severity but does not clear a finding automatically. CSM and
dangerous operational instructions stay hard blocks.

Decisions: PASS, PASS_WITH_RESTRICTIONS, FLAG_FOR_REVIEW, BLOCK,
RESTRICTED_ESCALATION, INSUFFICIENT_EVIDENCE, SERVICE_UNAVAILABLE.
