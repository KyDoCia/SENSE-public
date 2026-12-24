"""SENSE native control plane: bounded parallel tasks and durable audit."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from threading import RLock
import json
import re
import time

@dataclass(frozen=True)
class Task:
    task_id: str
    objective: str
    required_capability: str
    permissions: frozenset[str] = frozenset()
    context: str = ''

@dataclass(frozen=True)
class Result:
    task_id: str
    agent_id: str
    status: str
    output: str
    evidence: tuple[str, ...] = ()

@dataclass(frozen=True)
class Agent:
    agent_id: str
    capabilities: frozenset[str]
    permissions: frozenset[str]
    handler: object

class Dispatcher:
    def __init__(self, audit_path=None):
        self._agents = {}
        self.audit = []
        self._lock = RLock()
        self.audit_path = Path(audit_path) if audit_path else None

    def register(self, agent):
        with self._lock:
            if not agent.agent_id or agent.agent_id in self._agents:
                raise ValueError('agent ID must be unique and nonempty')
            self._agents[agent.agent_id] = agent

    def execute(self, task, granted=frozenset()):
        if not task.task_id or not task.objective or not task.required_capability:
            raise ValueError('task ID, objective and capability are required')
        if not task.permissions.issubset(granted):
            return self._record(task, '', 'blocked', 'permission denied')
        with self._lock:
            agents = list(self._agents.values())
        for agent in agents:
            if task.required_capability not in agent.capabilities or not task.permissions.issubset(agent.permissions):
                continue
            try:
                output, evidence = agent.handler(task)
                if not isinstance(output, str) or not isinstance(evidence, tuple):
                    raise TypeError('handler must return (str, tuple[str, ...])')
                return self._record(task, agent.agent_id, 'unverified', output, evidence)
            except Exception as exc:
                return self._record(task, agent.agent_id, 'failed', f'{type(exc).__name__}: {exc}')
        return self._record(task, '', 'blocked', 'no authorized agent')

    def _record(self, task, agent_id, status, output, evidence=()):
        entry = {'task_id': task.task_id, 'agent_id': agent_id, 'status': status, 'timestamp': str(time.time())}
        with self._lock:
            self.audit.append(entry)
            if self.audit_path:
                self.audit_path.parent.mkdir(parents=True, exist_ok=True)
                with self.audit_path.open('a', encoding='utf-8') as stream:
                    stream.write(json.dumps(entry, ensure_ascii=False) + '\n')
        return Result(task.task_id, agent_id, status, output, evidence)

class TaskPool:
    """Bounded worker pool. Cancellation only works for pending jobs."""
    def __init__(self, dispatcher, max_workers=2):
        if not 1 <= max_workers <= 16:
            raise ValueError('max_workers must be between 1 and 16')
        self.dispatcher = dispatcher
        self.pool = ThreadPoolExecutor(max_workers=max_workers)
        self.jobs = {}
        self.lock = RLock()

    def submit(self, task, granted=frozenset()):
        with self.lock:
            if task.task_id in self.jobs:
                raise ValueError('duplicate task ID')
            self.jobs[task.task_id] = self.pool.submit(self.dispatcher.execute, task, granted)
        return task.task_id

    def status(self, task_id):
        job = self.jobs[task_id]
        if job.cancelled(): return 'cancelled'
        if job.done(): return job.result().status
        return 'running' if job.running() else 'queued'

    def result(self, task_id, timeout=None):
        return self.jobs[task_id].result(timeout=timeout)

    def cancel(self, task_id):
        return self.jobs[task_id].cancel()

    def close(self):
        self.pool.shutdown(wait=True, cancel_futures=True)

class ContextGateway:
    """Lexical snippets with character budgets (not token budgets)."""
    @staticmethod
    def select(query, documents, max_chars=2000, max_docs=5):
        if max_chars < 0 or max_docs < 0:
            raise ValueError('budgets must be nonnegative')
        terms = set(re.findall(r'[\w-]{2,}', query.casefold()))
        ranked = []
        for path, content in documents.items():
            text = (path + ' ' + content).casefold()
            score = sum(text.count(term) for term in terms)
            if score:
                ranked.append((-score, path, content))
        ranked.sort()
        result, remaining = {}, max_chars
        for _, path, content in ranked[:max_docs]:
            if remaining <= 0: break
            # Center a bounded excerpt near a query hit rather than always
            # returning the prefix of a long, highly ranked document.
            match = re.search("|".join(re.escape(term) for term in sorted(terms)),
                              content, re.IGNORECASE)
            start = max(0, match.start() - remaining // 4) if match else 0
            start = min(start, max(0, len(content) - remaining))
            result[path] = content[start:start + remaining]
            remaining -= len(result[path])
        return result
