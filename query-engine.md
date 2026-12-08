# AtlasDB — Query Engine Design

## 1. Objective

Implement a Python-compatible query engine for retrieving documents from named collections.

Priorities are correctness, predictable behavior, modularity, and extensibility. No custom query language or parser is implemented.

The query engine uses native Python dictionaries and lists.

## 2. Database Architecture

AtlasDB supports multiple named collections. Each collection owns an independent document store.

```python
from atlasdb import AtlasDB

db = AtlasDB()

users = db.collection("users")
products = db.collection("products")
```

Requesting an existing collection returns the same instance within the same `AtlasDB` instance.

Collection names must match `[A-Za-z0-9_-]+`.

Names are case-insensitive for collection identity and storage. AtlasDB uses a canonical case-folded name internally.

Windows-reserved device names, including CON, PRN, AUX, NUL, COM1–COM9 and LPT1–LPT9, are rejected.

These restrictions provide consistent collection identity and prevent unsafe collection filenames.

### Storage Configuration

AtlasDB accepts an optional storage directory:

```python
db = AtlasDB()
db = AtlasDB(data_dir="./my_database")
```

The default directory is `data`, relative to the current working directory when the `AtlasDB` instance is constructed.

The directory path is resolved during construction. Changing the process working directory afterward does not change the storage location of an existing instance.

Path-like objects are also accepted.

### Collection Discovery

Persisted collections can be discovered through:

```python
db.list_collections()
```

This returns a sorted list of persisted, valid collection names.

Collections that have been instantiated but have not yet been persisted are not included.

### Responsibilities

- `AtlasDB`: manages database configuration, the collection registry and persisted collection discovery.
- `Collection`: owns document operations and collection-level behavior.
- `Storage`: handles JSON persistence, file operations and collection discovery.
- `Collection names`: provides collection-name validation and normalization.
- `Query engine`: validates and evaluates queries.
- `Exceptions`: provides database-specific errors.

CRUD methods are exposed through `Collection`:

- `insert_document(document)`
- `retrieve_document(_id)`
- `update_document(_id, updates)`
- `delete_document(_id)`
- `find(query)`

UUID-based `_id` generation remains unchanged. IDs cannot be supplied or modified by callers.

## 3. Query Representation

Queries use native Python dictionaries and lists.

The public interface is:

```python
users.find(query)
```

**Equality:**

```python
users.find({"name": "Zaid"})
```

**Comparison operators:**

| Operator | Meaning |
|---|---|
| `$gt` | Greater than |
| `$lt` | Less than |
| `$gte` | Greater than or equal |
| `$lte` | Less than or equal |

```python
users.find({"age": {"$gt": 20}})
```

Multiple operators on one field use AND semantics:

```python
users.find({"age": {"$gte": 18, "$lt": 30}})
```

**Implicit AND:** Multiple ordinary field conditions must all match.

```python
users.find({"name": "Zaid", "age": {"$gt": 20}})
```

**OR:** Alternatives use `$or` with a list of query dictionaries.

```python
users.find({
    "$or": [
        {"name": "Zaid"},
        {"name": "Sara"}
    ]
})
```

AND and OR can be combined. Nested `$or` expressions are supported.

An explicit `$and` is deferred. Python dictionaries cannot preserve duplicate keys, and uppercase `OR` is not valid Python syntax.

## 4. Matching Rules

- Queries initially target top-level fields.
- Multiple conditions at the same level use AND.
- At least one `$or` branch must match.
- Missing fields are non-matches, not errors.
- `None` matches an explicitly null field, not a missing field.
- Integers and floats compare numerically.
- Booleans are distinct from numbers.
- Strings support lexicographical comparisons.
- Incompatible stored values during ordered comparisons are non-matches.
- Invalid comparison operands are query errors.
- An empty query `{}` matches every document.
- Nested dictionary values are matched using the same partial semantics as top-level fields, not exact equality.

## 5. Return Contract

`find()` returns a Python list of complete matching document dictionaries.

- Return all matching documents in encounter order.
- Return `[]` when nothing matches.
- Return complete documents, not only queried fields.
- Return deep copies so callers cannot mutate stored documents through results.

## 6. Error Handling

The query-related exception hierarchy is:

```text
AtlasDBError
└── QueryError
    └── InvalidQueryError
        └── UnsupportedOperatorError
```

| Situation | Behavior |
|---|---|
| Query is not a dictionary | `TypeError` |
| Malformed query | `InvalidQueryError` |
| Unsupported operator | `UnsupportedOperatorError` |
| Invalid comparison operand | `InvalidQueryError` |
| Missing field | Non-match |
| Incompatible stored value | Non-match |
| No matching documents | Empty list |

Unsupported operators must never be silently ignored.

The entire query must be validated before scanning documents, including when the collection is empty.

Storage-related exceptions are documented in the main database design.

## 7. Execution Architecture

The implementation uses a linear scan:

1. Validate the query argument type.
2. Validate its structure and operators.
3. Load the latest persisted collection state.
4. Evaluate each document.
5. Apply comparison and logical conditions.
6. Collect matching documents.
7. Deep-copy and return results.

Validation and document matching are separate responsibilities.

Indexes and query optimization are deferred.

## 8. Module Organization

Current module organization:

```text
atlasdb.py          → AtlasDB
collection.py       → Collection
collection_names.py → Collection-name validation and normalization
storage.py          → Persistence and collection discovery
query.py            → Query validation and execution
exceptions.py       → Custom exceptions
```

Avoid circular imports.

## 9. Testing Requirements

Tests must cover:

- Collection creation, reuse and isolation.
- Existing CRUD behavior.
- Equality and all four comparison operators.
- Numeric, boolean, string, null and nested-value semantics.
- Missing fields and incompatible stored values.
- Implicit AND, `$or`, combined conditions and nested `$or`.
- Empty queries and empty results.
- Complete results, ordering and deep-copy isolation.
- Invalid query types, structures, operands and operators.
- Validation of malformed queries against empty collections.
- Persisted collection behavior across database instances.

All existing CRUD regression tests must continue passing.

## 10. Deferred Features

Nested-path queries, `$and`, `$ne`, `$in`, `$nin`, `$exists`, sorting, pagination, projection, aggregation, full-text search, indexing, query optimization, transactions, replication and distributed execution.

Persistent JSON storage and persisted collection discovery are implemented features, not deferred features.

Simultaneous concurrent-write safety is not currently guaranteed.