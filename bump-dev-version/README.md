# bump-dev-version

Increment the development version of an R package using the same development-version increment rules as [desc](https://desc.r-lib.org/), commit DESCRIPTION and optionally create a Git tag and update README.md.

The action uses Bash, Git and Python 3 (standard library only). These are already available on GitHub-hosted Ubuntu runners; no R, Python setup step or package installation is required. Self-hosted runners must provide these tools. It publishes only to the default branch of the checked-out repository and never force-pushes.

## Usage

~~~yaml
permissions:
  contents: write

steps:
  - uses: actions/checkout@v4
    with:
      ref: main # use your repository's default branch

  - name: Bump dev version
    id: bump
    uses: DanChaltiel/actions/bump-dev-version@v4
    with:
      create-tag: 'true'
      update-readme: 'true'

  - name: Show result
    run: echo "Version ${{ steps.bump.outputs.version }}, bumped ${{ steps.bump.outputs.bumped }}"
~~~

The example targets the future v4 branch; use v3 until v4 is published.

### Inputs

| Input | Default | Description |
| --- | --- | --- |
| `create-tag` | `false` | Create the tag v<version> and publish it atomically with the commit. |
| `update-readme` | `false` | Update matching quoted repository references in README.md. Requires create-tag: true. |

Use the string values 'true' or 'false'. With update-readme enabled, README.md must exist and be tracked. With it disabled, README.md is never required or modified.

For example, the following references to the current repository are updated:

~~~r
pak::pak("DanChaltiel/crosstable", upgrade = "never")
remotes::install_github('DanChaltiel/crosstable@v0.9.0.9009')
~~~

Only a complete quoted repository name, optionally followed by a numeric v-version tag, is replaced. Other arguments, explicit branch/commit references (e.g. @main or @abc123), other repositories, encoding, and line endings are preserved. Matching references anywhere in the README are updated, not just those in the Installation section. A numeric version-like ref is treated as a tag. No match produces a warning.

### Outputs

| Output | Description |
| --- | --- |
| `version` | Resulting DESCRIPTION version. |
| `sha` | Resulting commit SHA, including the existing SHA on a no-op. |
| `bumped` | 'true' if published; 'false' if HEAD was already a bump commit. |

The PKG_NEW_VERSION environment variable remains available for compatibility with v3. A bump adds `.9000` if the fourth version component is absent; otherwise it increments that component and zeroes any following components, matching desc's algorithm. DESCRIPTION must contain a single numeric Version field on one line; only its value is changed.

## Safety and retries

- Check out the repository's named default branch with a clean index and working tree (including untracked, non-ignored files). The local HEAD must equal the remote HEAD; detached checkouts and stale commits are rejected.
- The caller must provide credentials with contents: write and any required permission to push to the protected branch and create tags. The action does not bypass branch protection.
- Use this action only for trusted, validated commits, not untrusted pull request code. The calling workflow is responsible for deciding when to publish. A concurrency group for publishing on the default branch is recommended.
- HEAD commits marked Bump-Dev-Version: true, and the original v3 bump commit messages authored by github-actions[bot], are no-ops. This also covers reruns after a successful bump. A no-op does not add a missing tag or retroactively modify README.
- Only DESCRIPTION and, if enabled, README.md are staged. The new commit and tag are pushed atomically if create-tag is true; no unrelated local tags are pushed. A conflicting remote change or tag causes the push to fail without partially publishing.
- On a failed run, use a fresh checkout before retrying. Do not retry from the locally modified checkout.

## Testing

The integration tests execute the actual Bash and Python scripts against temporary local bare Git repositories. No GitHub token or remote GitHub writes are needed.

```bash
python3 bump-dev-version/tests/test_bump.py
```

The tests cover development-version formats (including extra components), preservation of DESCRIPTION bytes, invalid version fields, bot identity, normal publication, no-op reruns, v3 compatibility, README rewriting, validation and rejected atomic pushes. The GitHub Actions test workflow also runs them on Ubuntu.

## Existing caller

See the [EDCimport workflow](https://github.com/DanChaltiel/EDCimport/blob/main/.github/workflows/bump_dev_version.yaml) for an example of a v3 caller.
