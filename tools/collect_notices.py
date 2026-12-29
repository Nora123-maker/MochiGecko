"""Collect notices from the exact build environment, without network access."""
from importlib import metadata
from pathlib import Path
import shutil
import sys
import sysconfig

ROOT = Path(__file__).resolve().parents[1]


def collect(dest):
    dest.mkdir(parents=True, exist_ok=True)
    for name in ("LICENSE", "THIRD_PARTY_NOTICES.md"):
        shutil.copyfile(ROOT / name, dest / name)
    stdlib = Path(sysconfig.get_path("stdlib"))
    python_license = next((p for p in [
        stdlib / "LICENSE.txt", stdlib / "LICENSE",
        Path(sys.base_prefix) / "LICENSE.txt", Path(sys.base_prefix) / "LICENSE",
    ] if p.is_file()), None)
    if python_license:
        shutil.copyfile(python_license, dest / "Python-LICENSE.txt")
    else:
        print("Warning: Python license file not found. Review Python distribution notices before releasing.")
    report = []
    for dist in sorted(metadata.distributions(), key=lambda d: (d.metadata.get("Name") or "").lower()):
        name = dist.metadata.get("Name")
        if not name:
            continue
        safe_name = "".join(c if c.isalnum() or c in "._-" else "_" for c in name)
        found = []
        for f in dist.files or ():
            parts = f.parts
            if not any(x.endswith((".dist-info", ".egg-info")) for x in parts):
                continue
            base = f.name.lower()
            if not (base.startswith(("license", "licence", "copying", "notice", "copyright")) or "licenses" in parts):
                continue
            src = Path(dist.locate_file(f))
            if not src.is_file():
                continue
            out = dest / safe_name / ("_".join(parts[-2:]) if len(parts) > 1 else f.name)
            out.parent.mkdir(exist_ok=True)
            shutil.copyfile(src, out)
            found.append(out.name)
        report.append(f"{name} {dist.version}: {', '.join(found) if found else 'No installed notice file found; review before distribution.'}")
    (dest / "installed-distributions.txt").write_text("\n".join(report) + "\n", encoding="utf-8")


if __name__ == "__main__":
    collect(Path(sys.argv[1]))
