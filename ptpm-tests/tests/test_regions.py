"""Тесты визуальных областей (/api/regions)."""

import unittest

from .base import RegionsTestCase, region_payload, zindex


class TestRegionCreate(RegionsTestCase):

    def test_create_region_returns_201_with_fields(self):
        region = self.make_region(name="Проект", color="#ff8800", zIndex=2)
        self.assertIsInstance(region["id"], int)
        self.assertEqual(region["name"], "Проект")
        self.assertEqual(region["color"], "#ff8800")
        self.assertEqual(region["shape"], "polygon")
        self.assertEqual(zindex(region), 2)
        self.assertIn('"x":0', region["coordinates"])

    def test_shape_defaults_to_polygon_when_omitted(self):
        payload = region_payload()
        del payload["shape"]
        region = self.client.create_region(payload)
        self._regions.append(region["id"])
        self.assertEqual(region["shape"], "polygon")

    def test_shape_is_normalized_to_lowercase(self):
        for raw, expected in [("RECTANGLE", "rectangle"), (" Ellipse ", "ellipse"),
                              ("Polygon", "polygon")]:
            with self.subTest(shape=raw):
                region = self.client.create_region(region_payload(shape=raw))
                self._regions.append(region["id"])
                self.assertEqual(region["shape"], expected)

    def test_unknown_shape_falls_back_to_polygon(self):
        region = self.client.create_region(region_payload(shape="hexagon"))
        self._regions.append(region["id"])
        self.assertEqual(region["shape"], "polygon")

    def test_blank_shape_falls_back_to_polygon(self):
        region = self.client.create_region(region_payload(shape="   "))
        self._regions.append(region["id"])
        self.assertEqual(region["shape"], "polygon")

    def test_coordinates_stored_verbatim(self):
        coords = '[{"x":1.5,"y":-2},{"x":3,"y":4}]'
        region = self.make_region(coordinates=coords)
        self.assertEqual(region["coordinates"], coords)

    def test_missing_name_rejected_with_400(self):
        payload = region_payload()
        del payload["name"]
        self.assertApiError(400, self.client.create_region, payload)

    def test_blank_name_rejected_with_400(self):
        self.assertApiError(400, self.client.create_region, region_payload(name="  "))


class TestRegionReadUpdateDelete(RegionsTestCase):

    def test_list_and_get_region(self):
        region = self.make_region(name="Найди меня")
        listed = {r["id"]: r for r in self.client.list_regions()}
        self.assertIn(region["id"], listed)
        self.assertEqual(self.client.get_region(region["id"])["name"], "Найди меня")

    def test_get_missing_region_returns_404(self):
        err = self.assertApiError(404, self.client.get_region, 999999999)
        self.assertIn("message", err.body)

    def test_update_region_changes_fields(self):
        region = self.make_region()
        updated = self.client.update_region(
            region["id"], region_payload(name="Переименовано", shape="ellipse",
                                         coordinates="[]", color="#000000"))
        self.assertEqual(updated["name"], "Переименовано")
        self.assertEqual(updated["shape"], "ellipse")
        self.assertEqual(updated["coordinates"], "[]")
        self.assertEqual(updated["color"], "#000000")

    def test_update_region_normalizes_shape(self):
        region = self.make_region(shape="polygon")
        updated = self.client.update_region(
            region["id"], region_payload(name="R", shape="RECTANGLE"))
        self.assertEqual(updated["shape"], "rectangle")

    def test_update_missing_region_returns_404(self):
        self.assertApiError(404, self.client.update_region,
                            999999999, region_payload())

    def test_update_region_blank_name_rejected(self):
        region = self.make_region()
        self.assertApiError(400, self.client.update_region,
                            region["id"], region_payload(name=""))

    def test_delete_region(self):
        region = self.make_region()
        self.client.delete_region(region["id"])
        self._regions.remove(region["id"])
        self.assertApiError(404, self.client.get_region, region["id"])

    def test_delete_missing_region_returns_404(self):
        self.assertApiError(404, self.client.delete_region, 999999999)


if __name__ == "__main__":
    unittest.main()
