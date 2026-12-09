"""Updates the pinned versions in a service's requirements.txt to the versions installed in its .venv, keeping
comments, environment markers and unpinned lines as they are.

usage: <service>\\.venv\\Scripts\\python.exe tools\\sync_requirements.py <service folder>
"""
import re
import sys
from importlib import metadata

path = sys.argv[1].rstrip("\\/") + "/requirements.txt"
lines = open(path, encoding="utf-8").read().splitlines()
changed = []
for i, line in enumerate(lines):
    m = re.match(r"^([A-Za-z0-9_.\-]+)==([^;\s]+)(.*)$", line.strip())
    if not m:
        continue
    name, pinned, rest = m.groups()
    if ";" in rest and "linux" in rest:  # platform-specific pins for other systems stay as written
        continue
    try:
        installed = metadata.version(name)
    except metadata.PackageNotFoundError:
        continue
    if installed.split("+")[0] != pinned:
        lines[i] = f"{name}=={installed.split('+')[0]}{rest}"
        changed.append(f"{name} {pinned} -> {installed}")
open(path, "w", encoding="utf-8").write("\n".join(lines) + "\n")
print(path, "updated:", ", ".join(changed) or "nothing")
