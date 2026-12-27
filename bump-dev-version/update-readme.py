"""Update only complete quoted repository references in README.md."""
import os
import re
from pathlib import Path


# Read the repository name and the version passed by the previous step.
repo = os.environ["GITHUB_REPOSITORY"].encode("utf-8")
version = os.environ["VERSION"].encode("ascii")
if not repo:
    raise ValueError("GITHUB_REPOSITORY is missing")

# Read bytes so unrelated content and line endings remain unchanged.
path = Path("README.md")
content = path.read_bytes()

# Match complete quoted repository references with optional numeric tags.
# Escape the repository name and require matching opening and closing quotes.
pattern = rb"""(['"])""" + re.escape(repo) + rb"(?:@v[0-9]+(?:[.-][0-9]+)+)?\1"

# Replace each matching reference, keeping its original quote style.
updated, n = re.subn(
    pattern,
    lambda match: match[1] + repo + b"@v" + version + match[1],
    content,
)

# Warn when no reference matches; write only if the content changed.
if n == 0:
    print("::warning::No matching repository installation reference in README.md")
elif updated != content:
    path.write_bytes(updated)
    print(f"Updated {n} repository reference(s) to {version.decode('ascii')}")
else:
    print("README.md already references the resulting version")
