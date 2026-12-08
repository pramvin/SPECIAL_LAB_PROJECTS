"""Pack what the GEPA run needs into ONE zip for Kaggle: the code, the GEPA source, the big-move model, and a small
SQLite file with only `prices`, `universe` and `sec_filings` (public data; no users, wallets or logins).

    .venv/bin/python -m experiments.gepa.make_bundle --gepa-src /path/to/gepa-main/src --out ../kaggle_upload
"""
import argparse
import os
import shutil
import sqlite3
import tempfile
import zipfile

CODE = ["agents/__init__.py", "agents/config.py", "agents/llm_client.py", "agents/sources.py", "agents/context.py", "app/dbcompat.py",
        "pipeline/__init__.py", "pipeline/bigmove.py", "pipeline/bigmove_features.py",
        "models/bigmove_model.joblib", "experiments/gepa/cases.py", "experiments/gepa/chart.py", "experiments/gepa/scoring.py",
        "experiments/gepa/run.py", "experiments/gepa/learn.py"]
TABLES = ("prices", "universe", "sec_filings")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", default="planwise.db")
    parser.add_argument("--gepa-src", required=True, help="the `src` folder of gepa-main (it holds the `gepa` package)")
    parser.add_argument("--out", default="../kaggle_upload")
    args = parser.parse_args()
    os.makedirs(args.out, exist_ok=True)
    target = os.path.join(args.out, "gepa_bundle.zip")
    with tempfile.TemporaryDirectory() as tmp:
        small = os.path.join(tmp, "gepa_data.db")
        src = sqlite3.connect(f"file:{os.path.abspath(args.db)}?mode=ro", uri=True)
        dst = sqlite3.connect(small)
        for table in TABLES:
            ddl = src.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()
            if ddl is None:
                raise SystemExit(f"table {table} is missing in {args.db}")
            dst.execute(ddl[0])
            rows = src.execute(f"SELECT * FROM {table}").fetchall()
            dst.executemany(f"INSERT INTO {table} VALUES ({','.join('?' * len(rows[0]))})", rows)
        dst.commit()
        names = sorted(r[0] for r in dst.execute("SELECT name FROM sqlite_master WHERE type='table'"))
        dst.close()
        src.close()
        assert names == sorted(TABLES), names  # nothing else may travel
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zf:
            for rel in CODE:
                zf.write(rel, f"Backend/{rel}")
            zf.write(small, "Backend/gepa_data.db")
            gepa_dir = os.path.join(args.gepa_src, "gepa")
            for root, dirs, files in os.walk(gepa_dir):
                dirs[:] = [d for d in dirs if d != "__pycache__"]
                for name in files:
                    if name.endswith((".py", ".typed", ".json", ".txt", ".md")):
                        full = os.path.join(root, name)
                        zf.write(full, os.path.relpath(full, args.gepa_src))  # keeps the leading gepa/ folder
    print(f"{target}: {os.path.getsize(target) / 1e6:.1f} MB, tables {names}")


if __name__ == "__main__":
    main()
