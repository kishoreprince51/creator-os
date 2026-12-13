# Phase 15 Experimentation Engine

## Experiment rules

- At least two variants are required.
- The primary metric must be a known metric.
- Only one changed variable is allowed per experiment.
- Observations must use the primary metric.
- Results are recorded with sample size and confidence.

## Safety

- Native platform A/B testing is not assumed.
- Duplicate uploads that violate platform rules are not created.
- No statistical significance is claimed without an appropriate test and sufficient data.

## Current implementation

The implementation stores the experiment, variants, observations and result. It calculates mean differences and labels confidence as `INSUFFICIENT_DATA`, `LOW` or `MEDIUM`.
