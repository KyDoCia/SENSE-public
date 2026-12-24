import tempfile
import unittest
from pathlib import Path
from sense_core import Agent, Dispatcher, Task, TaskPool, ContextGateway, Workspace, Experience, ExperienceStore

class NativeTests(unittest.TestCase):
    def test_permission_denied(self):
        d = Dispatcher()
        d.register(Agent('a', frozenset({'write'}), frozenset({'read'}), lambda t: ('ok', ())))
        self.assertEqual(d.execute(Task('x', 'change', 'write', frozenset({'write'})), frozenset({'write'})).status, 'blocked')

    def test_evidence_does_not_mean_verified(self):
        d = Dispatcher()
        d.register(Agent('a', frozenset({'test'}), frozenset(), lambda t: ('ok', ('claim',))))
        self.assertEqual(d.execute(Task('x', 'test', 'test')).status, 'unverified')

    def test_parallel_dispatch(self):
        d = Dispatcher()
        d.register(Agent('a', frozenset({'test'}), frozenset(), lambda t: (t.objective, ())))
        pool = TaskPool(d)
        try:
            for i in range(4): pool.submit(Task(str(i), str(i), 'test'))
            self.assertEqual([pool.result(str(i)).output for i in range(4)], list('0123'))
        finally:
            pool.close()

    def test_audit_persistence(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Dispatcher(str(Path(tmp) / 'audit.jsonl'))
            d.execute(Task('a', 'do', 'none'))
            self.assertIn('blocked', (Path(tmp) / 'audit.jsonl').read_text())

    def test_workspace_boundary(self):
        with tempfile.TemporaryDirectory() as tmp:
            w = Workspace(tmp, frozenset({'read'}))
            with self.assertRaises(PermissionError): w.write('a', 'hello')
            with self.assertRaises(PermissionError): w.read('../secret')
            w = Workspace(tmp, frozenset({'write', 'read'}))
            w.write('folder/a', 'hello')
            self.assertEqual(w.read('folder/a'), 'hello')

    def test_symlink_escape(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as other:
            try: (Path(tmp) / 'link').symlink_to(other, target_is_directory=True)
            except (OSError, NotImplementedError): self.skipTest('symlinks unavailable')
            with self.assertRaises(PermissionError):
                Workspace(tmp, frozenset({'write'})).write('link/secret', 'x')

    def test_experience(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ExperienceStore(str(Path(tmp) / 'records.jsonl'))
            store.add(Experience('1', 'worked', 'success', ('test',), 0.6))
            self.assertEqual(store.list()[0]['observation'], 'worked')
        with self.assertRaises(ValueError):
            Experience('1', 'worked', 'success', (), 1.5)

    def test_context_budget(self):
        selected = ContextGateway.select('camera', {'a': 'camera ' * 100, 'b': 'unrelated'}, max_chars=20)
        self.assertEqual(len(selected['a']), 20)
