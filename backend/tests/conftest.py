"""Pengaturan pengujian bersama: database riwayat selalu berupa berkas sementara (tidak pernah menyentuh backend/data)."""
import atexit
import os
import shutil
import tempfile

import pytest

_TMP = tempfile.mkdtemp(prefix="werewolf-test-db-")
os.environ["WEREWOLF_DB"] = os.path.join(_TMP, "history.db")
atexit.register(shutil.rmtree, _TMP, ignore_errors=True)


@pytest.fixture(autouse=True)
def _fresh_history_db():
    from app.play import store

    def wipe():
        store.reset_default_store()
        for suffix in ("", "-wal", "-shm"):
            try:
                os.remove(os.environ["WEREWOLF_DB"] + suffix)
            except FileNotFoundError:
                pass

    wipe()
    yield
    wipe()
