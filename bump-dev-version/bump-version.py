"""Resolve the development version without reformatting DESCRIPTION."""
import os
import re
from pathlib import Path


def bump_version(version):
    # Start development versions at .9000; otherwise increment the last component.
    parts = [int(x) for x in re.split(r"[.-]", version)]
    if len(parts) < 4:
        parts = (parts + [0, 0, 0])[:3] + [9000]
    else:
        parts[-1] += 1
    return ".".join(map(str, parts))


def main():
    # Read raw bytes to preserve encoding, whitespace and line endings.
    path = Path("DESCRIPTION")
    content = path.read_bytes()

    # Locate exactly one Version field, even if its value is invalid.
    fields = list(re.finditer(rb"^Version:[^\r\n]*", content, re.MULTILINE))
    if len(fields) != 1:
        raise ValueError("Expected exactly one Version field in DESCRIPTION")

    # Validate the numeric version and capture only its value.
    match = re.fullmatch(rb"Version:[ \t]*([0-9]+(?:[.-][0-9]+)+)[ \t]*", fields[0][0])
    if match is None:
        raise ValueError("Expected a numeric Version field in DESCRIPTION")

    # Keep the existing version on a no-op; otherwise replace only its bytes.
    old_version = match[1].decode("ascii")
    if os.environ["SKIP_BUMP"] == "true":
        new_version = old_version
        print(f"Keeping existing version: {old_version}")
    else:
        new_version = bump_version(old_version)
        # Convert offsets within the Version field into offsets within the file.
        start = fields[0].start() + match.start(1)
        end = fields[0].start() + match.end(1)
        path.write_bytes(content[:start] + new_version.encode("ascii") + content[end:])
        print(f"Bumping version: {old_version} -> {new_version}")

    # Expose the resulting version to the calling workflow and later steps.
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
        f.write(f"version={new_version}\n")


if __name__ == "__main__":
    main()
