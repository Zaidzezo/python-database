import json
import math
import os
from pathlib import Path

from exceptions import CorruptedJsonError, OsLevelError
from collection_names import is_canonical_collection_name


def _collection_file_path(name, data_dir):
    return Path(data_dir) / f"{name}.json"


def _reject_non_finite_constant(value):
    raise CorruptedJsonError(
        f"Stored JSON contains a non-standard numeric constant: {value}"
    )


def _parse_finite_float(value):
    number = float(value)

    if not math.isfinite(number):
        raise CorruptedJsonError(
            f"Stored JSON contains a non-finite number: {value}"
        )

    return number

def _reject_duplicate_keys(pairs):
    result = {}

    for key, value in pairs:
        if key in result:
            raise CorruptedJsonError(
                f"Stored JSON contains a duplicate object key: {key}"
            )

        result[key] = value

    return result

def load_documents(name, data_dir="data"):
    path = _collection_file_path(name, data_dir)

    try:
        with open(path, "r", encoding="utf-8") as f:
            documents = json.load(
                f,
                parse_constant=_reject_non_finite_constant,
                parse_float=_parse_finite_float,
                object_pairs_hook=_reject_duplicate_keys
            )

            if not isinstance(documents, dict):
                raise CorruptedJsonError(
                    f"{path} must contain a JSON object at its root"
                )

            for document_id, document in documents.items():
                if not isinstance(document, dict):
                    raise CorruptedJsonError(
                        f"{path} contains a document that is not a JSON object"
                    )

                if "_id" not in document:
                    raise CorruptedJsonError(
                        f"{path} contains a document without an '_id' field"
                    )

                if not isinstance(document["_id"], str):
                    raise CorruptedJsonError(
                        f"{path} contains a document whose '_id' is not a string"
                    )

                if document["_id"] != document_id:
                    raise CorruptedJsonError(
                        f"{path} contains a document whose '_id' does not match its storage key"
                    )

            return documents

    except FileNotFoundError:
        return {}

    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise CorruptedJsonError(
            f"{path} contains malformed or corrupted data: {exc}"
        ) from exc

    except OSError as exc:
        raise OsLevelError(
            f"Failed to load {path}: {exc}"
        ) from exc


def save_documents(name, documents, data_dir="data"):
    path = _collection_file_path(name, data_dir)
    temp_path = path.with_name(f"{path.name}.tmp")

    succeeded = False

    try:
        os.makedirs(path.parent, exist_ok=True)

        with open(temp_path, "w", encoding="utf-8") as f:
            json.dump(documents, f, indent=4)

        os.replace(temp_path, path)
        succeeded = True

    except OSError as exc:
        raise OsLevelError(
            f"Failed to save {path}: {exc}"
        ) from exc

    finally:
        if not succeeded:
            try:
                os.remove(temp_path)

            except FileNotFoundError:
                pass

            except OSError:
                pass

def list_collections(data_dir="data"):
    directory = Path(data_dir)

    try:
        with os.scandir(directory) as entries:
            names = []

            for entry in entries:
                if not entry.name.endswith(".json"):
                    continue

                if not entry.is_file(follow_symlinks=False):
                    continue

                name = entry.name[:-5]

                if not is_canonical_collection_name(name):
                    continue

                names.append(name)

    except FileNotFoundError:
        return []

    except OSError as exc:
        raise OsLevelError(
            f"Failed to list collections in {directory}: {exc}"
        ) from exc

    return sorted(names)