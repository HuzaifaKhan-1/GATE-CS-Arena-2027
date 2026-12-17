import os
import tempfile
from pathlib import Path

_tmp_db = Path(tempfile.gettempdir()) / "gate_arena_pytest.db"
if _tmp_db.exists():
    _tmp_db.unlink()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_db}"
os.environ["SEED_ONLY_LATEST_YEAR"] = "true"
