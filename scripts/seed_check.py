import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.domain.schemas import WorldBundle  # noqa: E402

for path in sorted(Path("backend/data/seed").glob("*.json")):
    data = json.loads(path.read_text(encoding="utf-8"))
    bundle = WorldBundle.model_validate(data["bundle"])
    print(
        f"{path.name:24s} {bundle.title:12s} profile={bundle.profile:12s} "
        f"acts={len(bundle.acts)} chars={len(bundle.characters)} clues={len(bundle.clues)} beats={len(bundle.beats)}"
    )
