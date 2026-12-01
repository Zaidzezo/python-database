class AtlasDBError(Exception):
    pass

class QueryError(AtlasDBError):
    pass

class InvalidQueryError(QueryError):
    pass

class UnsupportedOperatorError(InvalidQueryError):
    pass

class StorageError(AtlasDBError):
    pass

class CorruptedJsonError(StorageError):
    pass

class OsLevelError(StorageError):
    pass