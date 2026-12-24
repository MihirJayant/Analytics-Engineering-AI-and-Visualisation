"""Runs the full pipeline: bronze -> silver -> gold -> CSV exports, with checks at every layer.

How to run (from the project folder):
    python run_pipeline.py                  # normal run: only new raw files go into bronze
    python run_pipeline.py --full-refresh   # empty bronze first, then load every raw file again
    python run_pipeline.py --config other.yaml

If I run it two times, the gold tables come out the same. Bronze skips the files it
already loaded, and silver and gold are built again from bronze every time.
"""
import argparse
import platform
import sys
import uuid
from datetime import datetime, timezone

import duckdb
import numpy as np
import pandas as pd

from src import bronze, gold, silver
from src.checks import CheckFailed, CheckLog, save_results
from src.settings import get_logger, load_config


def main(argv=None):
    parser = argparse.ArgumentParser(description="Community library pipeline")
    parser.add_argument("--config", default=None, help="path to a config file (default: config.yaml)")
    parser.add_argument("--full-refresh", action="store_true", help="rebuild bronze from the raw folder")
    args = parser.parse_args(argv)

    cfg = load_config(args.config)
    log = get_logger(cfg["paths"]["log_file"])
    now = datetime.now(timezone.utc).replace(tzinfo=None)          # stored as UTC time
    run_id = now.strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:6]
    checks = CheckLog(run_id)
    versions = (f"Python {platform.python_version()}, pandas {pd.__version__}, "
                f"numpy {np.__version__}, duckdb {duckdb.__version__}")
    log.info(f"Run {run_id} started ({versions})")

    db_path = cfg["paths"]["database"]
    db_path.parent.mkdir(parents=True, exist_ok=True)
    status = "failed"
    with duckdb.connect(str(db_path)) as con:
        try:
            bronze.run(con, cfg, run_id, now, checks, full_refresh=args.full_refresh)
            silver.run(con, cfg, checks)
            gold.run(con, cfg, checks)
            gold.export(con, cfg)
            status = "success"
        except CheckFailed as err:
            log.error(f"Stopped by a failed check: {err}")
        except bronze.SchemaError as err:
            log.error(f"Stopped: a raw file has the wrong layout: {err}")
        finally:
            save_results(con, checks, cfg["paths"]["reports_dir"], status, versions)
    log.info(f"Run {run_id} finished: {status}")
    return 0 if status == "success" else 1


if __name__ == "__main__":
    sys.exit(main())
