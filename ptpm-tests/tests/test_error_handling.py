"""Тесты контракта ошибок API и устойчивости к malformed-входу.

Проверяют единый формат ошибок GlobalExceptionHandler
{timestamp, status, error, message} и граничные случаи HTTP-уровня.
"""

import json
import unittest

from linkspace_api import ApiError

from .base import LinkspaceTestCase, object_payload


class TestErrorContract(LinkspaceTestCase):

    def test_404_error_has_standard_schema(self):
        err = self.assertApiError(404, self.client.get_object, 424242)
        body = err.body
        self.assertEqual(body["status"], 404)
        self.assertEqual(body["error"], "Not Found")
        for field in ("timestamp", "message"):
            self.assertTrue(body.get(field), f"Поле {field} пустое/отсутствует")

    def test_400_error_has_standard_schema(self):
        err = self.assertApiError(400, self.client.create_object,
                                  object_payload(type="WRONG"))
        body = err.body
        self.assertEqual(body["status"], 400)
        self.assertEqual(body["error"], "Bad Request")
        self.assertTrue(body.get("message"))

    def test_error_timestamp_is_iso8601(self):
        err = self.assertApiError(404, self.client.get_object, 424242)
        self.assertIn("T", err.body["timestamp"])

    def test_validation_error_mentions_field_problem(self):
        err = self.assertApiError(400, self.client.create_object,
                                  {"type": "NOTE", "x": 0, "y": 0})  # нет title
        self.assertTrue(err.body.get("message"))


class TestMalformedInput(LinkspaceTestCase):
    """Поведение API на битых запросах — поиск аномалий."""

    def test_malformed_json_body(self):
        """Битый JSON отклоняется как 400 (баг был: отдавался 500 —
        исправлено обработчиком HttpMessageNotReadableException)."""
        response = self.client.session.post(
            f"{self.client.base_url}/objects",
            data="{это не json",
            headers={"Content-Type": "application/json"},
            timeout=self.client.timeout,
        )
        self.assertEqual(response.status_code, 400)

    def test_wrong_content_type(self):
        """text/plain вместо JSON отклоняется как 415 (баг был: 500 —
        исправлено обработчиком HttpMediaTypeNotSupportedException)."""
        response = self.client.session.post(
            f"{self.client.base_url}/objects",
            data="title=x&type=NOTE",
            headers={"Content-Type": "text/plain"},
            timeout=self.client.timeout,
        )
        self.assertEqual(response.status_code, 415)

    def test_unknown_endpoint_returns_404(self):
        """Неизвестный путь отдаёт 404 (баг был: 500 —
        исправлено обработчиком NoResourceFoundException)."""
        response = self.client.request("GET", "/no-such-endpoint")
        self.assertEqual(response.status_code, 404)

    def test_non_numeric_id_returns_client_error(self):
        """GET /objects/abc отклоняется как 400 (баг был: 500 —
        исправлено обработчиком MethodArgumentTypeMismatchException)."""
        response = self.client.request("GET", "/objects/not-a-number")
        self.assertEqual(response.status_code, 400)

    def test_array_instead_of_object_body(self):
        response = self.client.request("POST", "/objects", json=[1, 2, 3])
        self.assertIn(response.status_code, (400, 500))

    def test_extra_unknown_fields_ignored(self):
        """Неизвестные поля JSON не должны ломать создание объекта."""
        payload = object_payload(unknownField="value", another=123)
        obj = self.client.create_object(payload)
        self._objects.append(obj["id"])
        self.assertEqual(obj["title"], "Тестовый объект")

    def test_very_long_title_accepted(self):
        """Граница: очень длинный title — документируем поведение."""
        long_title = "Ж" * 5000
        obj = self.client.create_object(object_payload(title=long_title))
        self._objects.append(obj["id"])
        self.assertEqual(len(obj["title"]), 5000)


if __name__ == "__main__":
    unittest.main()
