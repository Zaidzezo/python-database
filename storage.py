import json
import os
from exceptions import CorruptedJsonError, OsLevelError

def load_documents(name):
    path = os.path.join("data", f"{name}.json")

    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    except FileNotFoundError:
        return {}

    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise CorruptedJsonError(f"{path} contains malformed or corrupted data: {e}") from e

    except OSError as e:
        raise OsLevelError(f"Failed to load {path}: {e}" ) from e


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