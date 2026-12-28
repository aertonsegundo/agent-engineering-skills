"""Offline integrity verification of pinned upstream and locally authored skills."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def git_blob(data: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def verify(root: Path = ROOT) -> list[str]:
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    errors = []
    declared = set()
    for entry in manifest["skills"]:
        name = entry["name"]
        if name in declared:
            errors.append(f"Duplicate skill: {name}")
        declared.add(name)
        path = root / "skills" / name
        files = entry["files"]
        actual = {p.relative_to(path).as_posix() for p in path.rglob("*") if p.is_file()}
        if actual != set(files):
            errors.append(f"{name}: file set mismatch, missing={set(files)-actual}, unexpected={actual-set(files)}")
        for rel, expected in files.items():
            p = path / rel
            if not p.is_file() or git_blob(p.read_bytes()) != expected:
                errors.append(f"{name}/{rel}: missing or hash mismatch")
        skill = path / "SKILL.md"
        if skill.is_file():
            lines = skill.read_text(encoding="utf-8").splitlines()
            if not lines or lines[0] != "---" or "---" not in lines[1:]:
                errors.append(f"{name}: malformed frontmatter")
            else:
                front = lines[1:lines[1:].index("---")+1]
                for required in (f"name: {name}", "license: MIT"):
                    if required not in front:
                        errors.append(f"{name}: missing {required}")
                if not any(line.startswith("description: ") and len(line) > 13 for line in front):
                    errors.append(f"{name}: missing description")
        if not (path / "LICENSE").is_file():
            errors.append(f"{name}: missing LICENSE")
    if {p.name for p in (root / "skills").iterdir() if p.is_dir()} != declared:
        errors.append("Skills directory differs from manifest")
    return errors


if __name__ == "__main__":
    issues = verify()
    if issues:
        print("\n".join(issues))
        raise SystemExit(1)
    print("Integrity checks passed.")
