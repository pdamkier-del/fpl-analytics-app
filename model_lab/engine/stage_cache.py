"""Owner-local cache of authenticated, immutable Workspace stage bytes."""

from hashlib import sha256
from hmac import compare_digest, digest
import os
from tempfile import NamedTemporaryFile

MAX_ENTRY = 24 * 1024**2
MAX_TOTAL = 96 * 1024**2
MAX_ENTRIES = 24


class StageCache:
    def __init__(self, path, owner_key, environment):
        self.path = path
        self.key = digest(owner_key, b'fpl.model-lab.stage-cache/1.0\0'+environment,'sha256')
        self.path.mkdir(parents=True,exist_ok=True,mode=0o700)

    def _tag(self, identity, raw):
        return digest(self.key,bytes.fromhex(identity)+sha256(raw).digest(),'sha256')

    def get(self, identity):
        path = self.path/identity
        try:
            if path.is_symlink() or path.stat().st_size>MAX_ENTRY+32:
                return None
            raw = path.read_bytes()
        except FileNotFoundError:
            return None
        tag, body = raw[:32], raw[32:]
        if not compare_digest(tag,self._tag(identity,body)):
            return None
        os.utime(path,None)
        return body

    def put(self, identity, body):
        if len(body)>MAX_ENTRY:
            return
        path = self.path/identity
        with NamedTemporaryFile(dir=self.path, delete=False) as pending:
            stage = pending.name
            try:
                pending.write(self._tag(identity,body))
                pending.write(body)
                pending.flush()
                os.fsync(pending.fileno())
                os.replace(stage,path)
            finally:
                if os.path.exists(stage):
                    os.unlink(stage)
        records = sorted((p for p in self.path.iterdir() if p.is_file() and len(p.name)==64),
                         key=lambda item:item.stat().st_mtime_ns,reverse=True)
        total = 0
        for index, record in enumerate(records):
            total += record.stat().st_size
            if index>=MAX_ENTRIES or total>MAX_TOTAL:
                record.unlink()
