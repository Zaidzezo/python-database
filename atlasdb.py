from collection import Collection
import re

class AtlasDB:
    def __init__(self):
        self._collections = {}

    def collection(self, name):
        if not isinstance(name, str):
            raise TypeError("Collection name must be a string")

        if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
            raise ValueError(
                "Collection name may only contain letters, numbers, underscores, and hyphens"
            )

        if name not in self._collections:
            self._collections[name] = Collection(name)

        return self._collections[name]