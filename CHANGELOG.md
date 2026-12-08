# Changelog

All notable changes to AtlasDB are documented here.

## [Unreleased]

### Added
- Configurable database storage directories through `AtlasDB(data_dir=...)`.
- Support for string and path-like storage directory arguments.
- Database directory resolution at `AtlasDB` construction time.
- Persisted collection discovery through `AtlasDB.list_collections()`.
- Centralized collection-name validation and normalization in `collection_names.py`.

### Tests
- Added tests for default and custom database directories.
- Added tests for relative directory resolution.
- Added tests for persisted collection discovery.
- Added tests for invalid collection filenames and filesystem errors.
- Added integration coverage for sequential persistence across separate database instances.

## [1.0.0] - 2026-12-07

First stable V1 release.

### Core functionality
- Named collections with case-insensitive identity.
- Document insertion, retrieval, updating, and deletion.
- Automatically generated UUID identifiers.
- JSON-compatible document support.
- Query engine with equality, comparison operators, implicit AND, and nested OR.
- Partial matching for nested dictionaries.
- Deep-copy isolation for returned documents.

### Storage and data integrity
- Persistent JSON-based document storage.
- Atomic writes using temporary files and replacement.
- Strict validation of persisted JSON structures.
- Detection of duplicate JSON object keys.
- Rejection of non-finite numeric values.
- Validation of persisted document identifiers.
- Protection against failed-write data corruption.
- Cleanup failure handling that preserves original exceptions.
- Maximum document nesting depth of 100 levels.

### Reliability improvements
- Sequential write consistency across multiple database instances.
- Fresh persisted state used for document retrieval and queries.
- Windows-reserved collection-name validation.
- Canonical case-insensitive collection storage.
- Boolean and numeric values distinguished during recursive comparisons.
- Non-finite query operands rejected.
- Empty `$or` expressions rejected.

### Testing
- Expanded unit and regression tests.
- Coverage of storage corruption and failure scenarios.
- Coverage of sequential multi-instance persistence.
- Coverage of nested query matching and edge cases.

### Known limitations
- No guarantee of simultaneous concurrent-write safety.
- No transaction system.
- No indexing; queries use linear scans.
- No replication or distributed execution.
- No guaranteed crash recovery after sudden power failure.

These limitations are outside the scope of AtlasDB V1 and may be considered in future versions.