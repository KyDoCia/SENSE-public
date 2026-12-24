"""Opt-in subprocess provider adapter; no implicit CLI invocation."""
from pathlib import Path
import subprocess

class CLIProvider:
    def __init__(self, executable, args=(), timeout=120):
        if not executable or timeout < 1: raise ValueError('invalid provider configuration')
        self.executable, self.args, self.timeout = executable, args, timeout

    def run(self, prompt, cwd):
        result = subprocess.run([self.executable, *self.args], input=prompt, text=True,
                                capture_output=True, cwd=Path(cwd).resolve(),
                                timeout=self.timeout, shell=False, check=False)
        if result.returncode: raise RuntimeError(f'provider exited {result.returncode}')
        return result.stdout
