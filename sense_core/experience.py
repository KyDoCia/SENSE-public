"""SENSE append-only experience journal; records are not verified facts."""
from dataclasses import dataclass, asdict
from pathlib import Path
import json
import time

@dataclass(frozen=True)
class Experience:
    task_id: str
    observation: str
    outcome: str
    evidence: tuple[str, ...]
    confidence: float

    def __post_init__(self):
        if not 0 <= self.confidence <= 1: raise ValueError('confidence must be 0..1')
        if not self.task_id or not self.observation: raise ValueError('missing task ID or observation')

class ExperienceStore:
    def __init__(self, path): self.path = Path(path)

    def add(self, record):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open('a', encoding='utf-8') as stream:
            stream.write(json.dumps({**asdict(record), 'created_at': time.time()}, ensure_ascii=False) + '\n')

    def list(self):
        if not self.path.exists(): return []
        with self.path.open(encoding='utf-8') as stream:
            return [json.loads(line) for line in stream if line.strip()]
