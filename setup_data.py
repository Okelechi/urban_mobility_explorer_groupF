"""One command to build the database: clean the raw file, then load SQLite.

    python setup_data.py                      # uses data/raw/train.csv or train.zip
    python setup_data.py --input other.csv    # any file with the same columns
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from backend.db.load_db import load  # noqa: E402
from backend.pipeline.clean import run  # noqa: E402

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Clean the raw data and build the database.")
    parser.add_argument("--input", help="raw CSV or ZIP (default: data/raw/train.csv or train.zip)")
    args = parser.parse_args()
    print("Step 1/2: cleaning")
    run(args.input)
    print("\nStep 2/2: loading the database")
    load()
    print("\nDone. Start the dashboard with: python run_server.py")
