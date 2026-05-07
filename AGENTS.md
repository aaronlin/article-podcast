# Agent Guidance

## Project Overview

This repository is a small Python CLI for turning pasted article text into a Traditional Chinese translation, with optional MP3 generation for personal listening workflows.

- Main entry point: `src/run.py`
- Configuration helpers: `src/app_config.py`
- Translation logic: `src/translator.py`
- Text-to-speech logic: `src/tts.py`
- Tests: `tests/test_article_podcast.py`

The CLI reads article text from stdin, translates paragraphs through the OpenAI Responses API, writes Markdown plus JSON metadata, and can generate an MP3 with `edge-tts` when `--podcast` is passed.

## Local Setup

Use a virtualenv and install dependencies from `requirements.txt`:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Secrets and machine-specific settings should stay local:

- `.env.local` stores `OPENAI_API_KEY`.
- `config/settings.local.yaml` overrides tracked defaults.
- Generated articles, metadata, and audio are local artifacts and should not be committed.

## Configuration Model

Tracked defaults live in `config/settings.yaml`. Local overrides live in ignored `config/settings.local.yaml` and are deep-merged over the defaults.

Important config keys:

- `openai.model` selects the OpenAI model.
- `translation.target_language` defaults to `zh-TW`.
- `translation.output_dir` controls Markdown and JSON output.
- `podcast.tts_voice` selects the Edge TTS voice.
- `podcast.output_dir` controls MP3 output.

Relative paths are resolved from the repository root by `app_config.resolve_app_path`. Absolute paths are respected. `~` expansion is handled in the podcast path flow.

## Development Notes

- Keep the app as a straightforward CLI unless the user explicitly asks for a larger interface.
- Preserve the current no-network unit test style by mocking OpenAI and TTS behavior.
- Avoid committing `.env.local`, `config/settings.local.yaml`, generated `data/` files, MP3s, or virtualenv content.
- Translation behavior should preserve article facts, names, numbers, dates, paragraph order, and Traditional Chinese output for Taiwan usage.
- `translator.py` accepts plain text or simple HTML; HTML parsing intentionally skips script, style, and head content.
- Batched OpenAI responses should remain robust to malformed JSON by falling back to per-segment translation.
- `SetupError` is used for missing credentials, SDKs, or setup problems that should produce clear CLI errors.

## Validation

Run the unit tests with:

```bash
python -m unittest discover tests
```

The test suite mocks OpenAI responses and should not call external APIs.

## GitHub Operations

For any `gh` command or GitHub CLI operation, set `GH_HOST=github.com` so the command uses GitHub instead of falling back to `git.musta.ch`. If a command can infer the host from context or supports explicit targeting, also pass `--hostname github.com` or `-R github.com/OWNER/REPO`.

Configure GitHub CLI to use SSH for Git operations against GitHub:

```bash
GH_HOST=github.com gh config set git_protocol ssh --host github.com
```

When creating PRs, target the GitHub repository explicitly:

```bash
GH_HOST=github.com gh pr create \
  --repo aaronlin/article-podcast \
  --base main \
  --head <branch> \
  --draft
```

SSH handles Git transport for push/fetch operations, but `gh pr create` still uses the GitHub API to create the pull request. If PR creation fails with an auth error, refresh the GitHub CLI auth session with `GH_HOST=github.com gh auth login -h github.com`.
