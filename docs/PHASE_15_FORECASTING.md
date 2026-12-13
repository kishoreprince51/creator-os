# Phase 15 Forecasting

## Current model

The forecast endpoint uses a transparent moving-average baseline over the last five observations. It returns a prediction interval based on the spread of those observations.

## Requirements

- At least five historical observations are required.
- Forecasts are not guarantees.
- Forecasts include model name, version, sample size, training range, prediction interval, confidence and limitations.
- Insufficient data returns `INSUFFICIENT_DATA`.

## Evaluation

Forecast evaluations against actual outcomes are not yet automated in this build. Model accuracy must be documented from real data when available.
