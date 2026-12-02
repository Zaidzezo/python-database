import uuid
import copy
import math
from query import validate_query, match_query
from storage import load_documents, save_documents


class Collection:
    def __init__(self, name):
        self.name = name
        self._documents = load_documents(name)

    def _is_json_compatible(self, value, _active=None):
        if _active is None:
            _active = set()

        if value is None or isinstance(value, (str, bool, int)):
            return True

        if isinstance(value, float):
            return math.isfinite(value)

        if isinstance(value, (list, dict)):
            object_id = id(value)

            if object_id in _active:
                return False

            _active.add(object_id)

            try:
                if isinstance(value, list):
                    return all(
                        self._is_json_compatible(item, _active)
                        for item in value
                    )

                return all(
                    isinstance(key, str)
                    and self._is_json_compatible(item, _active)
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

        duplicate = copy.deepcopy(document)

        _id = uuid.uuid4()

        while str(_id) in self._documents:
            _id = uuid.uuid4()

        duplicate["_id"] = str(_id)

        documents_copy = self._documents.copy()
        documents_copy[str(_id)] = duplicate

        save_documents(self.name, documents_copy)
        self._documents = documents_copy

        return str(_id)

    def retrieve_document(self, _id):
        if not isinstance(_id, str):
            raise TypeError("Document _id must be a string")

        if not _id:
            raise ValueError("Document _id cannot be empty")

        if _id not in self._documents:
            raise KeyError(f"Document with _id '{_id}' not found")

        return copy.deepcopy(self._documents[_id])

    def update_document(self, _id, updates):
        if not isinstance(_id, str):
            raise TypeError("Document _id must be a string")

        if not _id:
            raise ValueError("Document _id cannot be empty")

        if _id not in self._documents:
            raise KeyError(f"Document with _id '{_id}' not found")

        if not isinstance(updates, dict):
            raise TypeError("Updates must be a dictionary")

        if not self._is_json_compatible(updates):
            raise TypeError("Updates must contain only JSON-compatible values")

        if "_id" in updates:
            raise ValueError("Updates cannot contain '_id' field")

        documents_copy = self._documents.copy()

        updated_document = copy.deepcopy(self._documents[_id])
        updated_document.update(copy.deepcopy(updates))

        documents_copy[_id] = updated_document

        save_documents(self.name, documents_copy)
        self._documents = documents_copy

        return copy.deepcopy(updated_document)

    def delete_document(self, _id):
        if not isinstance(_id, str):
            raise TypeError("Document _id must be a string")

        if not _id:
            raise ValueError("Document _id cannot be empty")

        if _id not in self._documents:
            raise KeyError(f"Document with _id '{_id}' not found")

        documents_copy = self._documents.copy()
        del documents_copy[_id]

        save_documents(self.name, documents_copy)
        self._documents = documents_copy

    def find(self, query):
        matching_documents = []
        validate_query(query)

        for doc in self._documents.values():
            if match_query(doc, query):
                matching_documents.append(copy.deepcopy(doc))

        return matching_documents