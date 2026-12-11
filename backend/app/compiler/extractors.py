from __future__ import annotations

import json
import re
from typing import Any

from app.compiler import prompts
from app.core.errors import CompileError
from app.domain.schemas import Beat, CharacterCard, ClueCard
from app.llm.base import LLMClient

JSON_BLOCK = re.compile(r"\{.*\}", re.S)


def _loads(raw: str) -> dict[str, Any]:
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        m = JSON_BLOCK.search(raw)
        if m:
            return json.loads(m.group(0))
        raise


async def _call_json(
    client: LLMClient, prompt: str, system: str, schema: dict[str, Any]
) -> dict[str, Any]:
    """One retry with the validation error appended (model self-repair)."""
    last_err = ""
    for attempt in range(2):
        text = await client.complete(
            prompt if attempt == 0 else f"{prompt}\n\n上次输出无法解析（{last_err}），请只输出合法 JSON。",
            system=system,
            json_schema=schema,
            temperature=0.1,
        )
        try:
            return _loads(text)
        except Exception as exc:  # noqa: BLE001 - model output is untrusted
            last_err = str(exc)[:120]
    raise CompileError(f"模型未返回合法 JSON：{last_err}")


async def extract_characters(client: LLMClient, chunk: str, known: list[str]) -> list[CharacterCard]:
    data = await _call_json(client, prompts.character_prompt(chunk), prompts.CHAR_SYSTEM, prompts.CHARACTER_SCHEMA)
    out: list[CharacterCard] = []
    for item in data.get("characters", []) or []:
        try:
            card = CharacterCard.model_validate(item)
        except Exception:  # noqa: BLE001
            continue
        if card.name and len(card.name) <= 20:
            out.append(card)
    return out


async def extract_clues(client: LLMClient, chunk: str) -> list[ClueCard]:
    data = await _call_json(client, prompts.clue_prompt(chunk), prompts.CLUE_SYSTEM, prompts.CLUE_SCHEMA)
    out: list[ClueCard] = []
    for item in data.get("clues", []) or []:
        try:
            clue = ClueCard.model_validate({**item, "code": ""})
        except Exception:  # noqa: BLE001
            continue
        if clue.name:
            out.append(clue)
    return out


async def extract_beats(client: LLMClient, chunk: str, names: list[str]) -> list[Beat]:
    data = await _call_json(
        client, prompts.beat_prompt(chunk, names), prompts.BEAT_SYSTEM, prompts.BEAT_SCHEMA
    )
    out: list[Beat] = []
    for item in data.get("beats", []) or []:
        try:
            beat = Beat.model_validate(item)
        except Exception:  # noqa: BLE001
            continue
        if beat.what:
            out.append(beat)
    return out
