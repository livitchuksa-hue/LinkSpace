"""Тесты CRUD и валидации информационных объектов (/api/objects)."""

import json
import unittest

from linkspace_api import ApiError

from .base import ObjectsTestCase, object_payload


class TestObjectCreate(ObjectsTestCase):

    def test_create_note_returns_201_with_generated_id(self):
        obj = self.make_object()
        self.assertIsInstance(obj["id"], int)
        self.assertGreater(obj["id"], 0)

    def test_create_note_echoes_all_fields(self):
        obj = self.make_object(title="Моя заметка", description="Описание",
                               content="Текст", x=-5.5, y=42.25,
                               color="#ff0000", width=300.0, height=200.0)
        self.assertEqual(obj["title"], "Моя заметка")
        self.assertEqual(obj["type"], "NOTE")
        self.assertEqual(obj["description"], "Описание")
        self.assertEqual(obj["content"], "Текст")
        self.assertEqual(obj["x"], -5.5)
        self.assertEqual(obj["y"], 42.25)
        self.assertEqual(obj["color"], "#ff0000")
        self.assertEqual(obj["width"], 300.0)
        self.assertEqual(obj["height"], 200.0)

    def test_create_all_four_object_types(self):
        cases = {
            "NOTE": {},
            "FILE": {"path": "D:\\files\\doc.txt"},
            "FOLDER": {"path": "D:\\files"},
            "LINK": {"url": "https://example.com"},
        }
        for obj_type, extra in cases.items():
            with self.subTest(type=obj_type):
                payload = object_payload(title=f"Тип {obj_type}", type=obj_type, **extra)
                obj = self.client.create_object(payload)
                self._objects.append(obj["id"])
                self.assertEqual(obj["type"], obj_type)

    def test_type_is_normalized_to_uppercase(self):
        obj = self.make_object(type="note")
        self.assertEqual(obj["type"], "NOTE")

    def test_type_is_normalized_with_whitespace(self):
        obj = self.make_object(type="  File  ", path="D:\\a.txt")
        self.assertEqual(obj["type"], "FILE")

    def test_missing_title_rejected_with_400(self):
        payload = object_payload()
        del payload["title"]
        err = self.assertApiError(400, self.client.create_object, payload)
        self.assertIn("message", err.body)

    def test_blank_title_rejected_with_400(self):
        self.assertApiError(400, self.client.create_object, object_payload(title="   "))

    def test_missing_type_rejected_with_400(self):
        payload = object_payload()
        del payload["type"]
        self.assertApiError(400, self.client.create_object, payload)

    def test_unsupported_type_rejected_with_400(self):
        err = self.assertApiError(400, self.client.create_object,
                                  object_payload(type="VIDEO"))
        self.assertIn("Unsupported object type", err.body.get("message", ""))

    def test_file_without_path_rejected_with_400(self):
        self.assertApiError(400, self.client.create_object,
                            object_payload(type="FILE"))

    def test_folder_without_path_rejected_with_400(self):
        self.assertApiError(400, self.client.create_object,
                            object_payload(type="FOLDER", path="   "))

    def test_link_requires_http_url(self):
        for bad_url in ["ftp://example.com", "example.com", "javascript:alert(1)", ""]:
            with self.subTest(url=bad_url):
                self.assertApiError(400, self.client.create_object,
                                    object_payload(type="LINK", url=bad_url))

    def test_link_accepts_http_and_https(self):
        for url in ["http://example.com", "https://example.com/page?q=1"]:
            with self.subTest(url=url):
                obj = self.client.create_object(object_payload(type="LINK", url=url))
                self._objects.append(obj["id"])
                self.assertEqual(obj["url"], url)

    def test_blank_optional_strings_become_null(self):
        obj = self.make_object(description="   ", content="")
        self.assertIsNone(obj.get("description"))
        self.assertIsNone(obj.get("content"))

    def test_title_is_trimmed(self):
        obj = self.make_object(title="   Заголовок   ")
        self.assertEqual(obj["title"], "Заголовок")

    def test_default_position_is_zero_when_omitted(self):
        payload = object_payload()
        del payload["x"]
        del payload["y"]
        obj = self.client.create_object(payload)
        self._objects.append(obj["id"])
        self.assertEqual(obj["x"], 0.0)
        self.assertEqual(obj["y"], 0.0)

    def test_explicit_null_coordinates_rejected_with_400(self):
        payload = object_payload(x=None, y=None)
        self.assertApiError(400, self.client.create_object, payload)

    def test_tags_and_preview_stored_as_json_strings(self):
        tags = json.dumps([{"name": "важное", "color": "#ff0000"}])
        preview = json.dumps({"title": "Example", "image": "https://x/y.png"})
        obj = self.make_object(tags=tags, preview=preview)
        self.assertEqual(json.loads(obj.get("tags") or "null"), [{"name": "важное", "color": "#ff0000"}])
        self.assertEqual(json.loads(obj.get("preview") or "null")["title"], "Example")

    def test_file_metadata_fields_stored(self):
        obj = self.make_object(type="FILE", path="D:\\f.bin",
                               disk="D", fileSize=12345,
                               fileCreatedAt="2024-01-01T10:00:00Z",
                               fileModifiedAt="2024-02-02T11:00:00Z")
        self.assertEqual(obj["disk"], "D")
        self.assertEqual(obj["fileSize"], 12345)
        self.assertIsNotNone(obj["fileCreatedAt"])
        self.assertIsNotNone(obj["fileModifiedAt"])

    def test_server_timestamps_are_set(self):
        obj = self.make_object()
        self.assertIsNotNone(obj["createdAt"])
        self.assertIsNotNone(obj["updatedAt"])
        self.assertIsNone(obj["lastOpenedAt"])

    def test_create_with_malformed_json_date_returns_error(self):
        """Невалидная дата в JSON отклоняется как 400 (баг был: 500 —
        ошибка десериализации Instant теперь обрабатывается как 4xx)."""
        response = self.client.request(
            "POST", "/objects",
            json=object_payload(fileCreatedAt="не-дата"),
        )
        self.assertEqual(response.status_code, 400)


