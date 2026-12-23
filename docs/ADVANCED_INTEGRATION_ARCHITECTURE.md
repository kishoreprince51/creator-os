# Advanced Integration Architecture

Date: 2026-12-16

## 1. Design rules

- Keep provider calls inside adapters.
- Keep agent business logic provider-neutral.
- Never send secrets to the frontend.
- Make external telemetry optional.
- Keep publishing fail-closed until authorized.
- Record license metadata for every discovered asset.

## 2. Components

- `app/services/integration_registry.py`: provider descriptors and health checks.
- `app/services/media_discovery.py`: Openverse and Wikimedia Commons adapters.
- `app/services/observability.py`: optional Langfuse and OpenTelemetry support.
- `app/services/media_quality.py`: FFprobe, FFmpeg, and optional advanced media checks.
- `app/services/storage.py`: local and S3-compatible storage, including R2.
- `app/services/publishing.py`: OAuth scaffolding and fail-closed adapters.

## 3. Data flow

1. Researcher or Boss requests media discovery.
2. Adapter calls the provider API.
3. License metadata is normalized.
4. Compliance rules block unsuitable assets.
5. Approved assets enter the rights registry.
6. Media pipeline validates technical quality.
7. Publishing uses authorized adapters only.

## 4. Optional dependencies

- Langfuse is optional.
- OpenTelemetry is optional.
- whisperX is optional.
- PySceneDetect is optional.
- R2 uses the existing S3 adapter.

## 5. Security

- Credentials stay in environment variables or encrypted database fields.
- OAuth state validation is required before token exchange.
- Rate limits and quotas are tracked per provider.
- No test content is published publicly.
