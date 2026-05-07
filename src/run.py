#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

import app_config
from app_config import SetupError, load_dotenv, load_settings, resolve_app_path
from translator import translate_article
from tts import generate_mp3


def main() -> int:
    load_dotenv()
    parser = argparse.ArgumentParser(
        description="Translate an article to Traditional Chinese and optionally generate a podcast MP3."
    )
    parser.add_argument("--translate", action="store_true", default=True, help="Read from stdin and translate (default).")
    parser.add_argument("--podcast", action="store_true", help="Also generate an MP3 and save to the configured audio directory.")
    parser.add_argument("--title", default="", help="Article title (used for file naming).")
    parser.add_argument("--source", default="", help="Source publication (e.g. 'Example Magazine').")
    args = parser.parse_args()

    try:
        settings = load_settings()
    except Exception as exc:
        print(f"Config error: {exc}", file=sys.stderr)
        return 2

    api_key = __import__("os").environ.get("OPENAI_API_KEY", "")
    if not api_key:
        print("Error: OPENAI_API_KEY is not set. Add it to .env.local or export it in your shell.", file=sys.stderr)
        return 2

    print("Paste your article below. Press Ctrl+D (or Ctrl+Z on Windows) when done.\n", file=sys.stderr)
    try:
        raw_text = sys.stdin.read()
    except KeyboardInterrupt:
        print("\nAborted.", file=sys.stderr)
        return 1

    if not raw_text.strip():
        print("Error: No input received.", file=sys.stderr)
        return 1

    model = settings.get("openai", {}).get("model", "gpt-4.1-mini")
    language = settings.get("translation", {}).get("target_language", "zh-TW")
    output_dir = resolve_app_path(settings.get("translation", {}).get("output_dir", "data/articles"))
    output_dir.mkdir(parents=True, exist_ok=True)

    title = args.title.strip() or _first_line(raw_text)
    slug = _slugify(title)
    today = date.today().isoformat()
    stem = f"{today}-{slug}"

    print(f"Translating to {language}...", file=sys.stderr)
    try:
        translated = translate_article(raw_text, model=model, language=language)
    except SetupError as exc:
        print(f"Setup error: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"Translation failed: {exc}", file=sys.stderr)
        return 1

    md_path = output_dir / f"{stem}.md"
    header_lines = [f"# {title}"]
    if args.source:
        header_lines.append(f"*來源：{args.source}*")
    header_lines.append("")
    md_content = "\n".join(header_lines) + translated
    md_path.write_text(md_content, encoding="utf-8")
    print(f"Saved translation: {md_path}", file=sys.stderr)

    meta = {"title": title, "source": args.source, "date": today, "language": language}
    json_path = output_dir / f"{stem}.json"
    json_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    if args.podcast:
        voice = settings.get("podcast", {}).get("tts_voice", "zh-TW-HsiaoChenNeural")
        audio_raw = settings.get("podcast", {}).get("output_dir", "~/Library/Mobile Documents/com~apple~CloudDocs/Podcasts")
        audio_dir = resolve_app_path(Path(str(audio_raw)).expanduser())
        mp3_path = audio_dir / f"{stem}.mp3"
        print(f"Generating MP3 with voice {voice}...", file=sys.stderr)
        try:
            generate_mp3(translated, mp3_path, voice=voice)
            print(f"Saved podcast: {mp3_path}", file=sys.stderr)
        except SetupError as exc:
            print(f"TTS setup error: {exc}", file=sys.stderr)
            return 2
        except Exception as exc:
            print(f"TTS failed: {exc}", file=sys.stderr)
            return 1

    print("Done.", file=sys.stderr)
    return 0


def _first_line(text: str) -> str:
    for line in text.splitlines():
        stripped = line.strip()
        if stripped:
            return stripped[:60]
    return "article"


def _slugify(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_]+", "-", text)
    text = text.strip("-")
    return text[:50] or "article"


if __name__ == "__main__":
    sys.exit(main())
