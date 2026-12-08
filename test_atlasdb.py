import os
import shutil
import tempfile
import unittest
from pathlib import Path
from atlasdb import AtlasDB


class TestAtlasDB(unittest.TestCase):
    def setUp(self):
        self._original_cwd = os.getcwd()
        self._temp_dir = tempfile.mkdtemp()
        os.chdir(self._temp_dir)
        self.db = AtlasDB()

    def tearDown(self):
        os.chdir(self._original_cwd)
        shutil.rmtree(self._temp_dir, ignore_errors=True)

    def test_collection_creation(self):
        collection_name = "test_collection"
        collection = self.db.collection(collection_name)
        self.assertEqual(collection.name, collection_name)

    def test_collection_retrieval(self):
        collection_name = "test_collection"
        collection1 = self.db.collection(collection_name)
        collection2 = self.db.collection(collection_name)
        self.assertIs(collection1, collection2)

    def test_invalid_collection_name(self):
        with self.assertRaises(TypeError):
            self.db.collection(123)

        with self.assertRaises(ValueError):
            self.db.collection("")

        with self.assertRaises(ValueError):
            self.db.collection("   ")

    def test_collection_isolation(self):
        users = self.db.collection("users")
        products = self.db.collection("products")

        document_id = users.insert_document({"name": "Zaid"})

        with self.assertRaises(KeyError):
            products.retrieve_document(document_id)

    def test_collection_name_whitespace(self):
        with self.assertRaises(ValueError):
            self.db.collection(" users ")

    def test_collection_rejects_unsafe_names(self):
        invalid_names = [
            "../outside",
            r"..\outside",
            "/tmp/outside",
            r"C:\outside",
            "users/data",
            "users\\data",
            "bad\x00name",
            "users.data",
            "",
            "   ",
            " users ",
        ]

        for name in invalid_names:
            with self.subTest(name=repr(name)):
                with self.assertRaises(ValueError):
                    self.db.collection(name)

    def test_collection_accepts_safe_names(self):
        valid_names = [
            "users",
            "user_profiles",
            "user-data",
            "Users2026",
        ]

        for name in valid_names:
            with self.subTest(name=name):
                collection = self.db.collection(name)
                self.assertEqual(collection.name, name)

    def test_collection_rejects_windows_reserved_names(self):
        from unittest.mock import patch

        reserved_names = [
            "CON", "PRN", "AUX", "NUL",
            *[f"COM{i}" for i in range(1, 10)],
            *[f"LPT{i}" for i in range(1, 10)],
            "COM¹", "COM²", "COM³",
            "LPT¹", "LPT²", "LPT³",
            "con", "nul"
        ]

        db = AtlasDB()

        with patch("atlasdb.Collection"):
            for name in reserved_names:
                with self.subTest(name=name):
                    with self.assertRaises(ValueError):
                        db.collection(name)

    def test_collection_names_are_case_insensitive(self):
        users_lower = self.db.collection("users")
        users_upper = self.db.collection("Users")

        self.assertIs(users_lower, users_upper)

    def test_default_data_directory_is_cwd_data(self):
        users = self.db.collection("users")
        users.insert_document({"name": "Zaid"})

        expected_path = os.path.join(
            self._temp_dir,
            "data",
            "users.json"
        )

        self.assertTrue(os.path.isfile(expected_path))


    def test_custom_data_directory_accepts_path_objects(self):
        data_dir = Path(self._temp_dir) / "custom-data"
        db = AtlasDB(data_dir=data_dir)

        users = db.collection("users")
        document_id = users.insert_document({"name": "Sara"})

        self.assertTrue((data_dir / "users.json").is_file())

        reopened_db = AtlasDB(data_dir=data_dir)

        self.assertEqual(
            reopened_db.collection("users")
            .retrieve_document(document_id)["name"],
            "Sara"
        )


    def test_relative_data_directory_is_pinned_at_construction(self):
        db = AtlasDB(data_dir="pinned-data")

        expected_path = os.path.join(
            self._temp_dir,
            "pinned-data",
            "users.json"
        )

        other_dir = tempfile.mkdtemp()

        try:
            os.chdir(other_dir)

            db.collection("users").insert_document({"name": "Zaid"})

            self.assertTrue(os.path.isfile(expected_path))

            self.assertFalse(
                os.path.exists(
                    os.path.join(other_dir, "pinned-data")
                )
            )

        finally:
            os.chdir(self._temp_dir)
            shutil.rmtree(other_dir, ignore_errors=True)


    def test_empty_data_directory_is_rejected(self):
        with self.assertRaises(ValueError):
            AtlasDB(data_dir="")


    def test_invalid_data_directory_type_is_rejected(self):
        with self.assertRaises(TypeError):
            AtlasDB(data_dir=None)


    def test_list_collections_discovers_persisted_collections(self):
        self.db.collection("Users").insert_document({"name": "Zaid"})
        self.db.collection("products").insert_document({"name": "Keyboard"})

        reopened_db = AtlasDB()

        self.assertEqual(
            reopened_db.list_collections(),
            ["products", "users"]
        )


    def test_list_collections_excludes_unpersisted_collections(self):
        self.db.collection("empty_collection")

        self.assertEqual(
            self.db.list_collections(),
            []
        )

    def test_separate_database_instances_share_custom_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            writer_db = AtlasDB(data_dir=directory)

            users = writer_db.collection("Users")

            document_id = users.insert_document({
                "name": "Zaid",
                "age": 17
            })

            reader_db = AtlasDB(data_dir=directory)

            self.assertEqual(
                reader_db.list_collections(),
                ["users"]
            )

            reopened_users = reader_db.collection("users")

            document = reopened_users.retrieve_document(document_id)

            self.assertEqual(document["name"], "Zaid")
            self.assertEqual(document["age"], 17)
            self.assertEqual(document["_id"], document_id)

            users.update_document(document_id, {"age": 18})

            self.assertEqual(
                reopened_users.retrieve_document(document_id)["age"],
                18
            )

if __name__ == "__main__":
    unittest.main()