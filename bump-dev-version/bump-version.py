"""Resolve the development version without reformatting DESCRIPTION."""
import os
import re
from pathlib import Path


def bump_version(version):
    parts = [int(x) for x in re.split(r"[.-]", version)]
    # Match desc::desc_bump_version("dev"), including extra components.
    if len(parts) < 4:
        parts = (parts + [0, 0, 0])[:3] + [9000]
    else:
        parts[3] += 1
        parts[4:] = [0] * len(parts[4:])
    return ".".join(map(str, parts))


def main():
    path = Path("DESCRIPTION")
    content = path.read_bytes()
    fields = list(re.finditer(rb"^Version:[^\r\n]*", content, re.MULTILINE))
    if len(fields) != 1:
        raise ValueError("Expected exactly one Version field in DESCRIPTION")

    match = re.fullmatch(rb"Version:[ \t]*([0-9]+(?:[.-][0-9]+)+)[ \t]*", fields[0][0])
    if match is None:
        raise ValueError("Expected a numeric Version field in DESCRIPTION")

    old_version = match[1].decode("ascii")
    if os.environ["SKIP_BUMP"] == "true":
        new_version = old_version
        print(f"Keeping existing version: {old_version}")
    else:
        new_version = bump_version(old_version)
        start = fields[0].start() + match.start(1)
        end = fields[0].start() + match.end(1)
        path.write_bytes(content[:start] + new_version.encode("ascii") + content[end:])
        print(f"Bumping version: {old_version} -> {new_version}")

    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
        f.write(f"version={new_version}\n")
    with open(os.environ["GITHUB_ENV"], "a", encoding="utf-8") as f:
        f.write(f"PKG_NEW_VERSION={new_version}\n")


if __name__ == "__main__":
    main()
