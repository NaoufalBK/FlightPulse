# FlightPulse project instructions

## Purpose

FlightPulse is a portfolio-quality aviation data platform. Implement the complete local application autonomously, then use the finished codebase as the basis for guided study.

## Teaching methodology

- Implement requested milestones first, then explain the finished code progressively.
- Prefer understandable, maintainable code over sophisticated abstractions.
- Distinguish production practice from project simplifications.
- Use official documentation for provider, framework, cloud and deployment decisions.
- Never claim mastery or operational readiness from a passing test alone.

## Coding boundaries

- Inspect relevant files before editing and keep changes focused.
- Add tests when behavior changes; use deterministic seeds and reproducible preprocessing where relevant.
- Do not provision paid cloud resources, purchase API credits, publish repositories or deploy externally without explicit approval.
- Installing local dependencies and running local commands is allowed for the implementation brief.
- Keep the architecture simple: one repository, one ETL path, one API, and one dashboard. Avoid Kafka, Spark, Kubernetes, microservices, and premature abstractions.

## Security and data practices

- Never commit credentials, tokens, service-account keys, personal data, or private datasets.
- Use environment variables or approved secret storage for secrets; never expose cloud credentials in frontend code.
- Set HTTP timeouts, handle errors and rate limits, validate external data, and log without secrets.
- Check for data leakage and train/test contamination in any modeling or evaluation work.
- Clearly label live, historical, and synthetic data.

## Collaboration rules

- Before each non-trivial change, propose a short plan.
- Summarize changes, checks run, and remaining issues after each task.
- Work through the requested milestones autonomously, pausing only for credentials, paid resources, account authorization or other external state.
