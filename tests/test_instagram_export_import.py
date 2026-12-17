#!/usr/bin/env python3
"""test_instagram_export_import.py — the input layer (Hermes-free).

Every accepted input shape is proven here: the normalized saved_items array
(inline and file), Instagram's "Download your information" export in its
string_map_data shape, the newer label_values shape, a string_list_data
export, a plain text URL list, and the clean-error paths (missing file, an
item with no usable identity).
"""
import importlib
import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

PLUGIN_PKG = "magpie_under_test"


def _load_plugin(pkg=PLUGIN_PKG):
    if pkg in sys.modules:
        return sys.modules[pkg]
    spec = importlib.util.spec_from_file_location(
        pkg, REPO_ROOT / "__init__.py",
        submodule_search_locations=[str(REPO_ROOT)])
    module = importlib.util.module_from_spec(spec)
    module.__path__ = [str(REPO_ROOT)]
    sys.modules[pkg] = module
    spec.loader.exec_module(module)
    return module


class ExportImportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plugin = _load_plugin()
        cls.ei = importlib.import_module(PLUGIN_PKG + ".export_import")

    def test_inline_items_normalize(self):
        items = self.ei.load(items=[{"id": "CxAbCdEfGhI", "author": "a",
                                     "caption": "hello #tag"}])
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["kind"], "saved")
        self.assertEqual(items[0]["url"],
                         "https://www.instagram.com/p/CxAbCdEfGhI/")

    def test_inline_url_only_derives_the_shortcode(self):
        items = self.ei.load(items=[{"url":
                 "https://www.instagram.com/reel/AbC123xyz/"}])
        self.assertEqual(items[0]["id"], "AbC123xyz")

    def test_inline_missing_identity_is_invalid(self):
        with self.assertRaises(self.ei.ImportValidationError):
            self.ei.load(items=[{"caption": "no id no url"}])

    def test_text_alias_for_caption(self):
        items = self.ei.load(items=[{"id": "x1", "text": "caption body"}])
        self.assertEqual(items[0]["caption"], "caption body")

    def test_export_string_map_data_shape(self):
        data = {"saved_saved_media": [{
            "title": "creator_name",
            "string_map_data": {"Saved on": {
                "href": "https://www.instagram.com/reel/ABC123xyz/",
                "timestamp": 1726000000}}}]}
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "saved_posts.json"
            p.write_text(json.dumps(data), encoding="utf-8")
            items = self.ei.load(path=str(p))
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["id"], "ABC123xyz")
        self.assertEqual(items[0]["author"], "creator_name")
        self.assertEqual(items[0]["saved_at"], "1726000000")
        self.assertEqual(items[0]["url"],
                         "https://www.instagram.com/reel/ABC123xyz/")

    def test_export_label_values_shape(self):
        data = [{
            "timestamp": 1790000000,
            "media": [],
            "label_values": [
                {"label": "URL",
                 "value": "https://www.instagram.com/reel/AbCdEfGhIjk/",
                 "href": "https://www.instagram.com/reel/AbCdEfGhIjk/"},
                {"label": "Caption", "value": "Dinner at the cafe #pasta"},
                {"label": "Username", "value": "some.creator"},
            ]}]
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "saved_posts.json"
            p.write_text(json.dumps(data), encoding="utf-8")
            items = self.ei.load(path=str(p))
        self.assertEqual(items[0]["id"], "AbCdEfGhIjk")
        self.assertEqual(items[0]["author"], "some.creator")
        self.assertEqual(items[0]["caption"], "Dinner at the cafe #pasta")
        self.assertEqual(items[0]["saved_at"], "1790000000")

    def test_export_string_list_data_shape(self):
        data = {"saved_saved_media": [{
            "title": "someone",
            "string_list_data": [{
                "href": "https://www.instagram.com/p/XyZ98765432/",
                "value": "someone",
                "timestamp": 1718409600}]}]}
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "saved_posts.json"
            p.write_text(json.dumps(data), encoding="utf-8")
            items = self.ei.load(path=str(p))
        self.assertEqual(items[0]["id"], "XyZ98765432")
        self.assertEqual(items[0]["author"], "someone")

    def test_text_url_list(self):
        text = ("https://www.instagram.com/p/C0000000001/\n"
                "https://www.instagram.com/reel/C0000000002/\n")
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "list.txt"
            p.write_text(text, encoding="utf-8")
            items = self.ei.load(path=str(p))
        self.assertEqual([i["id"] for i in items],
                         ["C0000000001", "C0000000002"])

    def test_missing_file(self):
        with self.assertRaises(self.ei.ImportValidationError) as cm:
            self.ei.load(path="/nonexistent/nope.json")
        self.assertIn("not found", str(cm.exception))

    def test_empty_input_is_invalid(self):
        with self.assertRaises(self.ei.ImportValidationError):
            self.ei.load()

    def test_export_without_links_is_invalid(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "saved_posts.json"
            p.write_text(json.dumps({"saved_saved_media": [{"title": "x"}]}),
                         encoding="utf-8")
            with self.assertRaises(self.ei.ImportValidationError):
                self.ei.load(path=str(p))


class MapperTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plugin = _load_plugin()
        sys.path.insert(0, str(REPO_ROOT / "scripts"))
        cls.mapper = importlib.import_module("map_items_to_repos")

    def test_map_item_shape(self):
        mapped = self.mapper.map_item({
            "id": "C0000000001",
            "url": "https://www.instagram.com/p/C0000000001/",
            "author": "someone", "caption": "A nice caption #tag",
            "saved_at": "2026-11-01T09:00:00Z", "kind": "saved"})
        self.assertEqual(mapped["_saved_id"], "C0000000001")
        self.assertEqual(mapped["id"], "instagram:C0000000001")
        self.assertEqual(mapped["owner"]["login"], "someone")
        self.assertEqual(mapped["topics"], ["tag"])
        self.assertIn("A nice caption", mapped["description"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
