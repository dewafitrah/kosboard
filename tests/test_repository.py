import unittest

from taskboard.protocol import ProtocolError, decode, encode
from taskboard.repository import SqliteTaskRepository


class RepositoryTest(unittest.TestCase):
    def setUp(self):
        self.repo = SqliteTaskRepository(":memory:")

    def tearDown(self):
        self.repo.close()

    def test_crud(self):
        task = self.repo.save({"title": "Sweep", "owner": "A"})
        self.assertEqual("TODO", task["status"])
        self.repo.save({**task, "owner": "B"})
        self.repo.update_status(task["id"], "IN_PROGRESS")
        self.assertEqual([{**task, "owner": "B", "status": "IN_PROGRESS"}],
                         self.repo.find_all())
        self.assertTrue(self.repo.delete(task["id"]))
        self.assertFalse(self.repo.delete(task["id"]))
        self.assertIsNone(self.repo.update_status(99, "DONE"))


class ProtocolTest(unittest.TestCase):
    def test_round_trip_and_bad_input(self):
        self.assertEqual({"a": 1}, decode(encode({"a": 1}).strip()))
        for bad in (b"hello", b"[1]", b"\xff"):
            with self.assertRaises(ProtocolError):
                decode(bad)