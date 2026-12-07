import os
import shutil
import tempfile
import unittest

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


if __name__ == "__main__":
    unittest.main()