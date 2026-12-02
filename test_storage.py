import os
import json
import shutil
import tempfile
import unittest
from unittest.mock import patch

from storage import load_documents, save_documents
from exceptions import CorruptedJsonError, OsLevelError
from atlasdb import AtlasDB


class TestStorage(unittest.TestCase):
    def setUp(self):
        self._original_cwd = os.getcwd()
        self._temp_dir = tempfile.mkdtemp()
        os.chdir(self._temp_dir)

    def tearDown(self):
        os.chdir(self._original_cwd)
        shutil.rmtree(self._temp_dir, ignore_errors=True)

    # --- load_documents ---

    def test_load_nonexistent_collection_returns_empty_dict(self):
        result = load_documents("does_not_exist")
        self.assertEqual(result, {})

    def test_load_does_not_create_a_file(self):
        load_documents("does_not_exist")
        self.assertFalse(os.path.exists(os.path.join("data", "does_not_exist.json")))

    def test_load_corrupted_json_raises_corruptedjsonerror(self):
        path = os.path.join("data", "broken.json")
        os.makedirs("data", exist_ok=True)
        with open(path, "w") as f:
            f.write("{this is not valid json")

        with self.assertRaises(CorruptedJsonError):
            load_documents("broken")

    def test_load_empty_file_raises_corruptedjsonerror(self):
        # An empty file is not valid JSON either (json.load needs at
        # least "{}"), so this must be treated as corrupted, not as
        # "no documents."
        path = os.path.join("data", "empty.json")
        os.makedirs("data", exist_ok=True)
        with open(path, "w") as f:
            f.write("")

        with self.assertRaises(CorruptedJsonError):
            load_documents("empty")

    def test_load_os_error_raises_oslevelerror(self):
        path = os.path.join("data", "users.json")
        os.makedirs("data", exist_ok=True)

        with open(path, "w", encoding="utf-8") as f:
            f.write("{}")

        with patch(
            "builtins.open",
            side_effect=PermissionError("permission denied")
        ):
            with self.assertRaises(OsLevelError) as context:
                load_documents("users")

        self.assertIsInstance(context.exception.__cause__, PermissionError)

    def test_load_invalid_utf8_raises_corruptedjsonerror(self):
        path = os.path.join("data", "invalid.json")
        os.makedirs("data", exist_ok=True)

        with open(path, "wb") as f:
            f.write(b"\xff\xfe\xff")

        with self.assertRaises(CorruptedJsonError) as context:
            load_documents("invalid")

        self.assertIsInstance(context.exception.__cause__, UnicodeDecodeError)

    # --- save_documents: basic behavior ---

    def test_save_creates_data_directory(self):
        self.assertFalse(os.path.exists("data"))
        save_documents("users", {"1": {"_id": "1", "name": "Ali"}})
        self.assertTrue(os.path.isdir("data"))

    def test_save_creates_file_with_correct_name(self):
        save_documents("users", {})
        self.assertTrue(os.path.exists(os.path.join("data", "users.json")))

    def test_save_writes_correct_content(self):
        documents = {"1": {"_id": "1", "name": "Ali", "age": 16}}
        save_documents("users", documents)

        with open(os.path.join("data", "users.json")) as f:
            on_disk = json.load(f)

        self.assertEqual(on_disk, documents)

    def test_save_does_not_leave_temp_file_behind(self):
        save_documents("users", {"1": {"_id": "1"}})
        self.assertFalse(os.path.exists(os.path.join("data", "users.json.tmp")))

    def test_save_overwrites_rather_than_merges(self):
        save_documents("users", {"1": {"_id": "1", "name": "Ali"}})
        save_documents("users", {"2": {"_id": "2", "name": "Sara"}})

        with open(os.path.join("data", "users.json")) as f:
            on_disk = json.load(f)

        self.assertEqual(on_disk, {"2": {"_id": "2", "name": "Sara"}})

    def test_save_os_error_raises_oslevelerror(self):
        # Simulate a real disk/permission failure without actually
        # needing a full disk or restricted permissions: patch the
        # one call that touches the OS at the critical step.
        with patch("storage.os.replace", side_effect=OSError("disk full")):
            with self.assertRaises(OsLevelError):
                save_documents("users", {"1": {"_id": "1"}})

    def test_save_os_error_does_not_corrupt_real_file(self):
        # The real file must be untouched if the swap step fails --
        # this is the whole point of writing to a temp file first.
        save_documents("users", {"1": {"_id": "1", "name": "Ali"}})

        with patch("storage.os.replace", side_effect=OSError("disk full")):
            with self.assertRaises(OsLevelError):
                save_documents("users", {"2": {"_id": "2", "name": "Sara"}})

        with open(os.path.join("data", "users.json")) as f:
            on_disk = json.load(f)
        self.assertEqual(on_disk, {"1": {"_id": "1", "name": "Ali"}})

    def test_save_os_error_cleans_up_temp_file(self):
        with patch(
            "storage.os.replace",
            side_effect=OSError("disk full")
        ):
            with self.assertRaises(OsLevelError):
                save_documents("users", {"1": {"_id": "1"}})

        temp_path = os.path.join("data", "users.json.tmp")

        self.assertFalse(os.path.exists(temp_path))

    # --- round trip ---

    def test_save_then_load_round_trip(self):
        documents = {
            "1": {"_id": "1", "name": "Ali", "active": True, "tags": [1, 2, 3]},
        }
        save_documents("users", documents)
        loaded = load_documents("users")
        self.assertEqual(loaded, documents)

    def test_save_then_load_empty_dict(self):
        save_documents("users", {})
        loaded = load_documents("users")
        self.assertEqual(loaded, {})


class TestCollectionPersistsAcrossRestart(unittest.TestCase):
    def setUp(self):
        self._original_cwd = os.getcwd()
        self._temp_dir = tempfile.mkdtemp()
        os.chdir(self._temp_dir)

    def tearDown(self):
        os.chdir(self._original_cwd)
        shutil.rmtree(self._temp_dir, ignore_errors=True)

    def test_inserted_document_survives_simulated_restart(self):
        db1 = AtlasDB()
        users1 = db1.collection("users")
        doc_id = users1.insert_document({"name": "Ali"})

        db2 = AtlasDB()
        users2 = db2.collection("users")

        retrieved = users2.retrieve_document(doc_id)
        self.assertEqual(retrieved["name"], "Ali")

    def test_updated_document_survives_simulated_restart(self):
        db1 = AtlasDB()
        users1 = db1.collection("users")
        doc_id = users1.insert_document({"name": "Ali", "age": 16})
        users1.update_document(doc_id, {"age": 17})

        db2 = AtlasDB()
        users2 = db2.collection("users")

        retrieved = users2.retrieve_document(doc_id)
        self.assertEqual(retrieved["age"], 17)

    def test_deleted_document_stays_deleted_after_simulated_restart(self):
        db1 = AtlasDB()
        users1 = db1.collection("users")
        doc_id = users1.insert_document({"name": "Ali"})
        users1.delete_document(doc_id)

        db2 = AtlasDB()
        users2 = db2.collection("users")

        with self.assertRaises(KeyError):
            users2.retrieve_document(doc_id)


if __name__ == "__main__":
    unittest.main()