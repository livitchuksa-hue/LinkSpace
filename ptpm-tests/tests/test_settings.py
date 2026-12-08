"""Тесты key-value настроек воркспейса (/api/settings)."""

import json
import unittest

from .base import SettingsTestCase


class TestSettingsGetAll(SettingsTestCase):

    def test_get_all_returns_dict_of_strings(self):
        settings = self.client.get_settings()
        self.assertIsInstance(settings, dict)
        for key, value in settings.items():
            self.assertIsInstance(key, str)
            self.assertIsInstance(value, str)


class TestSettingsUpsert(SettingsTestCase):

    def setUp(self):
        super().setUp()
        self.key = "ptpm.test.key"
        self._settings.append(self.key)

    def test_upsert_creates_setting_and_returns_it(self):
        result = self.client.upsert_setting(self.key, "hello")
        self.assertEqual(result["key"], self.key)
        self.assertEqual(result["value"], "hello")
        self.assertEqual(self.client.get_setting(self.key)["value"], "hello")

    def test_upsert_overwrites_existing_value(self):
        self.client.upsert_setting(self.key, "v1")
        self.client.upsert_setting(self.key, "v2")
        self.assertEqual(self.client.get_setting(self.key)["value"], "v2")
        self.assertEqual(self.client.get_settings()[self.key], "v2")

    def test_setting_persists_across_requests(self):
        """Имитация перезапуска: значение хранится в SQLite и читается снова."""
        payload = json.dumps({"x": 1, "y": 2, "scale": 1.5})
        self.client.upsert_setting("ptpm.view", payload)
        self._settings.append("ptpm.view")
        fetched = self.client.get_settings()["ptpm.view"]
        self.assertEqual(json.loads(fetched), {"x": 1, "y": 2, "scale": 1.5})

    def test_value_is_required_not_blank(self):
        response = self.client.request("PUT", f"/settings/{self.key}", {"value": "   "})
        self.assertEqual(response.status_code, 400)

    def test_missing_value_field_rejected(self):
        response = self.client.request("PUT", f"/settings/{self.key}", {})
        self.assertEqual(response.status_code, 400)

    def test_empty_string_value_rejected(self):
        response = self.client.request("PUT", f"/settings/{self.key}", {"value": ""})
        self.assertEqual(response.status_code, 400)

    def test_unicode_value_supported(self):
        self.client.upsert_setting(self.key, "Значение на русском ✓")
        self.assertEqual(self.client.get_setting(self.key)["value"],
                         "Значение на русском ✓")


class TestSettingsGetByKey(SettingsTestCase):

    def test_get_missing_key_returns_empty_value(self):
        result = self.client.get_setting("ptpm.no.such.key")
        self.assertEqual(result["key"], "ptpm.no.such.key")
        self.assertEqual(result["value"], "")

    def test_get_by_key_after_upsert(self):
        key = "ptpm.read.key"
        self._settings.append(key)
        self.client.upsert_setting(key, "data")
        result = self.client.get_setting(key)
        self.assertEqual(result, {"key": key, "value": "data"})


class TestSettingsDelete(SettingsTestCase):

    def test_delete_existing_key(self):
        key = "ptpm.delete.key"
        self._settings.append(key)
        self.client.upsert_setting(key, "temp")
        response = self.client.request("DELETE", f"/settings/{key}", expected=204)
        self.assertIsNone(response)
        self.assertEqual(self.client.get_setting(key)["value"], "")
        self.assertNotIn(key, self.client.get_settings())

    def test_delete_missing_key_is_idempotent(self):
        response = self.client.request("DELETE", "/settings/ptpm.absent.key", expected=204)
        self.assertIsNone(response)


if __name__ == "__main__":
    unittest.main()
