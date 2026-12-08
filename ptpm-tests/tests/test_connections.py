"""Тесты связей между объектами (/api/connections)."""

import unittest

from .base import ConnectionsTestCase, connection_payload, zindex


class TestConnectionCreate(ConnectionsTestCase):

    def test_create_connection_returns_201_with_fields(self):
        conn = self.make_connection(self.obj_a["id"], self.obj_b["id"],
                                    label="связано", color="#00ff00", zIndex=3)
        self.assertIsInstance(conn["id"], int)
        self.assertEqual(conn["sourceId"], self.obj_a["id"])
        self.assertEqual(conn["targetId"], self.obj_b["id"])
        self.assertEqual(conn["label"], "связано")
        self.assertEqual(conn["color"], "#00ff00")
        self.assertEqual(zindex(conn), 3)

    def test_connection_without_optional_fields(self):
        conn = self.make_connection(self.obj_a["id"], self.obj_b["id"])
        self.assertIsNone(conn.get("label"))
        self.assertIsNone(conn.get("color"))

    def test_blank_label_and_color_become_null(self):
        conn = self.make_connection(self.obj_a["id"], self.obj_b["id"],
                                    label="   ", color="  ")
        self.assertIsNone(conn.get("label"))
        self.assertIsNone(conn.get("color"))

    def test_label_is_trimmed(self):
        conn = self.make_connection(self.obj_a["id"], self.obj_b["id"], label="  текст  ")
        self.assertEqual(conn["label"], "текст")


class TestConnectionValidation(ConnectionsTestCase):

    def test_self_connection_rejected_with_400(self):
        err = self.assertApiError(400, self.client.create_connection,
                                  connection_payload(self.obj_a["id"], self.obj_a["id"]))
        self.assertIn("сам с собой", err.body.get("message", ""))

    def test_duplicate_pair_rejected_with_400(self):
        self.make_connection(self.obj_a["id"], self.obj_b["id"])
        self.assertApiError(400, self.client.create_connection,
                            connection_payload(self.obj_a["id"], self.obj_b["id"]))

    def test_duplicate_pair_rejected_in_reverse_direction(self):
        """Связь B→A считается дубликатом A→B."""
        self.make_connection(self.obj_a["id"], self.obj_b["id"])
        self.assertApiError(400, self.client.create_connection,
                            connection_payload(self.obj_b["id"], self.obj_a["id"]))

    def test_missing_source_id_rejected_with_400(self):
        self.assertApiError(400, self.client.create_connection,
                            {"targetId": self.obj_b["id"]})

    def test_missing_target_id_rejected_with_400(self):
        self.assertApiError(400, self.client.create_connection,
                            {"sourceId": self.obj_a["id"]})

    def test_nonexistent_source_returns_404(self):
        self.assertApiError(404, self.client.create_connection,
                            connection_payload(999999999, self.obj_b["id"]))

    def test_nonexistent_target_returns_404(self):
        self.assertApiError(404, self.client.create_connection,
                            connection_payload(self.obj_a["id"], 999999999))


class TestConnectionReadUpdateDelete(ConnectionsTestCase):

    def test_list_and_get_connection(self):
        conn = self.make_connection(self.obj_a["id"], self.obj_b["id"], label="L")
        listed = {c["id"]: c for c in self.client.list_connections()}
        self.assertIn(conn["id"], listed)
        fetched = self.client.get_connection(conn["id"])
        self.assertEqual(fetched["label"], "L")

    def test_get_missing_connection_returns_404(self):
        self.assertApiError(404, self.client.get_connection, 999999999)

    def test_update_connection_changes_fields(self):
        conn = self.make_connection(self.obj_a["id"], self.obj_b["id"])
        c = self.make_object(title="Узел C")
        updated = self.client.update_connection(
            conn["id"], connection_payload(self.obj_a["id"], c["id"],
                                            label="новая", color="#123456"))
        self.assertEqual(updated["targetId"], c["id"])
        self.assertEqual(updated["label"], "новая")
        self.assertEqual(updated["color"], "#123456")

    def test_update_connection_can_keep_same_pair(self):
        """При обновлении та же пара не считается дубликатом самой себя."""
        conn = self.make_connection(self.obj_a["id"], self.obj_b["id"])
        updated = self.client.update_connection(
            conn["id"], connection_payload(self.obj_a["id"], self.obj_b["id"], label="ok"))
        self.assertEqual(updated["label"], "ok")

    def test_update_to_existing_pair_rejected(self):
        conn1 = self.make_connection(self.obj_a["id"], self.obj_b["id"])
        c = self.make_object(title="Узел C")
        conn2 = self.make_connection(c["id"], self.obj_b["id"])
        # conn2 меняем на пару A→B, которая уже занята conn1
        self.assertApiError(400, self.client.update_connection,
                            conn2["id"], connection_payload(self.obj_a["id"], self.obj_b["id"]))
        # conn1 остаётся валидной
        self.assertEqual(self.client.get_connection(conn1["id"])["sourceId"], self.obj_a["id"])

    def test_update_connection_self_rejected(self):
        conn = self.make_connection(self.obj_a["id"], self.obj_b["id"])
        self.assertApiError(400, self.client.update_connection,
                            conn["id"], connection_payload(self.obj_a["id"], self.obj_a["id"]))

    def test_update_missing_connection_returns_404(self):
        self.assertApiError(404, self.client.update_connection,
                            999999999, connection_payload(self.obj_a["id"], self.obj_b["id"]))

    def test_delete_connection(self):
        conn = self.make_connection(self.obj_a["id"], self.obj_b["id"])
        self.client.delete_connection(conn["id"])
        self._connections.remove(conn["id"])
        self.assertApiError(404, self.client.get_connection, conn["id"])

    def test_delete_missing_connection_returns_404(self):
        self.assertApiError(404, self.client.delete_connection, 999999999)


class TestConnectionCascade(ConnectionsTestCase):

    def test_delete_object_removes_its_connections(self):
        conn = self.make_connection(self.obj_a["id"], self.obj_b["id"])
        self.client.delete_object(self.obj_a["id"])
        self._objects.remove(self.obj_a["id"])
        self._connections.remove(conn["id"])
        remaining = {c["id"] for c in self.client.list_connections()}
        self.assertNotIn(conn["id"], remaining)

    def test_delete_object_removes_incoming_connections_too(self):
        conn = self.make_connection(self.obj_a["id"], self.obj_b["id"])
        self.client.delete_object(self.obj_b["id"])
        self._objects.remove(self.obj_b["id"])
        self._connections.remove(conn["id"])
        remaining = {c["id"] for c in self.client.list_connections()}
        self.assertNotIn(conn["id"], remaining)


if __name__ == "__main__":
    unittest.main()
