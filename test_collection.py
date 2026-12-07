import os
import shutil
import tempfile
import unittest
import copy
from unittest.mock import patch
from uuid import UUID

from atlasdb import AtlasDB
from exceptions import UnsupportedOperatorError, OsLevelError


class IsolatedStorageTestCase(unittest.TestCase):
    """
    Base class that runs each test in a fresh temp directory, so
    data/test_collection.json never accumulates documents across
    test methods, classes, or separate runs of the suite.
    """

    def setUp(self):
        self._original_cwd = os.getcwd()
        self._temp_dir = tempfile.mkdtemp()
        os.chdir(self._temp_dir)

    def tearDown(self):
        os.chdir(self._original_cwd)
        shutil.rmtree(self._temp_dir, ignore_errors=True)


class TestJSONCompatibility(IsolatedStorageTestCase):
    """Test validation of JSON-compatible values."""

    def setUp(self):
        super().setUp()
        self.db = AtlasDB()
        self.collection = self.db.collection("test_collection")

    def test_valid_basic_values(self):
        valid_values = [
            "sara",
            30,
            3.14,
            True,
            False,
            None,
        ]

        for value in valid_values:
            with self.subTest(value=value):
                self.assertTrue(
                    self.collection._is_json_compatible(value)
                )

    def test_valid_lists_and_dictionaries(self):
        valid_values = [
            [],
            {},
            [1, 2, 3],
            {"name": "sett", "age": 30},
            {"user": {"years": 30, "months": 6}},
            {"languages": ["python", "go"]},
            {"mixed": [1, "hello", True, None, {"score": 3.14}]},
        ]

        for value in valid_values:
            with self.subTest(value=value):
                self.assertTrue(
                    self.collection._is_json_compatible(value)
                )

    def test_invalid_values(self):
        invalid_values = [
            {"python", "go"},
            set(),
            (1, 2, 3),
            lambda x: x,
            float("inf"),
            float("-inf"),
            float("nan"),
            {1: "one", 2: "two"},
            {"nested": [{"invalid": {"python", "go"}}]},
        ]

        for value in invalid_values:
            with self.subTest(value=repr(value)):
                self.assertFalse(
                    self.collection._is_json_compatible(value)
                )

    def test_circular_dictionary_is_rejected(self):
        document = {}
        document["self"] = document

        self.assertFalse(
            self.collection._is_json_compatible(document)
        )

    def test_circular_list_is_rejected(self):
        values = []
        values.append(values)

        self.assertFalse(
            self.collection._is_json_compatible(values)
        )

    def test_shared_references_are_json_compatible(self):
        shared = {"language": "Python"}

        document = {
            "primary": shared,
            "secondary": shared
        }

        self.assertTrue(
            self.collection._is_json_compatible(document)
        )

    def test_excessively_nested_document_is_rejected(self):
        nested_value = "deep"

        for _ in range(101):
            nested_value = [nested_value]

        document = {"payload": nested_value}

        with self.assertRaises(TypeError):
            self.collection.insert_document(document)


