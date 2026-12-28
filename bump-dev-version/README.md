# bump-dev-version

Increment the development version of an R package, commit DESCRIPTION and optionally create a Git tag and update README.md.

The action uses Bash, Git and Python 3 (standard library only). These are already available on GitHub-hosted Ubuntu runners; no R, Python setup step or package installation is required. Self-hosted runners must provide these tools. It publishes only to the default branch of the checked-out repository and never force-pushes.

## Usage

Add the following to a job that runs after your package checks have passed:

~~~yaml
runs-on: ubuntu-latest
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

### Inputs

| Input | Default | Description |
| --- | --- | --- |
| `create-tag` | `false` | Create the tag `v<version>` and publish it atomically with the commit. |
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

A bump completes versions with fewer than three components using zeros and adds `.9000` if the fourth component is absent; otherwise it increments the last component. Callers migrating from v3 should use the `version` output instead of the former `PKG_NEW_VERSION` environment variable. DESCRIPTION must contain a single numeric Version field on one line; only its value is changed.

## Optional: build a pkgdown site after the bump

Use the `sha` output to build the site from the exact resulting commit, rather than checking out the latest state of the default branch. For example, expose the action's SHA as a job output and pass it to a reusable pkgdown workflow:

~~~yaml
jobs:
  update_version:
    # Run only after successful checks of the intended default-branch commit.
    runs-on: ubuntu-latest
    permissions:
      contents: write
    outputs:
      sha: ${{ steps.bump.outputs.sha }}
    steps:
      - uses: actions/checkout@v4
        with:
          ref: main
      - name: Bump dev version
        id: bump
        uses: DanChaltiel/actions/bump-dev-version@v4
        with:
          create-tag: 'true'
          update-readme: 'true'

  pkgdown:
    needs: update_version
    if: needs.update_version.outputs.sha != ''
    permissions:
      contents: write
    uses: ./.github/workflows/pkgdown.yaml
    with:
      sha: ${{ needs.update_version.outputs.sha }}
~~~

In `.github/workflows/pkgdown.yaml`, declare the SHA input and use it in the checkout step of your existing pkgdown job:

~~~yaml
on:
  workflow_call:
    inputs:
      sha:
        required: true
        type: string

jobs:
  pkgdown:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ inputs.sha }}
      # Continue with your existing pkgdown setup, build and deployment.
~~~

The `sha` output is also available when HEAD has already been bumped, allowing the site to be rebuilt without incrementing the version again. If you only want to build after a new bump, expose the `bumped` output at job level and use it in the downstream job condition.

For automated publication, verify that the checked-out commit is still the validated default-branch commit before invoking the bump action. Before deploying the site, check that its SHA still matches the remote default branch to avoid publishing stale documentation. The snippets above illustrate SHA propagation, not a complete publication workflow. See [crosstable's workflows](https://github.com/DanChaltiel/crosstable/tree/main/.github/workflows) for a package-specific example once migrated to v4.

## Safety and retries

- Check out the repository's named default branch with a clean index and working tree (including untracked, non-ignored files). The local HEAD must equal the remote HEAD; detached checkouts and stale commits are rejected.
- The caller must provide credentials with contents: write and any required permission to push to the protected branch and create tags. The action does not bypass branch protection.
- Use this action only for trusted, validated commits, not untrusted pull request code. The calling workflow is responsible for deciding when to publish. A concurrency group for publishing on the default branch is recommended.
- HEAD commits marked `Bump-Dev-Version: true` are no-ops, including reruns after a successful v4 bump. Legacy v3 commits are not recognized, so the first v4 run may perform an extra bump. A no-op does not add a missing tag or retroactively modify README.
- Only DESCRIPTION and, if enabled, README.md are staged. The new commit and tag are pushed atomically if create-tag is true; no unrelated local tags are pushed. A conflicting remote change or tag causes the push to fail without partially publishing.
- On a failed run, use a fresh checkout before retrying. Do not retry from the locally modified checkout.

## Testing

The integration tests execute the actual Bash and Python scripts against temporary local bare Git repositories. No GitHub token or remote GitHub writes are needed.

```bash
python3 bump-dev-version/tests/test_bump.py
```

The tests cover development-version formats (including extra components), preservation of DESCRIPTION bytes, invalid version fields, bot identity, normal publication, no-op reruns, README rewriting, validation and rejected atomic pushes. The GitHub Actions test workflow also runs them on Ubuntu for pull requests targeting v4.

## Existing caller

See the [EDCimport workflow](https://github.com/DanChaltiel/EDCimport/blob/main/.github/workflows/bump_dev_version.yaml) for an example of a v3 caller.
