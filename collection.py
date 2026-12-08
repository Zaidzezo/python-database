import uuid
import copy
import math
from pathlib import Path

from query import validate_query, match_query
from storage import load_documents, save_documents

MAX_NESTING_DEPTH = 100

class Collection:
    def __init__(self, name, data_dir="data"):
        self.name = name
        self._storage_name = name.casefold()
        self._data_dir = Path(data_dir).expanduser().resolve()
        self._documents = load_documents(
            self._storage_name,
            self._data_dir
        )

    def _is_json_compatible(self, value, _active=None, _depth=0):
        if _active is None:
            _active = set()

        if value is None or isinstance(value, (str, bool, int)):
            return True

        if isinstance(value, float):
            return math.isfinite(value)

        if isinstance(value, (list, dict)):
            if _depth > MAX_NESTING_DEPTH:
                return False

            object_id = id(value)

            if object_id in _active:
                return False

            _active.add(object_id)

            try:
                if isinstance(value, list):
                    return all(
                        self._is_json_compatible(item, _active, _depth + 1)
                        for item in value
                    )

                return all(
                    isinstance(key, str)
                    and self._is_json_compatible(item, _active, _depth + 1)
                    for key, item in value.items()
                )

            finally:
                _active.remove(object_id)

        return False
    
    def insert_document(self, document):
        if type(document) is not dict:
            raise TypeError("document should be a dictionary")

        if "_id" in document:
            raise ValueError("document should not contain '_id' field")

        if not self._is_json_compatible(document):
            raise TypeError(
                "document must contain only JSON-compatible values"
            )

        latest_documents = load_documents(self._storage_name, self._data_dir)

        duplicate = copy.deepcopy(document)

        _id = uuid.uuid4()

        while str(_id) in latest_documents:
            _id = uuid.uuid4()

        duplicate["_id"] = str(_id)

        documents_copy = latest_documents.copy()
        documents_copy[str(_id)] = duplicate

        save_documents(
            self._storage_name,
            documents_copy,
            self._data_dir
        )
        self._documents = documents_copy

        return str(_id)

    def retrieve_document(self, _id):
        if not isinstance(_id, str):
            raise TypeError("Document _id must be a string")

        if not _id:
            raise ValueError("Document _id cannot be empty")

        latest_documents = load_documents(self._storage_name, self._data_dir)
        self._documents = latest_documents

        if _id not in latest_documents:
            raise KeyError(f"Document with _id '{_id}' not found")

        return copy.deepcopy(latest_documents[_id])
    
    def update_document(self, _id, updates):
        if not isinstance(_id, str):
            raise TypeError("Document _id must be a string")

        if not _id:
            raise ValueError("Document _id cannot be empty")

        if not isinstance(updates, dict):
            raise TypeError("Updates must be a dictionary")

        if not self._is_json_compatible(updates):
            raise TypeError(
                "Updates must contain only JSON-compatible values"
            )

        if "_id" in updates:
            raise ValueError("Updates cannot contain '_id' field")

        latest_documents = load_documents(self._storage_name, self._data_dir)

        if _id not in latest_documents:
            raise KeyError(f"Document with _id '{_id}' not found")

        documents_copy = latest_documents.copy()

        updated_document = copy.deepcopy(latest_documents[_id])
        updated_document.update(copy.deepcopy(updates))

        documents_copy[_id] = updated_document

        save_documents(
            self._storage_name,
            documents_copy,
            self._data_dir
        )
        self._documents = documents_copy

        return copy.deepcopy(updated_document)

    def delete_document(self, _id):
        if not isinstance(_id, str):
            raise TypeError("Document _id must be a string")

        if not _id:
            raise ValueError("Document _id cannot be empty")

        latest_documents = load_documents(self._storage_name, self._data_dir)

        if _id not in latest_documents:
            raise KeyError(f"Document with _id '{_id}' not found")

        documents_copy = latest_documents.copy()
        del documents_copy[_id]

        save_documents(
            self._storage_name,
            documents_copy,
            self._data_dir
        )
        self._documents = documents_copy

    def find(self, query):
        validate_query(query)

        latest_documents = load_documents(self._storage_name, self._data_dir)
        self._documents = latest_documents

        matching_documents = []

        for doc in latest_documents.values():
            if match_query(doc, query):
                matching_documents.append(copy.deepcopy(doc))

        return matching_documents
    