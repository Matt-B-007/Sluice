# Making a Sluice release

Releases are published from GitHub Releases only; no build output is committed to git. One release changes one thing:
a first-time clean-up by a code checker, or a refactor, goes out on its own, never mixed with behaviour changes.
(0.15.0-beta.29: this file also holds what docs/PUBLISHING.md said: the repository is set up, so only the parts used for
every release stayed.)

## 1. Set the version

```bash
bash tools/release.sh --set 0.12.7
```

This writes the version into `sluice/__init__.py` (the one place it is written), adds a heading to the changelog and
replaces the README's "What's new" section. Then fill those in:

- `CHANGELOG.md`: the version heading, a one-line summary, then bullets with a **bold lead** that say what changed and why.
  It becomes the GitHub release notes and what Sluice shows under *Help › What's new*, so write it for users. Parts for
  developers go under a heading that starts **Tests**, **Under the hood**, **For developers**, **Code** or **Checks**:
  What's new leaves those out. Then `python3 tools/check-version.py --write-changelog` writes `sluice/data/CHANGELOG.md`,
  the newest sections Sluice carries.
- `README.md`: exactly one `## What's new in X` section, and at most one `### In beta.N` (a test checks this).

The engine crate (`rust/sluice_dsp`) keeps its own version: change it only when the engine changes.

## 2. Run every check

```bash
bash scripts/check.sh
```

It runs exactly what GitHub runs, in the same order: the shell scripts, the developer tools' Python, the version files,
the three Rust crates (the engine, the command line, the window, drawn in every look) and the script tests. It lists any
missing tool with the command that installs it (exit code 3). Nothing is released unless it ends with *All checks
passed* (exit code 0).

## 3. Publish

The source is published with StowLock. Type the version (for example `v0.12.7`) in StowLock's Version box yourself.
StowLock runs `scripts/check.sh` on the computer before pushing, then pushes and tags.

The tag starts `.github/workflows/release.yml`. It runs the same checks again (`scripts/check.sh shell python release`,
which also confirms the tag matches the version and is newer than every release), builds the zip from the tagged commit,
signs its checksums, creates a **draft** release, uploads the zip, `SHA256SUMS` and the signatures, checks that they
arrived, and only then publishes. A version with a hyphen (`0.13.0-beta.1`) is published as a test version (a
pre-release), which only people on the Beta channel are offered.

If the workflow fails, its last step says whether it left a draft release (or, when started by hand, a tag) behind, and
the command to delete it. Delete it before trying again.

If the failing step is **System libraries for Qt**, with messages such as `Temporary failure resolving
'archive.ubuntu.com'`, GitHub's machines could not reach Ubuntu's package servers: not a problem with the code. Re-run the
failed jobs later with `gh run rerun <run id> --failed`. To read a failure: `gh run view <run id> --log-failed | tail -60`,
with the run id from `gh run list --limit 3`.

## Checksums and signatures

Every release has `SHA256SUMS` (and the older name, `sluice-v<version>.zip.sha256`), each with a minisign signature
(`.minisig`). An installed Sluice checks the signature against both of its public keys, the primary one (kept as the
repository's `MINISIGN_SECRET_KEY` secret) and the offline backup, and accepts a signature from either. A release with no
good signature is not offered.

## Putting a new version into your clone safely

The release zip is applied over a clone with `rsync`. Two mistakes cost a lot of time once, so:

- **Never use `rsync --delete` unless the folder was just checked.** If `cd` failed, `--delete` runs in the wrong folder.
  Chain every step with `; and` (fish) or `&&` (bash), and test that the folder is the clone first
  (`test -f ~/Sluice/sluice/__init__.py`).
- **Make sure the clone is current first.** A clone that is behind makes the push fail, and a forced push would throw
  away the newer commits. Run `git fetch; and git status` first, and fix a stale clone with `git reset --hard
  origin/main`. Never force-push.

```fish
cd ~/Sluice; and test -f sluice/__init__.py; and git fetch; and git status -sb
mkdir -p /tmp/sluice-new; and unzip -oq ~/Downloads/sluice-v0.12.7.zip -d /tmp/sluice-new
rsync -a --dry-run --itemize-changes /tmp/sluice-new/sluice/ ~/Sluice/ | head -40
rsync -a /tmp/sluice-new/sluice/ ~/Sluice/; and git add -A; and git status -sb
```

The zip unpacks into a folder called `sluice`: check its name with `ls /tmp/sluice-new` before the `rsync` lines.

## The Arch package (AUR)

The recipe is `packaging/aur/PKGBUILD`. It builds Sluice from a published release's zip with Arch's own Qt and Rust, and
installs the applications-menu entry and the icons. A copy installed this way does not update itself: Sluice tells the
person to update with their AUR helper.

Once: an account on <https://aur.archlinux.org> with your SSH public key, then
`git clone ssh://aur@aur.archlinux.org/sluice.git ~/aur/sluice`.

For each release, after the release workflow has published it:

```bash
cd ~/Sluice                                     # this repository, at the release's commit
bash tools/aur-update.sh v0.15.0-beta.12        # the release's tag
cp packaging/aur/PKGBUILD packaging/aur/.SRCINFO ~/aur/sluice/
cd ~/aur/sluice
makepkg -si                                     # builds and installs it here first: check that Sluice starts
git add PKGBUILD .SRCINFO
git commit -m "Update to 0.15.0beta12"
git push
```

`tools/aur-update.sh` downloads the release's checksums and their signature, checks the signature against Sluice's two
public keys, and puts the checksum, the tag and the version into the PKGBUILD; it refuses a release whose signature is not
good. Commit the PKGBUILD it changed in this repository too. The package's version drops the dashes (`0.15.0-beta.12` is
`0.15.0beta12`), so pacman sorts a test version before the release it leads to.
