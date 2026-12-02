# Presence of this file puts the repo root on sys.path for pytest.
#
# Tests must be deterministic whether or not a real ruling index has been built locally, so the
# default index path is pointed at a file that does not exist: the search backend is then the
# five mock rulings. Tests that need a real index build one in a temp folder.
import os
from pathlib import Path

os.environ["RULINGS_DB"] = str(Path(__file__).resolve().parent / "data" / "__no_index_during_tests__.sqlite")
