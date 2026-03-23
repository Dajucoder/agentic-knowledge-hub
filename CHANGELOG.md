# Changelog

All notable changes to this project will be documented in this file.

The format is based on Keep a Changelog and this project follows Semantic Versioning.

## [Unreleased]

### Added

- Open source governance files (`LICENSE`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`)
- GitHub community templates and CI workflow

## [1.2.0] - 2026-03-23

### Added

- Runtime settings API: `GET/PUT /api/v1/system/runtime-config`
- Runtime settings panel in frontend
- Rechunk API: `POST /api/v1/knowledge/rechunk`
- Embedding and retrieval tunables:
  - `EMBEDDING_DIMENSIONS`
  - `EMBEDDING_BATCH_SIZE`
  - `EMBEDDING_NORMALIZE`
  - `EMBEDDING_ENCODING_FORMAT`
  - `RETRIEVAL_CANDIDATE_MULTIPLIER`
  - `RETRIEVAL_VECTOR_WEIGHT`
  - `RETRIEVAL_KEYWORD_WEIGHT`
  - `MILVUS_METRIC_TYPE`
- Streaming-like progress updates from workflow to session store

### Changed

- Better chunking strategy for markdown/semantic units
- Embedding rebuild now uses batched embedding generation
- Answer fallback now avoids dumping raw retrieved context

### Fixed

- Better API error message extraction in frontend
- Improved resiliency for runtime reload and session updates

## [1.1.0] - 2026-03-22

### Added

- 12-agent looped orchestration with trace visualization
- Ops cockpit, retrieval funnel, and session trend views
- Lazy-loaded frontend panels and enhanced feedback flow

## [1.0.0] - 2026-03-22

### Added

- Initial full-stack release with RAG QA, document ingestion, and hybrid retrieval
