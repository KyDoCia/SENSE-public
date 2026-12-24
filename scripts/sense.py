"""Read-only diagnostics and test runner. Run from repository root."""
import argparse
import importlib.util
import json
import platform
import shutil
import sys
import unittest

def doctor():
    return {'platform': platform.platform(), 'python': sys.version.split()[0],
            'python_supported': sys.version_info >= (3, 10),
            'tools': {name: shutil.which(name) for name in ('git', 'node', 'npm', 'codex', 'claude')},
            'sense_core_found': importlib.util.find_spec('sense_core') is not None}

def main():
    parser = argparse.ArgumentParser(description='SENSE local diagnostics')
    parser.add_argument('command', choices=['doctor', 'setup', 'test'])
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    if args.command == 'doctor':
        print(json.dumps(doctor(), indent=2))
        return 0
    if args.command == 'setup':
        print('No third-party packages or global settings required by the current native core.')
        print('Dry run only.' if args.dry_run else 'Run doctor and test to validate this checkout.')
        return 0
    suite = unittest.defaultTestLoader.discover('tests')
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1

if __name__ == '__main__':
    raise SystemExit(main())
