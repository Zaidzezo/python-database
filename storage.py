import json
import os
from exceptions import CorruptedJsonError, OsLevelError
import math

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

def load_documents(name):
    path = os.path.join("data", f"{name}.json")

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
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise CorruptedJsonError(
            f"{path} contains malformed or corrupted data: {e}"
        ) from e
    except OSError as e:
        raise OsLevelError(f"Failed to load {path}: {e}") from e
    
def save_documents(name, documents):
    path = os.path.join("data", f"{name}.json")
    temp_path = path + ".tmp"
    succeeded = False

    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)

        with open(temp_path, "w", encoding="utf-8") as f:
            json.dump(documents, f, indent=4)
        os.replace(temp_path, path)
        succeeded = True
        
    except OSError as e:
        raise OsLevelError(f"Failed to save {path}: {e}") from e

    finally:
        if not succeeded:
            try:
                os.remove(temp_path)
            except FileNotFoundError:
                pass
            except OSError:
                pass