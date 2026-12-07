from collection import Collection
import re

WINDOWS_RESERVED_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    "COM1", "COM2", "COM3", "COM4", "COM5",
    "COM6", "COM7", "COM8", "COM9",
    "LPT1", "LPT2", "LPT3", "LPT4", "LPT5",
    "LPT6", "LPT7", "LPT8", "LPT9",
    "COM¹", "COM²", "COM³",
    "LPT¹", "LPT²", "LPT³"
}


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

        normalized_name = name.casefold()

        if normalized_name.upper() in WINDOWS_RESERVED_NAMES:
            raise ValueError(
                f"Collection name '{name}' is reserved by Windows"
            )

        if normalized_name not in self._collections:
            self._collections[normalized_name] = Collection(name)

        return self._collections[normalized_name]
