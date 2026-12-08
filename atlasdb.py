from pathlib import Path

from collection import Collection
from collection_names import normalize_collection_name
from storage import list_collections as list_persisted_collections


class AtlasDB:
    def __init__(self, data_dir="data"):
        if isinstance(data_dir, str) and not data_dir:
            raise ValueError("data_dir cannot be an empty string")

        try:
            self._data_dir = Path(data_dir).expanduser().resolve()
        except TypeError as exc:
            raise TypeError(
                "data_dir must be a string or path-like object"
            ) from exc

        self._collections = {}

    def collection(self, name):
        normalized_name = normalize_collection_name(name)

        if normalized_name not in self._collections:
            self._collections[normalized_name] = Collection(
                name,
                data_dir=self._data_dir
            )

        return self._collections[normalized_name]

    def list_collections(self):
        return list_persisted_collections(self._data_dir)