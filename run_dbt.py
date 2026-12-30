"""Runs dbt with Snowflake settings from .env.

Usage:  python run_dbt.py debug   (test the connection)
        python run_dbt.py build   (run all models and tests)
"""
import sys
from pathlib import Path

from dbt.cli.main import dbtRunner
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
DBT_DIR = ROOT / "transform"  # the dbt project folder (not named "dbt", to avoid clashing with the package)
load_dotenv(ROOT / ".env")

args = sys.argv[1:] or ["build"]
result = dbtRunner().invoke(args + ["--project-dir", str(DBT_DIR), "--profiles-dir", str(DBT_DIR)])
sys.exit(0 if result.success else 1)