class TestInsertDocument(IsolatedStorageTestCase):
    """Test insertion of documents into a Collection."""

    def setUp(self):
        super().setUp()
        self.db = AtlasDB()
        self.collection = self.db.collection("test_collection")

    def test_insert_returns_an_id(self):
        document_id = self.collection.insert_document(
            {"name": "sett", "age": 30}
        )

        self.assertIsInstance(document_id, str)
        self.assertTrue(document_id)

    def test_insert_stores_document(self):
        document_id = self.collection.insert_document(
            {"name": "sett", "age": 30}
        )

        self.assertIn(document_id, self.collection._documents)

    def test_stored_document_has_correct_values(self):
        document_id = self.collection.insert_document(
            {"name": "sett", "age": 30}
        )

        stored = self.collection._documents[document_id]

        self.assertEqual(stored["name"], "sett")
        self.assertEqual(stored["age"], 30)

    def test_stored_id_matches_dictionary_key(self):
        document_id = self.collection.insert_document(
            {"name": "sett", "age": 30}
        )

        self.assertEqual(
            self.collection._documents[document_id]["_id"],
            document_id,
        )

    def test_identical_documents_get_different_ids(self):
        first_id = self.collection.insert_document(
            {"name": "sett", "age": 30}
        )
        second_id = self.collection.insert_document(
            {"name": "sett", "age": 30}
        )

        self.assertNotEqual(first_id, second_id)
        self.assertEqual(len(self.collection._documents), 2)

    def test_caller_cannot_supply_id(self):
        with self.assertRaises(ValueError):
            self.collection.insert_document(
                {"_id": "my-id", "name": "sett"}
            )

        self.assertEqual(len(self.collection._documents), 0)

    def test_invalid_document_is_rejected(self):
        with self.assertRaises(TypeError):
            self.collection.insert_document(
                {"name": "sett", "skills": {"Python", "Go"}}
            )

        self.assertEqual(len(self.collection._documents), 0)

    def test_inserting_does_not_modify_original_document(self):
        original = {
            "name": "sett",
            "metadata": {"level": "beginner"},
        }

        original_before = {
            "name": "sett",
            "metadata": {"level": "beginner"},
        }

        self.collection.insert_document(original)

        self.assertEqual(original, original_before)
        self.assertNotIn("_id", original)

    def test_failed_insert_does_not_modify_memory_or_disk(self):
        self.collection.insert_document({"name": "existing"})

        original_state = copy.deepcopy(self.collection._documents)

        with patch(
            "collection.save_documents",
            side_effect=OsLevelError("disk full")
        ) as mock_save:
            with self.assertRaises(OsLevelError):
                self.collection.insert_document({"name": "new"})

        mock_save.assert_called_once()

        self.assertEqual(self.collection._documents, original_state)

        reloaded = AtlasDB().collection("test_collection")
        self.assertEqual(reloaded._documents, original_state)

    def test_insert_rejects_circular_document(self):
        document = {"name": "Ali"}
        document["metadata"] = document

        with self.assertRaises(TypeError):
            self.collection.insert_document(document)

        self.assertEqual(self.collection._documents, {})

    def test_uuid_collision_generates_new_id(self):
        existing_id = self.collection.insert_document(
            {"name": "Existing"}
        )

        collision_id = UUID(existing_id)
        new_id = UUID("00000000-0000-0000-0000-000000000001")

        with patch(
            "collection.uuid.uuid4",
            side_effect=[collision_id, new_id]
        ) as mock_uuid:
            inserted_id = self.collection.insert_document(
                {"name": "New"}
            )

        mock_uuid.assert_called()
        self.assertEqual(inserted_id, str(new_id))
        self.assertEqual(len(self.collection._documents), 2)

        self.assertEqual(
            self.collection.retrieve_document(existing_id)["name"],
            "Existing"
        )

        self.assertEqual(
            self.collection.retrieve_document(inserted_id)["name"],
            "New"
        )


class TestRetrieveDocument(IsolatedStorageTestCase):
    """Test retrieval of documents from a Collection."""

    def setUp(self):
        super().setUp()
        self.db = AtlasDB()
        self.collection = self.db.collection("test_collection")

    def test_retrieve_existing_document(self):
        document = {"name": "sett", "age": 30}
        document_id = self.collection.insert_document(document)

        retrieved = self.collection.retrieve_document(document_id)

        self.assertEqual(retrieved["name"], "sett")
        self.assertEqual(retrieved["age"], 30)
        self.assertEqual(retrieved["_id"], document_id)

    def test_retrieve_nonexistent_document_raises_keyerror(self):
        with self.assertRaises(KeyError):
            self.collection.retrieve_document("nonexistent-id")

    def test_retrieve_with_non_string_id_raises_typeerror(self):
        with self.assertRaises(TypeError):
            self.collection.retrieve_document(123)

    def test_retrieve_with_empty_string_id_raises_valueerror(self):
        with self.assertRaises(ValueError):
            self.collection.retrieve_document("")

    def test_retrieve_with_none(self):
        with self.assertRaises(TypeError):
            self.collection.retrieve_document(None)

    def test_retrieve_returns_deepcopy(self):
        document = {"name": "sett", "age": 30}
        document_id = self.collection.insert_document(document)

        retrieved = self.collection.retrieve_document(document_id)
        retrieved["name"] = "modified"

        original = self.collection._documents[document_id]
        self.assertEqual(original["name"], "sett")


