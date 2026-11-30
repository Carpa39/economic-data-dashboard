"""End-to-end pipeline tests against SYNTHETIC API doubles (tests/fake_sources.py).
Each test runs the real build_data.py in a subprocess with its own temporary
data folder, so the repository's data/ folder is never touched."""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUN = ROOT / "tests" / "run_fixture_pipeline.py"


def run(tmp, **env):
    e = dict(os.environ, DASHBOARD_DATA_DIR=str(tmp), **env)
    e.pop("FRED_API_KEY", None)
    p = subprocess.run([sys.executable, str(RUN)], env=e, capture_output=True, text=True, timeout=300)
    assert p.returncode == 0, p.stderr[-2000:]
    obs = json.loads((tmp / "observations.json").read_text())
    status = json.loads((tmp / "update-status.json").read_text())
    return obs, status


def validate(tmp):
    p = subprocess.run([sys.executable, str(ROOT / "scripts" / "validate_data.py"), "--data-dir", str(tmp)],
                       capture_output=True, text=True, env={k: v for k, v in os.environ.items() if k != "FRED_API_KEY"})
    return p.returncode, p.stdout


def test_full_run_produces_valid_files(tmp_path):
    obs, status = run(tmp_path)
    assert status["summary"]["implemented"] == status["summary"]["retrieved_ok"]
    assert (tmp_path / "economic-data.xlsx").exists()
    assert (tmp_path / "economic-data.csv").exists()
    assert (tmp_path / "series" / "cpi_yoy.csv").exists()
    rc, out = validate(tmp_path)
    assert rc == 0, out
    # Daily series carry no publication dates; monthly do
    assert obs["indicators"]["ust_10y"]["publication"]["published_on"] is None
    assert obs["indicators"]["cpi_yoy"]["publication"]["published_on"]


def test_source_failure_keeps_last_verified_value(tmp_path):
    obs1, _ = run(tmp_path)
    before = obs1["indicators"]["unrate"]["latest"]
    obs2, status2 = run(tmp_path, FAKE_FAIL_SERIES="UNRATE")
    e = obs2["indicators"]["unrate"]
    assert e["status"] == "stale"
    assert e["latest"] == before  # previous verified value retained, not blanked or zeroed
    assert status2["indicators"]["unrate"]["status"] == "stale"
    # Other indicators continue to update
    assert obs2["indicators"]["cpi_yoy"]["status"] in ("current",)
    assert validate(tmp_path)[0] == 0


def test_failure_on_first_run_shows_nothing(tmp_path):
    obs, status = run(tmp_path, FAKE_FAIL_SERIES="UNRATE")
    assert "unrate" not in obs["indicators"]
    assert status["indicators"]["unrate"]["status"] == "no_data"


def test_metadata_mismatch_withholds_series(tmp_path):
    run(tmp_path)
    obs, status = run(tmp_path, FAKE_BAD_META="PAYEMS")
    assert "nfp_change" not in obs["indicators"]
    assert status["indicators"]["nfp_change"]["status"] == "config_error"


def test_revision_detected(tmp_path):
    run(tmp_path)
    obs, _ = run(tmp_path, FAKE_REVISE="CPIAUCSL")
    revs = obs["indicators"]["cpi_mom"]["revisions"]
    assert revs, "revision of the previous month should be recorded"


def test_delayed_source_withholds_dates(tmp_path):
    obs, _ = run(tmp_path)
    e = obs["indicators"]["umich_infl_1y"]
    assert e["status"] == "delayed_source"
    assert e["publication"]["published_on"] is None and e["publication"]["next_release"] is None


def test_no_secrets_in_outputs(tmp_path):
    run(tmp_path)
    for f in tmp_path.rglob("*"):
        if f.is_file() and f.suffix != ".xlsx":
            assert "testkey0testkey0" not in f.read_text(errors="ignore"), f
