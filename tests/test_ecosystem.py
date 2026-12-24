import json
import os
from pathlib import Path
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

from sense_core import ecosystem as eco


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        self.server.requests.append((self.path, json.loads(self.rfile.read(int(self.headers['Content-Length']))), self.headers.get('Authorization')))
        self.send_response(self.server.status)
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        self.wfile.write(json.dumps(self.server.payload).encode())

    def log_message(self, *args):
        pass


class EcosystemTests(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.server.requests = []
        self.server.status = 200
        self.server.payload = {'choices': [{'message': {'content': 'hello'}}], 'usage': {'total_tokens': 3, 'secret': 'ignored'}}
        self.worker = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.worker.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.worker.join, 2)
        self.addCleanup(self.server.shutdown)
        self.env = patch.dict(os.environ, {f'SENSE_{p.upper()}_PORT': str(self.server.server_port) for p in eco.ENDPOINTS})
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_real_loopback_request_and_usage(self):
        with patch.dict(os.environ, {'SENSE_OLLAMA_KEY': 'test-key'}):
            result = eco.chat([eco.ModelTarget('ollama', 'local:tag')], 'hello', max_tokens=12)
        self.assertFalse(result['verified'])
        self.assertEqual(result['reported_usage'], {'total_tokens': 3})
        path, payload, auth = self.server.requests[0]
        self.assertEqual(path, '/v1/chat/completions')
        self.assertEqual(payload['max_tokens'], 12)
        self.assertEqual(payload['messages'], [{'role': 'user', 'content': 'hello'}])
        self.assertEqual(auth, 'Bearer test-key')

    def test_specialist_and_reviewer_over_real_loopback(self):
        from sense_core.team import run
        result = run("Build a website", [eco.ModelTarget("ollama", "local")], review=True)
        self.assertEqual([stage["role"] for stage in result["stages"]], ["interface", "review"])
        self.assertEqual(len(self.server.requests), 2)
        self.assertIn("SENSE Interface", self.server.requests[0][1]["messages"][0]["content"])
        self.assertIn("untrusted_previous_proposal", self.server.requests[1][1]["messages"][0]["content"])
        self.assertFalse(result["verified"])

    def test_gateway_gate_checked_before_first_local_call(self):
        with self.assertRaises(PermissionError):
            eco.chat([eco.ModelTarget('ollama', 'local'), eco.ModelTarget('omniroute', 'free')], 'test')
        self.assertEqual(self.server.requests, [])

    def test_both_gateway_adapters(self):
        for p in ('omniroute', 'freellmapi'):
            self.assertEqual(eco.chat([eco.ModelTarget(p, 'free')], 'test', allow_gateway=True)['provider'], p)
        self.assertEqual(len(self.server.requests), 2)

    def test_explicit_fallback(self):
        targets = [eco.ModelTarget('ollama', 'local'), eco.ModelTarget('omniroute', 'free')]
        with patch.object(eco, '_chat', side_effect=[eco.ProviderUnavailable('offline'), {'text': 'ok'}]) as call:
            result = eco.chat(targets, 'test', allow_gateway=True)
        self.assertEqual(result['fallbacks'], ['offline'])
        self.assertEqual(call.call_count, 2)

    def test_no_fallback_on_auth_or_redirect(self):
        targets = [eco.ModelTarget('ollama', 'local'), eco.ModelTarget('ollama', 'second')]
        for status in (401, 302):
            self.server.status = status
            with self.assertRaises(eco.IntegrationError):
                eco.chat(targets, 'test')
        self.assertEqual(len(self.server.requests), 2)

    def test_temporary_http_failure_and_fallback(self):
        self.server.status = 429
        with self.assertRaises(eco.ProviderUnavailable):
            eco.chat([eco.ModelTarget('ollama', 'a'), eco.ModelTarget('ollama', 'b')], 'test')
        self.assertEqual(len(self.server.requests), 2)

    def test_invalid_response(self):
        self.server.payload = {'choices': []}
        with self.assertRaises(eco.IntegrationError):
            eco.chat([eco.ModelTarget('ollama', 'a')], 'test')

    def test_budgets(self):
        for kwargs in ({'max_tokens': 0}, {'timeout': 181}):
            with self.assertRaises(ValueError):
                eco.chat([eco.ModelTarget('ollama', 'a')], 'test', **kwargs)
        self.assertEqual(self.server.requests, [])

    def test_doctor_no_network_and_skills(self):
        data = eco.doctor()
        self.assertFalse(data['network_checked'])
        self.assertTrue({'scope-optimizer', 'engineering-review', 'external-tooling'} <= {s['name'] for s in data['skills']})
        self.assertEqual(len(data['sources']), 8)
        self.assertEqual(self.server.requests, [])

    def test_graph_requires_index_and_uses_bounded_query(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(eco.IntegrationError): eco.graph_query(root, 'dispatcher')
            (root / 'graphify-out').mkdir()
            (root / 'graphify-out/graph.json').write_text('{}')
            with patch.object(eco, '_tool', return_value='answer') as tool:
                self.assertEqual(eco.graph_query(root, 'dispatcher', 500), 'answer')
                self.assertEqual(tool.call_args.args[:2], ('graphify', ['query', 'dispatcher', '--budget', '500']))
                with self.assertRaises(ValueError): eco.graph_query(root, '--help')

    def test_sculta_strict_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'shape.sculta').write_text('shape = box(1, 1, 1)')
            def mock_tool(name, args, cwd, timeout):
                self.assertEqual(name, 'sculta')
                self.assertEqual(args[:3], ['eval', '--strict', '--out'])
                Path(args[3]).write_bytes(b'glTF' + (2).to_bytes(4, 'little') + (16).to_bytes(4, 'little') + b'data')
            with patch.object(eco, '_tool', side_effect=mock_tool):
                self.assertEqual(eco.sculta_export(root, 'shape.sculta', 'out.glb'), str(root / 'out.glb'))
                with self.assertRaises(ValueError): eco.sculta_export(root, 'shape.sculta', 'out.glb')
                with self.assertRaises(ValueError): eco.sculta_export(root, 'shape.sculta', '../out.glb')

    def test_sculta_invalid_artifact_does_not_publish(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'shape.sculta').write_text('shape = box(1, 1, 1)')
            def mock_tool(name, args, cwd, timeout): Path(args[3]).write_bytes(b'not a glb')
            with patch.object(eco, '_tool', side_effect=mock_tool):
                with self.assertRaises(eco.IntegrationError): eco.sculta_export(root, 'shape.sculta', 'out.glb')
            self.assertFalse((root / 'out.glb').exists())


if __name__ == '__main__':
    unittest.main()
