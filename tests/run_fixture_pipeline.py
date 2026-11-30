"""Run the real pipeline against SYNTHETIC test doubles.

Must be run with DASHBOARD_DATA_DIR set to a temporary folder, e.g.
    DASHBOARD_DATA_DIR=/tmp/fixture python tests/run_fixture_pipeline.py
The script refuses to write into the repository's data/ folder."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

target = os.environ.get("DASHBOARD_DATA_DIR")
if not target or Path(target).resolve() == (ROOT / "data").resolve():
    sys.exit("Refusing to run: set DASHBOARD_DATA_DIR to a temporary folder (never the real data/).")

os.environ.setdefault("FRED_API_KEY", "testkey0testkey0testkey0testkey0")

import common  # noqa: E402
import fake_sources  # noqa: E402
import fetch_data  # noqa: E402
import providers.fred as fred  # noqa: E402

reg = common.load_registry()
fake = fake_sources.FakeFred(reg, common.today_us())
fred.FredClient = lambda *a, **k: fake
fetch_data.treasury.observations = fake_sources.fake_treasury_observations

import build_data  # noqa: E402

rc = build_data.main()
# Flag the output so the dashboard displays a TEST DATA banner
obs_path = Path(target) / "observations.json"
doc = common.read_json(obs_path)
doc["meta"]["test_fixture"] = True
common.write_json(obs_path, doc, compact=True)
sys.exit(rc)
