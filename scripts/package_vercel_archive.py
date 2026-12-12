"""Package the verified public April 2020 archive for the Vercel runtime."""

import argparse
import hashlib
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from backend.app.providers.historical import HISTORICAL_COLUMNS
from pipeline.src.historical import bronze_to_silver
from pipeline.src.gold import publish_insights


APRIL_2020_SHA256 = "f67a90477a7af2544424c5c742f870d6f6c6c7fbe3523f5b03157980a0e1b64a"
DEPLOYMENT_FILES = {
    ".vercelignore", "app.py", "pyproject.toml", "vercel.json", "backend/__init__.py",
    "frontend/index.html", "frontend/package.json", "frontend/package-lock.json",
    "frontend/tsconfig.json", "frontend/tsconfig.app.json", "frontend/tsconfig.node.json",
    "frontend/vite.config.ts",
}


def stage_sources(destination: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=root).decode().split("\0")
    sources = DEPLOYMENT_FILES | {
        path for path in tracked
        if path.startswith(("backend/app/", "flightpulse/", "frontend/src/")) and ".test." not in path
    }
    for path in sorted(sources):
        target = destination / path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / path, target)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bronze", type=Path)
    parser.add_argument("deployment_root", type=Path)
    args = parser.parse_args()

    with args.bronze.open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != APRIL_2020_SHA256:
            parser.error("The source does not match the verified public Zenodo archive")

    target = args.deployment_root / "data" / "silver" / "silver_202004.parquet"
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as intermediate:
        frame = bronze_to_silver(args.bronze, Path(intermediate))
        projected = Path(intermediate) / "projected.parquet"
        frame.loc[:, list(HISTORICAL_COLUMNS)].to_parquet(
            projected, index=False, compression="zstd", compression_level=9,
        )
        if projected.stat().st_size >= 95_000_000:
            parser.error("The projected archive is too large for the Vercel Hobby upload")
        projected.replace(target)
    with TemporaryDirectory() as folder:
        publish_insights(frame, target, Path(folder))
        gold = args.deployment_root / "data" / "gold" / "202004"
        gold.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(Path(folder) / "202004" / "insights.json", gold / "insights.json")
    stage_sources(args.deployment_root)
    print(f"Packaged {len(frame):,} flight records in {target.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
