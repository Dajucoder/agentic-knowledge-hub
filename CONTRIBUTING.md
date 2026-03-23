# Contributing Guide

Thanks for considering contributing to this project.

## License and Usage Policy

- This project is released under a non-commercial source license.
- Contributions are accepted under the same non-commercial terms.
- Do not submit code that requires commercial-only redistribution rights.

## Development Setup

1. Fork and clone the repository.
2. Copy environment file:

```bash
cp .env.example .env
```

3. Start full stack:

```bash
docker compose up -d --build
```

4. Or run services separately:

- Backend: see `docs/development.md`
- Frontend: see `docs/development.md`

## Branch and Commit Rules

- Create a feature branch from `main`.
- Use clear commit messages, for example:
  - `feat(runtime): add runtime settings API`
  - `fix(retrieval): normalize embedding fallback`
  - `docs(release): add v1.2.0 note`

## Pull Request Checklist

- Keep PR focused and small where possible.
- Add or update tests for behavior changes.
- Update documentation (`README.md`, `docs/*.md`) when APIs or configs change.
- If release-facing, update `CHANGELOG.md` and `docs/releases/*.md`.

## Code Style

- Python: keep type hints and maintain readability.
- Frontend: keep component responsibilities clear and avoid large monolithic files.
- Avoid unrelated refactors in feature PRs.

## Reporting Bugs

Please include:

- Reproduction steps
- Expected behavior
- Actual behavior
- Logs/screenshots
- Environment details (OS, Python/Node versions, Docker status)
