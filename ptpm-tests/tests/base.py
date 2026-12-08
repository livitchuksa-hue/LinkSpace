"""Базовый класс для всех тестов Linkspace API.

Каждый тест независим: созданные сущности регистрируются в self._created
и удаляются в tearDown. Если backend недоступен — весь модуль пропускается.
"""

import copy
import os
import unittest

from linkspace_api import ApiError, LinkspaceClient

BASE_URL = os.environ.get("LINKSPACE_API_URL", "http://127.0.0.1:8080/api")


def object_payload(**overrides):
    """Валидный payload NOTE-объекта с возможностью переопределения полей."""
    payload = {
        "title": "Тестовый объект",
        "type": "NOTE",
        "description": "Описание",
        "content": "Содержимое заметки",
        "x": 10.0,
        "y": 20.0,
    }
    payload.update(overrides)
    return payload


def connection_payload(source_id, target_id, **overrides):
    payload = {"sourceId": source_id, "targetId": target_id}
    payload.update(overrides)
    return payload


def region_payload(**overrides):
    payload = {
        "name": "Тестовая область",
        "color": "#3366ff",
        "coordinates": '[{"x":0,"y":0},{"x":100,"y":0},{"x":100,"y":100}]',
        "shape": "polygon",
    }
    payload.update(overrides)
    return payload


class LinkspaceTestCase(unittest.TestCase):
    """setUpClass проверяет доступность backend один раз на класс."""

    _client = None
    _backend_checked = False

    @classmethod
    def setUpClass(cls):
        if cls._client is None:
            cls._client = LinkspaceClient(BASE_URL)
        if not cls._backend_checked:
            try:
                cls._client.list_objects()
            except Exception as exc:  # noqa: BLE001
                raise unittest.SkipTest(f"Backend недоступен ({BASE_URL}): {exc}")
            cls._backend_checked = True

    @property
    def client(self):
        return self._client

    def setUp(self):
        self._objects = []
        self._connections = []
        self._regions = []
        self._settings = []

    # ---------- helpers ----------

    def make_object(self, **overrides):
        obj = self.client.create_object(object_payload(**overrides))
        self._objects.append(obj["id"])
        return obj

    def make_objects(self, count, **overrides):
        return [self.make_object(title=f"Объект {i}", **overrides) for i in range(count)]

    def make_connection(self, source_id, target_id, **overrides):
        conn = self.client.create_connection(connection_payload(source_id, target_id, **overrides))
        self._connections.append(conn["id"])
        return conn

    def make_region(self, **overrides):
        region = self.client.create_region(region_payload(**overrides))
        self._regions.append(region["id"])
        return region

    def assertApiError(self, status, callable_, *args, **kwargs):
        """Проверяет, что вызов завершится ApiError с заданным HTTP-статусом."""
        with self.assertRaises(ApiError) as ctx:
            callable_(*args, **kwargs)
        self.assertEqual(ctx.exception.status_code, status,
                         f"Ожидался HTTP {status}, получен {ctx.exception.status_code}: {ctx.exception.body}")
        return ctx.exception

    # ---------- cleanup ----------

    def tearDown(self):
        for conn_id in self._connections:
            try:
                self.client.delete_connection(conn_id)
            except ApiError:
                pass
        for obj_id in self._objects:
            try:
                self.client.delete_object(obj_id)
            except ApiError:
                pass
        for region_id in self._regions:
            try:
                self.client.delete_region(region_id)
            except ApiError:
                pass
        for key in self._settings:
            try:
                self.client.delete_setting(key)
            except ApiError:
                pass


class ObjectsTestCase(LinkspaceTestCase):
    pass


class ConnectionsTestCase(LinkspaceTestCase):
    """Связи требуют двух объектов-источника и цели."""

    def setUp(self):
        super().setUp()
        self.obj_a = self.make_object(title="Узел A", x=0.0, y=0.0)
        self.obj_b = self.make_object(title="Узел B", x=100.0, y=100.0)


class RegionsTestCase(LinkspaceTestCase):
    pass


class SettingsTestCase(LinkspaceTestCase):
    pass


def zindex(entity):
    """z-index в ответах API сериализуется как 'zindex' (Jackson mangling
    getZIndex -> 'zindex'), в запросах принимается 'zIndex'."""
    return entity.get("zindex", entity.get("zIndex"))


def deep_copy(payload):
    return copy.deepcopy(payload)