class TestObjectRead(ObjectsTestCase):

    def test_list_objects_contains_created(self):
        before = {o["id"] for o in self.client.list_objects()}
        obj = self.make_object(title="Уникальный заголовок XYZ")
        after = {o["id"]: o for o in self.client.list_objects()}
        self.assertIn(obj["id"], after)
        self.assertNotIn(obj["id"], before - {obj["id"]})
        self.assertEqual(after[obj["id"]]["title"], "Уникальный заголовок XYZ")

    def test_get_object_by_id(self):
        obj = self.make_object()
        fetched = self.client.get_object(obj["id"])
        self.assertEqual(fetched["id"], obj["id"])
        self.assertEqual(fetched["title"], obj["title"])

    def test_get_missing_object_returns_404_with_error_schema(self):
        err = self.assertApiError(404, self.client.get_object, 999999999)
        for field in ("timestamp", "status", "error", "message"):
            self.assertIn(field, err.body)
        self.assertEqual(err.body["status"], 404)


class TestObjectUpdate(ObjectsTestCase):

    def _full_payload(self, obj, **overrides):
        payload = {
            "title": obj["title"], "type": obj["type"],
            "description": obj["description"], "content": obj["content"],
            "path": obj["path"], "url": obj["url"], "x": obj["x"], "y": obj["y"],
        }
        payload.update(overrides)
        return payload

    def test_update_changes_fields(self):
        obj = self.make_object()
        updated = self.client.update_object(
            obj["id"], self._full_payload(obj, title="Новое имя", description="Новое описание"))
        self.assertEqual(updated["title"], "Новое имя")
        self.assertEqual(updated["description"], "Новое описание")
        self.assertEqual(self.client.get_object(obj["id"])["title"], "Новое имя")

    def test_update_type_to_file_requires_path(self):
        obj = self.make_object()
        self.assertApiError(400, self.client.update_object,
                            obj["id"], self._full_payload(obj, type="FILE"))

    def test_update_missing_object_returns_404(self):
        self.assertApiError(404, self.client.update_object,
                            999999999, object_payload())

    def test_update_does_not_clear_last_opened_at(self):
        obj = self.make_object()
        self.client.mark_opened(obj["id"])
        opened = self.client.get_object(obj["id"])
        self.assertIsNotNone(opened["lastOpenedAt"])
        updated = self.client.update_object(obj["id"], self._full_payload(obj, title="T2"))
        self.assertEqual(updated["lastOpenedAt"], opened["lastOpenedAt"])


class TestObjectPosition(ObjectsTestCase):

    def test_update_position_moves_object_only(self):
        obj = self.make_object(x=1.0, y=2.0, title="Старое")
        moved = self.client.update_position(obj["id"], -33.5, 77.25)
        self.assertEqual(moved["x"], -33.5)
        self.assertEqual(moved["y"], 77.25)
        self.assertEqual(moved["title"], "Старое")
        fetched = self.client.get_object(obj["id"])
        self.assertEqual((fetched["x"], fetched["y"]), (-33.5, 77.25))

    def test_update_position_missing_coordinates_rejected(self):
        obj = self.make_object()
        response = self.client.request("PUT",
                                       f"/objects/{obj['id']}/position", {"x": 1.0})
        self.assertEqual(response.status_code, 400)

    def test_update_position_missing_object_returns_404(self):
        self.assertApiError(404, self.client.update_position, 999999999, 0.0, 0.0)


class TestObjectOpen(ObjectsTestCase):

    def test_mark_opened_sets_timestamp(self):
        obj = self.make_object()
        self.assertIsNone(obj["lastOpenedAt"])
        opened = self.client.mark_opened(obj["id"])
        self.assertIsNotNone(opened["lastOpenedAt"])
        self.assertIsNotNone(self.client.get_object(obj["id"])["lastOpenedAt"])

    def test_mark_opened_twice_updates_timestamp(self):
        obj = self.make_object()
        first = self.client.mark_opened(obj["id"])["lastOpenedAt"]
        second = self.client.mark_opened(obj["id"])["lastOpenedAt"]
        self.assertIsNotNone(second)
        self.assertGreaterEqual(second, first)

    def test_mark_opened_missing_object_returns_404(self):
        self.assertApiError(404, self.client.mark_opened, 999999999)


class TestObjectDelete(ObjectsTestCase):

    def test_delete_object_returns_no_content_and_removes_it(self):
        obj = self.make_object()
        self.client.delete_object(obj["id"])
        self._objects.remove(obj["id"])
        self.assertApiError(404, self.client.get_object, obj["id"])

    def test_delete_missing_object_returns_404(self):
        self.assertApiError(404, self.client.delete_object, 999999999)


if __name__ == "__main__":
    unittest.main()
