from __future__ import annotations

import asyncio
from pathlib import Path


async def _generate_mp3_async(text: str, output_path: Path, voice: str) -> None:
    try:
        import edge_tts
    except ImportError as exc:
        from app_config import SetupError
        raise SetupError("Missing edge-tts. Run: pip install -r requirements.txt") from exc

    communicate = edge_tts.Communicate(text, voice)
    await communicate.save(str(output_path))


def generate_mp3(text: str, output_path: Path, voice: str) -> None:
    """Generate an MP3 from text using edge-tts."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    asyncio.run(_generate_mp3_async(text, output_path, voice))