class TestUpdateDocument(IsolatedStorageTestCase):
    """Test updating documents in a Collection."""

    def setUp(self):
        super().setUp()
        self.db = AtlasDB()
        self.collection = self.db.collection("test_collection")

    def test_update_existing_document(self):
        document = {"name": "sett", "age": 30}
        document_id = self.collection.insert_document(document)

        updates = {"age": 31, "city": "New York"}
        updated_document = self.collection.update_document(
            document_id, updates
        )

        self.assertEqual(updated_document["age"], 31)
        self.assertEqual(updated_document["city"], "New York")
        self.assertEqual(updated_document["_id"], document_id)

    def test_update_nonexistent_document_raises_keyerror(self):
        with self.assertRaises(KeyError):
            self.collection.update_document(
                "nonexistent-id", {"age": 31}
            )

    def test_update_with_empty_updates_continues_regularly(self):
        document = {"name": "sett", "age": 30}
        document_id = self.collection.insert_document(document)

        updated_document = self.collection.update_document(
            document_id, {}
        )

        self.assertEqual(updated_document["name"], "sett")
        self.assertEqual(updated_document["age"], 30)

    def test_update_with_non_string_id_raises_typeerror(self):
        with self.assertRaises(TypeError):
            self.collection.update_document(123, {"age": 31})

    def test_update_with_empty_string_id_raises_valueerror(self):
        with self.assertRaises(ValueError):
            self.collection.update_document("", {"age": 31})

    def test_update_with_none_id_raises_typeerror(self):
        with self.assertRaises(TypeError):
            self.collection.update_document(None, {"age": 31})

    def test_update_the_id_should_raise_ValueError(self):
        document = {"name": "sett", "age": 30}
        document_id = self.collection.insert_document(document)

        with self.assertRaises(ValueError):
            self.collection.update_document(
                document_id, {"_id": "new-id"}
            )

    def test_update_with_non_dict_updates_raises_typeerror(self):
        document = {"name": "sett", "age": 30}
        document_id = self.collection.insert_document(document)

        with self.assertRaises(TypeError):
            self.collection.update_document(
                document_id, ["age", 31]
            )

    def test_update_with_invalid_updates_raises_typeerror(self):
        document = {"name": "sett", "age": 30}
        document_id = self.collection.insert_document(document)

        with self.assertRaises(TypeError):
            self.collection.update_document(
                document_id, {"skills": {"Python", "Go"}}
            )

    def test_update_returns_deepcopy(self):
        document = {"name": "sett", "age": 30}
        document_id = self.collection.insert_document(document)

        updates = {"age": 31}
        updated_document = self.collection.update_document(
            document_id, updates
        )

        updated_document["age"] = 32

        original = self.collection._documents[document_id]
        self.assertEqual(original["age"], 31)

    def test_failed_update_does_not_modify_memory_or_disk(self):
        document_id = self.collection.insert_document({
            "name": "Ali",
            "age": 16
        })

        original_state = copy.deepcopy(self.collection._documents)

        with patch(
            "collection.save_documents",
            side_effect=OsLevelError("disk full")
        ) as mock_save:
            with self.assertRaises(OsLevelError):
                self.collection.update_document(
                    document_id,
                    {"age": 17}
                )

        mock_save.assert_called_once()

        self.assertEqual(self.collection._documents, original_state)

        reloaded = AtlasDB().collection("test_collection")
        self.assertEqual(reloaded._documents, original_state)


class TestDeleteDocument(IsolatedStorageTestCase):
    """Test deletion of documents from a Collection."""

    def setUp(self):
        super().setUp()
        self.db = AtlasDB()
        self.collection = self.db.collection("test_collection")

    def test_delete_existing_document(self):
        document = {"name": "sett", "age": 30}
        document_id = self.collection.insert_document(document)

        self.collection.delete_document(document_id)

        with self.assertRaises(KeyError):
            self.collection.retrieve_document(document_id)

    def test_delete_nonexistent_document_raises_keyerror(self):
        with self.assertRaises(KeyError):
            self.collection.delete_document("nonexistent-id")

    def test_delete_with_non_string_id_raises_typeerror(self):
        with self.assertRaises(TypeError):
            self.collection.delete_document(123)

    def test_delete_with_empty_string_id_raises_valueerror(self):
        with self.assertRaises(ValueError):
            self.collection.delete_document("")

    def test_delete_with_none_id_raises_typeerror(self):
        with self.assertRaises(TypeError):
            self.collection.delete_document(None)

    def test_delete_removes_document_from_storage(self):
        document = {"name": "sett", "age": 30}
        document_id = self.collection.insert_document(document)

        self.collection.delete_document(document_id)

        self.assertNotIn(document_id, self.collection._documents)

    def test_update_does_not_retain_references_to_nested_values(self):
        document_id = self.collection.insert_document(
            {"name": "sett"}
        )

        updates = {
            "settings": {"theme": "dark"},
            "tags": ["database"],
        }

        self.collection.update_document(document_id, updates)

        # Modify the original updates after the operation.
        updates["settings"]["theme"] = "light"
        updates["tags"].append("modified")

        stored = self.collection.retrieve_document(document_id)

        self.assertEqual(stored["settings"], {"theme": "dark"})
        self.assertEqual(stored["tags"], ["database"])

    def test_failed_delete_does_not_modify_memory_or_disk(self):
        document_id = self.collection.insert_document({
            "name": "Ali",
            "age": 16
        })

        original_state = copy.deepcopy(self.collection._documents)

        with patch(
            "collection.save_documents",
            side_effect=OsLevelError("disk full")
        ) as mock_save:
            with self.assertRaises(OsLevelError):
                self.collection.delete_document(document_id)

        mock_save.assert_called_once()

        self.assertEqual(self.collection._documents, original_state)

        reloaded = AtlasDB().collection("test_collection")
        self.assertEqual(reloaded._documents, original_state)


