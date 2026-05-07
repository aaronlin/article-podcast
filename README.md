# Article Podcast

A small CLI that translates pasted article text into Traditional Chinese and can optionally turn the translated text into an MP3.

It is designed for personal reading/listening workflows: you paste text from an article you have access to, the app saves a translated Markdown copy locally, and `--podcast` can generate an audio file with `edge-tts`.

## Features

- Reads plain text or simple HTML from stdin
- Translates article paragraphs with OpenAI
- Saves translated Markdown plus JSON metadata
- Optionally creates an MP3 with Microsoft Edge neural TTS
- Keeps secrets and generated artifacts local

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env.local
cp config/settings.local.example.yaml config/settings.local.yaml
```

Edit `.env.local`:

```text
OPENAI_API_KEY=your_api_key_here
```

## Usage

Translate text pasted into stdin:

```bash
python src/run.py --title "Article Title" --source "Publication Name"
```

Translate and generate an MP3:

```bash
python src/run.py --title "Article Title" --podcast
```

Then paste the article and press `Ctrl+D` on macOS/Linux, or `Ctrl+Z` then Enter on Windows.

## Configuration

Portable defaults live in tracked `config/settings.yaml`:

```yaml
openai:
  model: gpt-4.1-mini

translation:
  target_language: zh-TW

podcast:
  tts_voice: zh-TW-HsiaoChenNeural
```

Machine-specific output paths live in ignored `config/settings.local.yaml`:

```yaml
translation:
  output_dir: data/articles

podcast:
  output_dir: "~/Library/Mobile Documents/com~apple~CloudDocs/Podcasts"
```

Relative paths are resolved from this app directory. Absolute paths and `~` are supported. `settings.local.yaml` is merged over `settings.yaml`.

## Output

By default, translations are saved under:

```text
data/articles/YYYY-MM-DD-title-slug.md
data/articles/YYYY-MM-DD-title-slug.json
```

With `--podcast`, MP3 files are saved to `podcast.output_dir`.

## Privacy Notes

- `.env.local` is ignored by Git.
- `data/`, generated MP3 files, virtualenvs, and local settings are ignored by Git.
- Do not publish article text, generated translations, or generated audio unless you have the right to share that content.

## Tests

```bash
python -m unittest discover tests
```

The tests mock OpenAI responses and do not call external APIs.
