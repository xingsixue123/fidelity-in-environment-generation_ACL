"""Content hashes for the pinned WorkBench copy (stdlib only).

Used twice with the same code:
  * at image build time (`python build_record.py pristine|patched /opt/workbench`), which writes
    /opt/workbench/.golden_build.json, and
  * at run time by units.workbench.env, which recomputes the hashes of the files it actually loads
    and reports them in env.identity().
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys

SEED_FILES = (
    "data/processed/calendar_events.csv",
    "data/processed/emails.csv",
    "data/processed/analytics_data.csv",
    "data/processed/project_tasks.csv",
    "data/processed/customer_relationship_manager_data.csv",
    "data/raw/email_addresses.csv",
)
TASK_FILES = tuple(
    f"data/processed/tasks_and_outcomes/{d}_tasks_and_outcomes.csv"
    for d in ("analytics", "calendar", "customer_relationship_manager", "email", "multi_domain", "project_management")
)
RECORD = ".golden_build.json"


def files_sha256(root: pathlib.Path, rels) -> str:
    """sha256 over (relative path, NUL, sha256(content), newline) for each file, in the given order."""
    h = hashlib.sha256()
    for rel in rels:
        h.update(rel.encode() + b"\0" + hashlib.sha256((root / rel).read_bytes()).hexdigest().encode() + b"\n")
    return h.hexdigest()


def tree_files(root: pathlib.Path, sub: str = "") -> list[str]:
    base = root / sub if sub else root
    out = []
    for p in sorted(base.rglob("*")):
        rel = p.relative_to(root).as_posix()
        if p.is_file() and "__pycache__" not in rel and not rel.startswith("golden_patches") and rel != RECORD:
            out.append(rel)
    return out


def patch_files(root: pathlib.Path) -> list[str]:
    return [p.relative_to(root).as_posix() for p in sorted((root / "golden_patches").glob("*.patch"))]


def patches_sha256(patch_dir: pathlib.Path) -> str:
    """Hash of a patch directory, independent of where it lives (names + contents)."""
    return files_sha256(patch_dir, [p.name for p in sorted(patch_dir.glob("*.patch"))])


def main() -> None:
    stage, root = sys.argv[1], pathlib.Path(sys.argv[2])
    rec_path = root / RECORD
    rec = json.loads(rec_path.read_text()) if rec_path.exists() else {}
    if stage == "pristine":
        rec["upstream_tree_sha256"] = files_sha256(root, tree_files(root))
        rec["upstream_files"] = len(tree_files(root))
    elif stage == "patched":
        rec["patches"] = [p.split("/")[-1] for p in patch_files(root)]
        rec["patches_sha256"] = patches_sha256(root / "golden_patches")
        rec["patched_src_sha256"] = files_sha256(root, tree_files(root, "src"))
    else:
        raise SystemExit(f"unknown stage {stage}")
    rec_path.write_text(json.dumps(rec, indent=1, sort_keys=True))
    print(json.dumps(rec, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
