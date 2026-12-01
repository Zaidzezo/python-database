import json
import os
from exceptions import CorruptedJsonError, OsLevelError

def load_documents(name):
    try:
        path = os.path.join("data", f"{name}.json")
        if not os.path.exists(path):
            return {}
            
        with open(path, "r") as f:
            return json.load(f)
        
    except json.JSONDecodeError as e:
        raise CorruptedJsonError(f"{path} data is malformed or corrupted, {e}") from e


def save_documents(name, documents):
    try:
        path = os.path.join("data", f"{name}.json")
        temp_path = path + ".tmp"
        os.makedirs(os.path.dirname(path), exist_ok=True)

        with open(temp_path, "w") as f:
            json.dump(documents, f, indent=4)
        os.replace(temp_path, path)
    except OSError as e:
        raise OsLevelError(f"failed to save {path}, {e}") from e