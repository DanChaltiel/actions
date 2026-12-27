"""Update only complete quoted repository references in README.md."""
import os
import re
from pathlib import Path


repo = os.environ["GITHUB_REPOSITORY"].encode("utf-8")
version = os.environ["PKG_NEW_VERSION"].encode("ascii")
if not repo:
    raise ValueError("GITHUB_REPOSITORY is missing")

path = Path("README.md")
content = path.read_bytes()
pattern = rb"""(['"])""" + re.escape(repo) + rb"(?:@v[0-9]+(?:[.-][0-9]+)+)?\1"

updated, n = re.subn(
    pattern,
    lambda match: match[1] + repo + b"@v" + version + match[1],
    content,
)

if n == 0:
    print("::warning::No matching repository installation reference in README.md")
elif updated != content:
    path.write_bytes(updated)
    print(f"Updated {n} repository reference(s) to {version.decode('ascii')}")
else:
    print("README.md already references the resulting version")
