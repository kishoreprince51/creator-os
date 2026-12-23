# Agent Observability Guide

Date: 2026-12-16

## 1. Purpose

Track agent execution, model usage, latency, tool calls, and outcomes.

## 2. Implementation

- `app/services/observability.py` provides an optional observability service.
- Langfuse is used only when credentials are configured.
- OpenTelemetry can be enabled with `OTEL_ENABLED=true`.
- If neither is configured, events are written to application logs.

## 3. Recorded data

- Agent name.
- Task ID.
- Workflow ID.
- Model name.
- Success or failure.
- Duration.
- Metadata and tool call details.

## 4. Privacy

- Do not send private user data to external services without authorization.
- Prefer local or isolated evaluation.
- Disable external telemetry when required.

## 5. Dashboard

A future dashboard should show:
- Execution history.
- Failure rates.
- Model usage.
- Token consumption where available.
- Average latency.
- Tool invocation history.
- Agent handoffs.
