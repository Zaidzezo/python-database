# AtlasDB — Database Design

## 1. Overview

AtlasDB is a single-node document database built from scratch in Python.

Its purpose is to explore database-engine internals, including document management, persistent storage, query processing, data validation and reliability.

V1 provides:

- Named collections.
- JSON-compatible document storage.
- Automatically generated UUID identifiers.
- CRUD operations.
- A dictionary-based query engine.
- Persistent JSON storage.
- Atomic file replacement.
- Explicit database exceptions.
- Configurable storage directories.
- Persisted collection discovery.

The implementation prioritizes correctness, predictable behavior, and data integrity over performance.

## 2. Document Model

A document is a collection of key-value pairs.

Every document has a unique `_id` field and supports JSON-compatible values:

- Integer
- Finite float
- String
- Boolean
- Null
- Array
- Object
- Nested objects

Dictionary keys must be strings.

Circular references, unsupported Python values, and nesting beyond the maximum supported depth are rejected.

The maximum document nesting depth is 100 levels.

Example:

```json
{
  "_id": "generated-uuid",
  "name": "Ali",
  "age": 16,
  "active": true,
  "programs": [1, 2, 3],
  "metadata": {
    "level": "beginner"
  }
}
```

## 3. Collections

AtlasDB supports multiple named collections.

Collections have case-insensitive identity and use canonical case-folded names for storage.

Collection names must match:

```text
[A-Za-z0-9_-]+
```

Windows-reserved device names are rejected, including CON, PRN, AUX, NUL, COM1–COM9 and LPT1–LPT9.

Requesting an existing collection from the same `AtlasDB` instance returns the cached collection object.

An instantiated collection does not necessarily have a persisted file. A collection becomes persisted when a document is written.

### Collection Discovery

Persisted collections can be discovered with:

```python
db.list_collections()
```

The method returns sorted canonical collection names based on valid JSON collection filenames in the configured storage directory.

Missing storage directories return an empty list.

Invalid filenames, directories and symlinks are excluded from discovery.

## 4. Database Configuration

AtlasDB accepts an optional storage directory:

```python
from atlasdb import AtlasDB

# Default directory
db = AtlasDB()

# Custom directory
db = AtlasDB(data_dir="./my_database")
```

The default storage directory is:

```text
./data
```

The directory is resolved when the `AtlasDB` instance is constructed.

Changing the process working directory after construction does not change the resolved path.

Both strings and path-like objects are accepted.

The storage directory is created when a write operation requires it.

## 5. Document Identifiers

AtlasDB generates document identifiers automatically using UUIDs.

Requirements:

- Callers cannot choose document IDs when inserting documents.
- Callers cannot change a document's ID through an update.
- Every stored document must have a unique ID.
- If an ID collision occurs, AtlasDB generates another ID rather than overwriting an existing document.

## 6. CRUD Operations

CRUD operations are implemented by `Collection`.

### Insert

```python
user_id = users.insert_document({
    "name": "Ali",
    "age": 16
})
```

- The input must be a dictionary.
- Caller-supplied `_id` values are rejected.
- Document values must be JSON-compatible.
- AtlasDB generates a UUID.
- The document is persisted before the in-memory state is updated.
- The generated ID is returned.

### Retrieve

```python
user = users.retrieve_document(user_id)
```

- The ID must be a non-empty string.
- A missing document raises `KeyError`.
- The returned document is a deep copy.

### Update

```python
users.update_document(user_id, {"age": 17})
```

- The ID must be a non-empty string.
- Updates must be a dictionary containing JSON-compatible values.
- The `_id` field cannot be updated.
- The target document must exist.
- Updates use a shallow dictionary merge.
- Unspecified top-level fields remain unchanged.
- Nested dictionaries are replaced as values, not recursively merged.
- The updated document is returned as a deep copy.

### Delete

```python
users.delete_document(user_id)
```

- The ID must be a non-empty string.
- The target document must exist.
- A missing document raises `KeyError`.
- The deletion is persisted before the in-memory state is updated.

## 7. Querying

AtlasDB provides document filtering through:

```python
users.find(query)
```

Supported query functionality includes:

- Equality.
- `$gt`, `$gte`, `$lt`, `$lte`.
- Implicit AND.
- `$or`.
- Nested dictionary matching.
- Nested `$or` expressions.
- Empty queries.

Queries use a linear scan rather than indexes.

The full query language, comparison semantics, validation rules and return contract are documented in `query-engine.md`.

## 8. Persistent Storage

AtlasDB uses JSON files for persistence.

Each collection is stored in a separate file:

```text
data/
    users.json
    products.json
    orders.json
```

Each JSON file stores the collection's documents.

The storage layer is responsible for reading, writing, validating and discovering persisted collections.

### Write Process

The write process follows these steps:

1. Load the latest persisted collection.
2. Create the modified document dictionary.
3. Write the updated data to a temporary file.
4. Replace the original collection file using `os.replace()`.
5. Update the in-memory collection state.

This prevents incomplete writes from directly replacing the previous collection file.

### Data Validation

Stored JSON is validated during loading.

The storage layer detects:

- Malformed JSON.
- Invalid UTF-8 data.
- Duplicate JSON object keys.
- Non-finite numeric values.
- Invalid root structures.
- Documents that are not dictionaries.
- Missing document identifiers.
- Document IDs that do not match their storage keys.

### Storage Errors

Storage-related errors are represented through the database exception hierarchy.

```text
AtlasDBError
└── StorageError
    ├── CorruptedJsonError
    └── OsLevelError
```

## 9. Atomicity and Data Integrity

V1 uses temporary-file writing followed by atomic file replacement.

The intended behavior is that a failed replacement leaves the previous database file untouched.

V1 does not guarantee durability against sudden power failure and does not provide crash-recovery mechanisms.

The storage implementation reloads persisted state before document operations, supporting sequential access across separate database instances using the same directory.

Simultaneous concurrent-write safety is not guaranteed.

## 10. Error Handling

AtlasDB uses Python exceptions to communicate errors.

The main database exception hierarchy is:

```text
AtlasDBError
├── QueryError
│   └── InvalidQueryError
│       └── UnsupportedOperatorError
└── StorageError
    ├── CorruptedJsonError
    └── OsLevelError
```

Built-in exceptions such as `TypeError`, `ValueError` and `KeyError` are also used for invalid input and missing documents.

Errors should identify the actual problem rather than provide only a generic failure message.

## 11. Current Limitations

V1 is intentionally limited to:

- A single-node database.
- JSON-based file persistence.
- Whole-collection file rewrites.
- Linear-scan queries.
- No indexing or query optimizer.
- No transaction system.
- No guaranteed simultaneous concurrent-write safety.
- No replication or distributed execution.
- No guaranteed crash recovery after sudden power failure.

These limitations are outside the scope of V1.

## 12. Development Principles

- Implement the database engine from scratch.
- Understand the reasoning behind each design decision.
- Prioritize correctness and data integrity before performance.
- Test normal behavior, invalid inputs and failure cases.
- Measure performance before introducing optimizations.
- Keep database responsibilities separate from user interfaces.
- Document architectural changes and their reasons.

## 13. Project Status

AtlasDB V1 was released on December 7, 2026.

The current development work extends the database with configurable storage directories and persisted collection discovery.

Future development may include indexing, B+ trees, query optimization, concurrency control, expanded APIs and a command-line interface.