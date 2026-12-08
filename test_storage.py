import os
import json
import shutil
import tempfile
import unittest
from unittest.mock import patch

from storage import load_documents, save_documents, list_collections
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

    def _write_collection_json(self, name, data):
        os.makedirs("data", exist_ok=True)
        path = os.path.join("data", f"{name}.json")

        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)

    def _write_collection_text(self, name, content):
        os.makedirs("data", exist_ok=True)
        path = os.path.join("data", f"{name}.json")

        with open(path, "w", encoding="utf-8") as f:
            f.write(content)

    # --- load_documents ---

    def test_load_nonexistent_collection_returns_empty_dict(self):
        result = load_documents("does_not_exist")
        self.assertEqual(result, {})

    def test_load_does_not_create_a_file(self):
        load_documents("does_not_exist")
        self.assertFalse(
            os.path.exists(os.path.join("data", "does_not_exist.json"))
        )

    def test_load_corrupted_json_raises_corruptedjsonerror(self):
        path = os.path.join("data", "broken.json")
        os.makedirs("data", exist_ok=True)

        with open(path, "w") as f:
            f.write("{this is not valid json")

        with self.assertRaises(CorruptedJsonError):
            load_documents("broken")

    def test_load_empty_file_raises_corruptedjsonerror(self):
        # An empty file is not valid JSON either.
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

        self.assertIsInstance(
            context.exception.__cause__,
            PermissionError
        )

    def test_load_invalid_utf8_raises_corruptedjsonerror(self):
        path = os.path.join("data", "invalid.json")
        os.makedirs("data", exist_ok=True)

        with open(path, "wb") as f:
            f.write(b"\xff\xfe\xff")

        with self.assertRaises(CorruptedJsonError) as context:
            load_documents("invalid")

        self.assertIsInstance(
            context.exception.__cause__,
            UnicodeDecodeError
        )

    # --- load_documents: persisted structure validation ---

    def test_load_non_dictionary_root_raises_corruptedjsonerror(self):
        invalid_roots = [
            [],
            None,
            123,
            "not a dictionary"
        ]

        for root in invalid_roots:
            with self.subTest(root=root):
                self._write_collection_json("invalid_root", root)

                with self.assertRaises(CorruptedJsonError):
                    load_documents("invalid_root")

    def test_load_non_dictionary_document_raises_corruptedjsonerror(self):
        invalid_documents = [
            [],
            None,
            123,
            "not a document"
        ]

        for document in invalid_documents:
            with self.subTest(document=document):
                self._write_collection_json(
                    "invalid_document",
                    {"doc-1": document}
                )

                with self.assertRaises(CorruptedJsonError):
                    load_documents("invalid_document")

    def test_load_document_without_id_raises_corruptedjsonerror(self):
        self._write_collection_json(
            "missing_id",
            {"doc-1": {"name": "Ali"}}
        )

        with self.assertRaises(CorruptedJsonError):
            load_documents("missing_id")

    def test_load_document_with_mismatched_id_raises_corruptedjsonerror(self):
        self._write_collection_json(
            "mismatched_id",
            {"doc-1": {"_id": "doc-2", "name": "Ali"}}
        )

        with self.assertRaises(CorruptedJsonError):
            load_documents("mismatched_id")

    def test_load_non_finite_numbers_raises_corruptedjsonerror(self):
        invalid_numbers = {
            "nan": '{"doc-1": {"_id": "doc-1", "profile": {"score": NaN}}}',
            "positive_infinity": '{"doc-1": {"_id": "doc-1", "profile": {"score": Infinity}}}',
            "negative_infinity": '{"doc-1": {"_id": "doc-1", "profile": {"score": -Infinity}}}',
            "overflow": '{"doc-1": {"_id": "doc-1", "profile": {"score": 1e9999}}}',
        }

        for name, content in invalid_numbers.items():
            with self.subTest(name=name):
                self._write_collection_text(name, content)

                with self.assertRaises(CorruptedJsonError):
                    load_documents(name)

    def test_load_duplicate_top_level_keys_raises_corruptedjsonerror(self):
        self._write_collection_text(
            "duplicate_keys",
            '{"doc-1": {"_id": "doc-1", "name": "Ali"},'
            '"doc-1": {"_id": "doc-1", "name": "Sara"}}'
        )

        with self.assertRaises(CorruptedJsonError):
            load_documents("duplicate_keys")


    def test_load_duplicate_nested_keys_raises_corruptedjsonerror(self):
        self._write_collection_text(
            "duplicate_nested_keys",
            '{"doc-1": {"_id": "doc-1", "name": "Ali", "name": "Sara"}}'
        )

        with self.assertRaises(CorruptedJsonError):
            load_documents("duplicate_nested_keys")

    def test_load_non_string_persisted_id_raises_corruptedjsonerror(self):
        self._write_collection_json(
            "non_string_id",
            {"doc-1": {"_id": 123, "name": "Ali"}}
        )

        with self.assertRaisesRegex(CorruptedJsonError, "_id.*string"):
            load_documents("non_string_id")

    # --- save_documents: basic behavior ---

    def test_save_creates_data_directory(self):
        self.assertFalse(os.path.exists("data"))
        save_documents("users", {"1": {"_id": "1", "name": "Ali"}})
        self.assertTrue(os.path.isdir("data"))

    def test_save_creates_file_with_correct_name(self):
        save_documents("users", {})
        self.assertTrue(
            os.path.exists(os.path.join("data", "users.json"))
        )

    def test_save_writes_correct_content(self):
        documents = {
            "1": {"_id": "1", "name": "Ali", "age": 16}
        }

        save_documents("users", documents)

        with open(os.path.join("data", "users.json")) as f:
            on_disk = json.load(f)

        self.assertEqual(on_disk, documents)

    def test_save_does_not_leave_temp_file_behind(self):
        save_documents("users", {"1": {"_id": "1"}})

        self.assertFalse(
            os.path.exists(os.path.join("data", "users.json.tmp"))
        )

    def test_save_overwrites_rather_than_merges(self):
        save_documents(
            "users",
            {"1": {"_id": "1", "name": "Ali"}}
        )
        save_documents(
            "users",
            {"2": {"_id": "2", "name": "Sara"}}
        )

        with open(os.path.join("data", "users.json")) as f:
            on_disk = json.load(f)

        self.assertEqual(
            on_disk,
            {"2": {"_id": "2", "name": "Sara"}}
        )

    def test_save_os_error_raises_oslevelerror(self):
        # Simulate a disk/permission failure at the critical OS operation.
        with patch(
            "storage.os.replace",
            side_effect=OSError("disk full")
        ):
            with self.assertRaises(OsLevelError):
                save_documents("users", {"1": {"_id": "1"}})

    def test_save_os_error_does_not_corrupt_real_file(self):
        # The original file must remain intact if the replacement fails.
        save_documents(
            "users",
            {"1": {"_id": "1", "name": "Ali"}}
        )

        with patch(
            "storage.os.replace",
            side_effect=OSError("disk full")
        ):
            with self.assertRaises(OsLevelError):
                save_documents(
                    "users",
                    {"2": {"_id": "2", "name": "Sara"}}
                )

        with open(os.path.join("data", "users.json")) as f:
            on_disk = json.load(f)

        self.assertEqual(
            on_disk,
            {"1": {"_id": "1", "name": "Ali"}}
        )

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
            "1": {
                "_id": "1",
                "name": "Ali",
                "active": True,
                "tags": [1, 2, 3]
            }
        }

        save_documents("users", documents)
        loaded = load_documents("users")

        self.assertEqual(loaded, documents)

    def test_save_then_load_empty_dict(self):
        save_documents("users", {})

        loaded = load_documents("users")

        self.assertEqual(loaded, {})

    def test_cleanup_failure_does_not_hide_original_save_error(self):
        with patch(
        "storage.os.replace",
        side_effect=OSError("disk full")
        ):
            with patch(
                "storage.os.remove",
                side_effect=PermissionError("cleanup denied")
            ):
                with self.assertRaises(OsLevelError) as context:
                    save_documents("users", {"1": {"_id": "1"}})

        self.assertIsInstance(
            context.exception.__cause__,
            OSError
        )

        self.assertEqual(
            str(context.exception.__cause__),
            "disk full"
        )

    def test_list_collections_returns_sorted_valid_files_only(self):
        save_documents("users", {})
        save_documents("products", {})

        with open(
            os.path.join("data", "ignored.json.tmp"),
            "w"
        ) as f:
            f.write("temporary")

        with open(
            os.path.join("data", "invalid.name.json"),
            "w"
        ) as f:
            f.write("{}")

        os.makedirs(
            os.path.join("data", "directory.json")
        )

        self.assertEqual(
            list_collections(),
            ["products", "users"]
        )


    def test_list_collections_missing_directory_returns_empty_list(self):
        self.assertFalse(os.path.exists("data"))

        self.assertEqual(list_collections(), [])

        self.assertFalse(os.path.exists("data"))


    def test_list_collections_os_error_raises_oslevelerror(self):
        with patch(
            "storage.os.scandir",
            side_effect=PermissionError("permission denied")
        ):
            with self.assertRaises(OsLevelError) as context:
                list_collections()

        self.assertIsInstance(
            context.exception.__cause__,
            PermissionError
        )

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

    def test_sequential_writes_from_two_instances_preserve_both_documents(self):
        db1 = AtlasDB()
        db2 = AtlasDB()

        users1 = db1.collection("users")
        users2 = db2.collection("users")

        ali_id = users1.insert_document({"name": "Ali"})
        sara_id = users2.insert_document({"name": "Sara"})

        db3 = AtlasDB()
        users3 = db3.collection("users")

        self.assertEqual(
            users3.retrieve_document(ali_id)["name"],
            "Ali"
        )
        self.assertEqual(
            users3.retrieve_document(sara_id)["name"],
            "Sara"
        )

    def test_sequential_delete_from_stale_instance_preserves_new_documents(self):
        db1 = AtlasDB()
        users1 = db1.collection("users")

        ali_id = users1.insert_document({"name": "Ali"})

        db2 = AtlasDB()
        users2 = db2.collection("users")

        sara_id = users1.insert_document({"name": "Sara"})

        users2.delete_document(ali_id)

        db3 = AtlasDB()
        users3 = db3.collection("users")

        with self.assertRaises(KeyError):
            users3.retrieve_document(ali_id)

        self.assertEqual(
            users3.retrieve_document(sara_id)["name"],
            "Sara"
        )

    def test_sequential_update_from_stale_instance_preserves_new_documents(self):
        db1 = AtlasDB()
        users1 = db1.collection("users")

        ali_id = users1.insert_document({"name": "Ali", "age": 16})

        db2 = AtlasDB()
        users2 = db2.collection("users")

        sara_id = users1.insert_document({"name": "Sara"})

        users2.update_document(ali_id, {"age": 17})

        db3 = AtlasDB()
        users3 = db3.collection("users")

        self.assertEqual(users3.retrieve_document(ali_id)["age"], 17)
        self.assertEqual(users3.retrieve_document(sara_id)["name"], "Sara")

    def test_retrieve_refreshes_stale_instance_after_external_insert(self):
        db1 = AtlasDB()
        db2 = AtlasDB()

        users1 = db1.collection("users")
        users2 = db2.collection("users")

        doc_id = users1.insert_document({"name": "Sara"})

        retrieved = users2.retrieve_document(doc_id)

        self.assertEqual(retrieved["name"], "Sara")

    def test_find_refreshes_stale_instance_after_external_insert(self):
        db1 = AtlasDB()
        db2 = AtlasDB()

        users1 = db1.collection("users")
        users2 = db2.collection("users")

        doc_id = users1.insert_document({"name": "Sara"})

        results = users2.find({"name": "Sara"})

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["_id"], doc_id)

    def test_retrieve_does_not_return_externally_deleted_document(self):
        db1 = AtlasDB()
        users1 = db1.collection("users")

        doc_id = users1.insert_document({"name": "Ali"})

        db2 = AtlasDB()
        users2 = db2.collection("users")

        users1.delete_document(doc_id)

        with self.assertRaises(KeyError):
            users2.retrieve_document(doc_id)

if __name__ == "__main__":
    unittest.main()