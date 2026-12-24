import unittest
from sense_core import Agent, Dispatcher, Task, ContextGateway


class RuntimeTests(unittest.TestCase):
    def test_authorized_and_evidenced(self):
        d = Dispatcher()
        d.register(Agent('tester', frozenset({'test'}), frozenset({'read'}), lambda task: ('ok', ('unit-test',))))
        result = d.execute(Task('1', 'verify', 'test', frozenset({'read'})), frozenset({'read'}))
        self.assertEqual(result.status, 'unverified')
        self.assertEqual(d.audit[-1]['agent_id'], 'tester')

    def test_no_permission_escalation(self):
        d = Dispatcher()
        d.register(Agent('reader', frozenset({'edit'}), frozenset({'read'}), lambda task: ('bad', ('test',))))
        self.assertEqual(d.execute(Task('2', 'edit', 'edit', frozenset({'write'})), frozenset({'write'})).status, 'blocked')
        self.assertEqual(d.execute(Task('3', 'edit', 'edit', frozenset({'write'}))).status, 'blocked')

    def test_unverified_is_not_completed(self):
        d = Dispatcher()
        d.register(Agent('a', frozenset({'inspect'}), frozenset(), lambda task: ('guess', ())))
        self.assertEqual(d.execute(Task('4', 'inspect', 'inspect')).status, 'unverified')

    def test_failed_agent_is_recorded(self):
        d = Dispatcher()
        def crash(task):
            raise RuntimeError('failed')
        d.register(Agent('a', frozenset({'inspect'}), frozenset(), crash))
        self.assertEqual(d.execute(Task('5', 'inspect', 'inspect')).status, 'failed')

    def test_context_budget_and_relevance(self):
        snippets = ContextGateway.select('camera visibility', {'a': 'camera visibility ' * 40, 'b': 'unrelated'}, 55)
        self.assertEqual(list(snippets), ['a'])
        self.assertLessEqual(sum(map(len, snippets.values())), 55)

    def test_invalid_budget(self):
        with self.assertRaises(ValueError):
            ContextGateway.select('x', {}, -1)


if __name__ == '__main__':
    unittest.main()
