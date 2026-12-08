"""Тонкий REST-клиент Linkspace backend для автотестов.

Инкапсулирует все вызовы API (аналог Page Object: тесты не работают
с requests напрямую, только через методы этого класса).
"""

import requests


class ApiError(Exception):
    """Ошибка API: HTTP-статус >= 400 и распарсенное тело ответа."""

    def __init__(self, status_code, body):
        self.status_code = status_code
        self.body = body if isinstance(body, dict) else {}
        message = self.body.get("message") or str(body)[:200]
        super().__init__(f"HTTP {status_code}: {message}")


class LinkspaceClient:
    def __init__(self, base_url="http://127.0.0.1:8080/api", timeout=10):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({"Content-Type": "application/json"})

    # ---------- низкоуровневый запрос ----------

    def request(self, method, path, json=None, expected=None):
        """Выполняет запрос. При expected=None возвращает requests.Response;
        иначе проверяет статус и возвращает распарсенный JSON."""
        url = f"{self.base_url}{path}"
        response = self.session.request(method, url, json=json, timeout=self.timeout)
        if expected is None:
            return response
        if response.status_code != expected:
            raise AssertionError(
                f"{method} {path}: ожидался статус {expected}, "
                f"получен {response.status_code}: {response.text[:300]}"
            )
        if response.status_code == 204 or not response.content:
            return None
        return response.json()

    def _call(self, method, path, payload=None):
        """Запрос с автоматическим разбором ошибок в ApiError."""
        url = f"{self.base_url}{path}"
        response = self.session.request(method, url, json=payload, timeout=self.timeout)
        if response.status_code >= 400:
            try:
                body = response.json()
            except ValueError:
                body = {"raw": response.text[:300]}
            raise ApiError(response.status_code, body)
        if response.status_code == 204 or not response.content:
            return None
        return response.json()

    # ---------- /api/objects ----------

    def list_objects(self):
        return self._call("GET", "/objects")

    def get_object(self, object_id):
        return self._call("GET", f"/objects/{object_id}")

    def create_object(self, payload):
        return self._call("POST", "/objects", payload)

    def update_object(self, object_id, payload):
        return self._call("PUT", f"/objects/{object_id}", payload)

    def update_position(self, object_id, x, y):
        return self._call("PUT", f"/objects/{object_id}/position", {"x": x, "y": y})

    def mark_opened(self, object_id):
        return self._call("POST", f"/objects/{object_id}/open")

    def delete_object(self, object_id):
        return self._call("DELETE", f"/objects/{object_id}")

    # ---------- /api/connections ----------

    def list_connections(self):
        return self._call("GET", "/connections")

    def get_connection(self, connection_id):
        return self._call("GET", f"/connections/{connection_id}")

    def create_connection(self, payload):
        return self._call("POST", "/connections", payload)

    def update_connection(self, connection_id, payload):
        return self._call("PUT", f"/connections/{connection_id}", payload)

    def delete_connection(self, connection_id):
        return self._call("DELETE", f"/connections/{connection_id}")

    # ---------- /api/regions ----------

    def list_regions(self):
        return self._call("GET", "/regions")

    def get_region(self, region_id):
        return self._call("GET", f"/regions/{region_id}")

    def create_region(self, payload):
        return self._call("POST", "/regions", payload)

    def update_region(self, region_id, payload):
        return self._call("PUT", f"/regions/{region_id}", payload)

    def delete_region(self, region_id):
        return self._call("DELETE", f"/regions/{region_id}")

    # ---------- /api/settings ----------

    def get_settings(self):
        return self._call("GET", "/settings")

    def get_setting(self, key):
        return self._call("GET", f"/settings/{key}")

    def upsert_setting(self, key, value):
        return self._call("PUT", f"/settings/{key}", {"value": value})

    def delete_setting(self, key):
        return self._call("DELETE", f"/settings/{key}")