class TestFindDocuments(IsolatedStorageTestCase):
    """Test Collection.find() wiring: validation, scanning, deep-copy."""

    def setUp(self):
        super().setUp()
        self.db = AtlasDB()
        self.collection = self.db.collection("test_collection")
        self.collection.insert_document({"name": "Zaid", "age": 25})
        self.collection.insert_document({"name": "Sara", "age": 17})
        self.collection.insert_document({"name": "Omar", "age": 30})

    def test_find_returns_matching_documents(self):
        results = self.collection.find({"name": "Sara"})
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["name"], "Sara")

    def test_find_returns_empty_list_when_nothing_matches(self):
        results = self.collection.find({"name": "Nobody"})
        self.assertEqual(results, [])

    def test_find_empty_query_returns_all_documents(self):
        results = self.collection.find({})
        self.assertEqual(len(results), 3)

    def test_find_with_operators(self):
        results = self.collection.find({"age": {"$gt": 20, "$lt": 30}})
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["name"], "Zaid")

    def test_find_with_or(self):
        results = self.collection.find(
            {"$or": [{"name": "Sara"}, {"name": "Omar"}]}
        )
        names = {doc["name"] for doc in results}
        self.assertEqual(names, {"Sara", "Omar"})

    def test_find_invalid_query_type_raises_typeerror(self):
        with self.assertRaises(TypeError):
            self.collection.find("not a dict")

    def test_find_unsupported_operator_raises_before_scanning(self):
        with self.assertRaises(UnsupportedOperatorError):
            self.collection.find({"age": {"$bad_op": 20}})

    def test_find_validates_even_with_empty_collection(self):
        empty_collection = self.db.collection("empty")
        with self.assertRaises(UnsupportedOperatorError):
            empty_collection.find({"age": {"$bad_op": 20}})

    def test_find_returns_deepcopy(self):
        results = self.collection.find({"name": "Sara"})
        results[0]["name"] = "modified"

        fresh = self.collection.find({"name": "Sara"})
        self.assertEqual(fresh[0]["name"], "Sara")

    def test_find_with_top_level_and_raises_unsupportedoperatorerror(self):
        with self.assertRaises(UnsupportedOperatorError):
            self.collection.find({"$and": [{"name": "Sara"}]})

    def test_find_nested_query_against_non_dict_field_returns_empty_not_error(self):
        # "name" is a string on every document in this collection -- a
        # nested-shaped query against it must cleanly return no matches.
        results = self.collection.find({"name": {"foo": "bar"}})
        self.assertEqual(results, [])

    def test_find_returns_complete_documents(self):
        results = self.collection.find({"name": "Sara"})

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["name"], "Sara")
        self.assertEqual(results[0]["age"], 17)
        self.assertIn("_id", results[0])

    def test_find_preserves_encounter_order(self):
        results = self.collection.find({})

        names = [doc["name"] for doc in results]

        self.assertEqual(names, ["Zaid", "Sara", "Omar"])

    def test_find_distinguishes_booleans_from_numbers_inside_arrays(self):
        true_id = self.collection.insert_document({"scores": [True]})
        one_id = self.collection.insert_document({"scores": [1]})

        false_id = self.collection.insert_document({"scores": [False]})
        zero_id = self.collection.insert_document({"scores": [0]})

        true_results = self.collection.find({"scores": [True]})
        one_results = self.collection.find({"scores": [1]})

        false_results = self.collection.find({"scores": [False]})
        zero_results = self.collection.find({"scores": [0]})

        self.assertEqual(
            [doc["_id"] for doc in true_results],
            [true_id]
        )

        self.assertEqual(
            [doc["_id"] for doc in one_results],
            [one_id]
        )

        self.assertEqual(
            [doc["_id"] for doc in false_results],
            [false_id]
        )

        self.assertEqual(
            [doc["_id"] for doc in zero_results],
            [zero_id]
        )

if __name__ == "__main__":
    unittest.main()