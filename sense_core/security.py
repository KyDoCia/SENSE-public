"""SENSE constrained file access. Do not treat this as an OS sandbox."""
from pathlib import Path

class Workspace:
    def __init__(self, root, permissions=frozenset()):
        self.root = Path(root).resolve(strict=True)
        if not self.root.is_dir(): raise ValueError('workspace root must be a directory')
        self.permissions = permissions

    def _path(self, relative):
        path = (self.root / relative).resolve()
        if not path.is_relative_to(self.root):
            raise PermissionError('path escapes workspace')
        return path

    def read(self, relative):
        if 'read' not in self.permissions: raise PermissionError('read not authorized')
        return self._path(relative).read_text(encoding='utf-8')

    def write(self, relative, content):
        if 'write' not in self.permissions: raise PermissionError('write not authorized')
        target = self._path(relative)
        if target == self.root: raise PermissionError('cannot overwrite workspace root')
        target.parent.mkdir(parents=True, exist_ok=True)
        self._path(relative).write_text(content, encoding='utf-8')
