"""Copy verified skills into a user-selected agent skill directory."""
import argparse
import json
import shutil
from pathlib import Path
from verify import ROOT, verify


def install(dest: Path, names: list[str], dry_run: bool = False) -> list[Path]:
    problems = verify()
    if problems:
        raise ValueError("Integrity verification failed: " + "; ".join(problems))
    catalog = {s["name"] for s in json.loads((ROOT / "manifest.json").read_text())["skills"]}
    names = list(dict.fromkeys(names))
    if not names or any(name not in catalog for name in names):
        raise ValueError("Unknown or missing skill")
    dest = dest.expanduser().resolve()
    outputs = [dest / name for name in names]
    conflicts = [p for p in outputs if p.exists() or p.is_symlink()]
    if conflicts:
        raise FileExistsError("Existing installation: " + ", ".join(map(str, conflicts)))
    if dry_run:
        return outputs
    dest.mkdir(parents=True, exist_ok=True)
    for name, output in zip(names, outputs):
        shutil.copytree(ROOT / "skills" / name, output)
    return outputs


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--target", choices=["claude", "codex"])
    target.add_argument("--dest", type=Path)
    catalog = [s["name"] for s in json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))["skills"]]
    parser.add_argument("--skill", action="append", choices=catalog)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    dest = args.dest or Path.home() / {"claude": ".claude", "codex": ".codex"}[args.target] / "skills"
    names = args.skill or catalog
    try:
        paths = install(dest, names, args.dry_run)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Installation aborted: {error}\n")
    for path in paths:
        print(("Would install: " if args.dry_run else "Installed: ") + str(path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
