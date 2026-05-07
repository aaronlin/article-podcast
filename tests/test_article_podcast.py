from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from io import StringIO
from pathlib import Path
from unittest.mock import patch


APP_ROOT = Path(__file__).resolve().parents[1]
SRC_ROOT = APP_ROOT / "src"
sys.path.insert(0, str(SRC_ROOT))

import app_config
import run
import translator


class ArticlePodcastTests(unittest.TestCase):
    def test_extract_text_from_html_skips_scripts_and_preserves_blocks(self):
        source = """
        <html>
          <head><title>Ignored</title></head>
          <body>
            <h1>First headline</h1>
            <script>alert("no")</script>
            <p>First paragraph.</p>
            <p>Second paragraph.</p>
          </body>
        </html>
        """

        text = translator._extract_text_from_html(source)

        self.assertIn("First headline", text)
        self.assertIn("First paragraph.", text)
        self.assertIn("Second paragraph.", text)
        self.assertNotIn("alert", text)
        self.assertEqual(translator._split_paragraphs(text), ["First headline", "First paragraph.", "Second paragraph."])

    def test_slugify_and_first_line(self):
        self.assertEqual(run._first_line("\n  A useful title\nbody"), "A useful title")
        self.assertEqual(run._slugify("A Useful Title: With Punctuation!"), "a-useful-title-with-punctuation")
        self.assertEqual(run._slugify("!!!"), "article")

    def test_parse_json_object_handles_surrounding_text(self):
        payload = translator._parse_json_object('prefix {"translations":["一","二"]} suffix')

        self.assertEqual(payload, {"translations": ["一", "二"]})

    def test_config_merges_local_settings_and_resolves_from_app_root(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            app_root = Path(tmpdir)
            (app_root / "config").mkdir()
            (app_root / "config" / "settings.yaml").write_text(
                "translation:\n"
                "  target_language: zh-TW\n"
                "podcast:\n"
                "  tts_voice: test-voice\n",
                encoding="utf-8",
            )
            (app_root / "config" / "settings.local.yaml").write_text(
                "translation:\n"
                "  output_dir: data/articles\n"
                "podcast:\n"
                "  output_dir: /tmp/podcasts\n",
                encoding="utf-8",
            )

            with patch.object(app_config, "APP_ROOT", app_root):
                settings = app_config.load_settings()
                resolved = app_config.resolve_app_path(settings["translation"]["output_dir"])

        self.assertEqual(settings["translation"]["target_language"], "zh-TW")
        self.assertEqual(settings["podcast"]["tts_voice"], "test-voice")
        self.assertEqual(settings["podcast"]["output_dir"], "/tmp/podcasts")
        self.assertEqual(resolved, app_root / "data" / "articles")

    def test_legacy_local_icloud_dir_maps_to_output_dir(self):
        settings = app_config._normalize_settings({"podcast": {"icloud_dir": "/tmp/legacy-podcasts"}})

        self.assertEqual(settings["podcast"]["output_dir"], "/tmp/legacy-podcasts")
        self.assertNotIn("icloud_dir", settings["podcast"])

    def test_translate_article_uses_mocked_openai_client(self):
        class FakeResponses:
            def create(self, **kwargs):
                user_payload = json.loads(kwargs["input"][1]["content"])
                translations = [f"譯文：{segment}" for segment in user_payload["segments"]]
                return type("Response", (), {"output_text": json.dumps({"translations": translations}, ensure_ascii=False)})()

        class FakeClient:
            responses = FakeResponses()

        with patch.dict(os.environ, {"OPENAI_API_KEY": "test-key"}, clear=False):
            with patch.object(translator, "_build_openai_client", return_value=FakeClient()):
                translated = translator.translate_article("One.\n\nTwo.", model="test-model")

        self.assertEqual(translated, "譯文：One.\n\n譯文：Two.")

    def test_main_translation_flow_writes_local_outputs(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            app_root = Path(tmpdir)
            settings = {
                "openai": {"model": "test-model"},
                "translation": {"target_language": "zh-TW", "output_dir": "data/articles"},
                "podcast": {"output_dir": "audio"},
            }

            with patch.object(app_config, "APP_ROOT", app_root):
                with patch.object(run, "load_settings", return_value=settings):
                    with patch.object(run, "translate_article", return_value="譯文內容"):
                        with patch.dict(os.environ, {"OPENAI_API_KEY": "test-key"}, clear=False):
                            with patch.object(sys, "argv", ["run.py", "--title", "Sample Article"]):
                                with patch.object(sys, "stdin", StringIO("Original content")):
                                    exit_code = run.main()

            output_dir = app_root / "data" / "articles"
            markdown_files = list(output_dir.glob("*-sample-article.md"))
            metadata_files = list(output_dir.glob("*-sample-article.json"))
            markdown_content = markdown_files[0].read_text(encoding="utf-8") if markdown_files else ""

        self.assertEqual(exit_code, 0)
        self.assertEqual(len(markdown_files), 1)
        self.assertEqual(len(metadata_files), 1)
        self.assertIn("譯文內容", markdown_content)


if __name__ == "__main__":
    unittest.main()
