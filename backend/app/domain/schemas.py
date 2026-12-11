"""Author-agnostic intermediate representation (IR) for a playable world.

Hierarchy:
    text -> chapters (faithful) -> scenes (faithful units)
         -> beats (atomic facts) -> acts (game projection)

Only ``acts`` are exposed to the player; memory gating uses ``act_idx``.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

ActProfile = Literal["closed_circle", "multi_thread", "episodic"]

PROFILE_LABELS: dict[str, str] = {
    "closed_circle": "封闭圆（单一时间线/连续命案）",
    "multi_thread": "多线多视角（多叙述者/时间跳跃）",
    "episodic": "单元剧（独立案件/固定角色）",
}


class Secret(BaseModel):
    content: str
    act_idx: int = 1
    evidence_code: str | None = None
    trust_threshold: int = 60


class CharacterCard(BaseModel):
    name: str
    aliases: list[str] = Field(default_factory=list)
    role: str = ""
    persona: str = ""
    speech_style: str = ""
    appearance: str = ""
    secrets: list[Secret] = Field(default_factory=list)


class Companion(BaseModel):
    name: str
    role: str = ""
    note: str = ""


class Briefing(BaseModel):
    """Pre-story briefing shown before the first interrogation."""

    time: str = ""
    place: str = ""
    you_are: str = ""
    your_role: str = ""
    background: str = ""
    incident: str = ""
    suspects: list[str] = Field(default_factory=list)
    companions: list[Companion] = Field(default_factory=list)
    objective: str = ""


class ClueCard(BaseModel):
    code: str
    name: str
    description: str = ""
    room: str = ""
    act_idx: int = 1
    is_key: bool = True
    holder: str = ""


class Beat(BaseModel):
    who: list[str] = Field(default_factory=list)
    what: str
    when_hint: str = ""
    where: str = ""
    is_secret: bool = False
    is_key: bool = False
    act_idx: int = 1


class Scene(BaseModel):
    chapter_idx: int = 0
    place: str = ""
    time_hint: str = ""
    pov: str = ""
    summary: str = ""


class Act(BaseModel):
    idx: int
    title: str
    goal: str = ""
    summary: str = ""
    beat_count: int = 0
    scene: str = ""
    time_of_day: str = ""


class RelationCard(BaseModel):
    src: str
    dst: str
    rel_type: str = "相识"
    note: str = ""
    act_idx: int = 1


class WorldBundle(BaseModel):
    title: str
    author: str = ""
    language: str = "zh"
    profile: ActProfile = "closed_circle"
    summary: str = ""
    killer: str = ""
    solution: str = ""
    chapters: list[str] = Field(default_factory=list)
    scenes: list[Scene] = Field(default_factory=list)
    beats: list[Beat] = Field(default_factory=list)
    acts: list[Act] = Field(default_factory=list)
    characters: list[CharacterCard] = Field(default_factory=list)
    clues: list[ClueCard] = Field(default_factory=list)
    relations: list[RelationCard] = Field(default_factory=list)
    briefing: Briefing = Field(default_factory=Briefing)

    def act_count(self) -> int:
        return len(self.acts) or 1


class CompileResult(BaseModel):
    book_id: int
    title: str
    status: str
    acts: int
    characters: int
    clues: int
    beats: int
    profile: ActProfile
    cached: bool = False


# ---------- runtime / API view models ----------


class TraceStep(BaseModel):
    step: str
    detail: str


class CharacterState(BaseModel):
    name: str
    role: str
    persona: str
    trust: int
    panic: int
    mood: str
    available: bool = True
    appearance: str = ""
    portrait_url: str = ""
    has_new: bool = True


class GraphNode(BaseModel):
    id: str
    label: str
    trust: int = 0


class GraphEdge(BaseModel):
    source: str
    target: str
    label: str


class GameState(BaseModel):
    session_id: int
    book_id: int
    title: str
    profile: ActProfile
    act_idx: int
    act_count: int
    act_title: str
    act_goal: str
    characters: list[CharacterState]
    evidence: list[ClueCard]
    acts: list[Act]
    graph_nodes: list[GraphNode]
    graph_edges: list[GraphEdge]
    scene_url: str = ""
    scene: str = ""
    time_of_day: str = ""
    act_talks: int = 0
    act_talk_total: int = 0
    act_clues: int = 0
    act_clue_total: int = 0
    act_ready: bool = True
    can_accuse: bool = False
    accuse_missing: int = 0


class ChatResult(BaseModel):
    reply: str
    trace: list[TraceStep]
    trust: int
    panic: int
    mood: str
    new_evidence: list[ClueCard] = Field(default_factory=list)
    blocked: bool = False


class GuessResult(BaseModel):
    correct: bool
    answer: str
    message: str
    locked: bool = False
    trace: list[TraceStep] = Field(default_factory=list)