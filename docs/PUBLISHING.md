# Publishing the Sluice beta on GitHub

You need a GitHub account and `git` (`sudo pacman -S git` on Arch; `git --version` to check).
The commands below are already filled in for the GitHub user **Matt-B-007** and a repository called `sluice`.

## 1. Create the empty repository

1. On github.com click **+ > New repository**.
2. Name: `sluice` (or another name; the script in step 3 takes it as a second argument).
3. Description: *Open-source virtual audio mixer for PipeWire on Linux: channels, a Listen and a Broadcast mix, voice effects.*
4. **Public.** Leave "Add a README", ".gitignore" and "license" **unticked**: the project already has them.
5. Click **Create repository**.

## 2. Check the folder before anything leaves your computer

```bash
cd ~/sluice
grep -rIn -i "$USER" --exclude-dir=.venv --exclude-dir=.git . | head     # should print nothing about you
ls                                                                        # no sluice-report*.txt, no *.zip
```

The `.gitignore` already keeps `.venv`, zip files, caches and `sluice-report*.txt` out. A bug report lists your devices and
app names, so never commit one (post it in an issue only after reading it).

## 3. Put your GitHub name in

```bash
tools/set-github-repo.sh Matt-B-007            # or: tools/set-github-repo.sh Matt-B-007 other-repo-name
```

This sets the project links and the address *Settings > Check for updates* asks. It uses GitHub's **list** of releases, because
GitHub's "latest release" address skips pre-releases and every 0.x version is published as one.

## 4. Push the code

```bash
git init -b main
git add .
git status                                # read the list: no .venv, no zip, no report
git commit -m "Sluice 0.9.4 (beta)"
git remote add origin https://github.com/Matt-B-007/Sluice.git
git push -u origin main
```

GitHub does not accept your password for `git push`. Either install the GitHub CLI and sign in once
(`sudo pacman -S github-cli`, then `gh auth login`), or use an SSH key and the address `git@github.com:Matt-B-007/Sluice.git`.

Open the repository's **Actions** tab: the *CI* workflow builds and tests Sluice's Rust programs and runs the script tests. Wait for a green tick before
the next step. If it is red, open it and send me the log (`gh run view <run id> --log-failed | tail -60`, using the run id
from `gh run list --limit 3`).

If the failing step is **System libraries for Qt**, with messages such as `Temporary failure resolving 'archive.ubuntu.com'`,
GitHub's machines could not reach Ubuntu's package servers. That is not a problem with the code: the step already retries,
falls back to another mirror and never fails the run on its own. Re-run the failed jobs later with
`gh run rerun <run id> --failed`. Do not tag until every test job is green.

## 5. Publish the beta release

```bash
git tag v0.9.4
git push origin v0.9.4
```

The *Release* workflow checks that the tag matches the version in the code, builds the package, writes the release notes
from `CHANGELOG.md`, and attaches the files, including the checksum that the in-app updater needs, to a new release titled **Sluice 0.9.4 (beta)** and marked **Pre-release**. It stops with a message if `CHANGELOG.md` has no `## 0.9.4` section. It also records a build attestation (a signed statement from GitHub of which commit and workflow built each file), which
anyone can check with `gh attestation verify sluice-v0.9.4.zip --repo Matt-B-007/Sluice`. Find the release under **Releases** on the
repository page. People install from the zip attached to it (`sluice-v0.9.4.zip`, with `sluice-v0.9.4.zip.sha256` beside it), then run `./install.sh`.

Edit the release on the website if you like, for example to add a line such as: *Beta: it works on one CachyOS system with an
Elgato Wave XLR; please report anything else with `sluice --report`.*

## 6. Settings worth turning on (repository **Settings**)

- **General > Topics**: `pipewire`, `audio`, `mixer`, `linux`, `voicemeeter`, `pyside6`, `obs`.
- **General > Features**: tick **Issues** (bug reports then use the template that asks for `sluice --report`) and
  **Discussions** if you want a place for questions.
- **General > Social preview**: upload `docs/screenshot.png`.
- **Branches**: add a rule for `main` that requires the *CI* check to pass before merging, once other people contribute.

## 7. Releasing the next version

1. Change `version` in `pyproject.toml` and `__version__` in `sluice/__init__.py` (they must match). The Rust crate
   (`rust/sluice_dsp`) keeps its own version: change it only when the Rust code changes.
2. Add a section at the top of `CHANGELOG.md` headed exactly `## 0.10.3` (use the new version). It becomes the GitHub release
   notes, the window people see after updating, and what *Settings > Check for updates* shows, so write it for users: what they
   can do now and what changed for them. Then put its newest sections in the package: `python3 tools/check-version.py --write-changelog`.
3. Update the "What's new in ..." section at the top of `README.md` to the new version.
4. Run `bash scripts/check.sh`: it fails if the changelog copy differs, if the newest changelog section is not this
   version, or if the README's "What's new" heading is for another version.
5. Commit, push, wait for the green tick, then tag (the safe way to do this is below).

The release is then titled "Sluice 0.10.3 (beta)" (tag `v0.10.3`) with its `.sha256` file; people who turned on
*Update automatically* or press *Update now* get it from there. The updater only works for copies installed from the
release zip, not for a git checkout.

### Putting a new version into your clone safely

The release zip is applied over your clone with `rsync`. Two mistakes cost a lot of time once, so follow these rules:

- **Never use `rsync --delete` unless the folder was just checked.** If `cd` failed, `--delete` runs in the wrong folder and
  removes files there. Chain every step with `; and` (fish) or `&&` (bash), and test that the folder is the clone first
  (`test -f ~/Sluice/pyproject.toml`).
- **Make sure the clone is current before applying the zip.** A clone that is behind makes the push fail, and a forced push
  would throw away the newer commits. Use `git fetch; and git status` first, and fix a stale clone with
  `git reset --hard origin/main` before copying the new files in. Never force-push.

```fish
cd ~/Sluice; and test -f pyproject.toml; and git fetch; and git status -sb
# if it says "behind", bring it up to date first:  git reset --hard origin/main
mkdir -p /tmp/sluice-new; and unzip -oq ~/Downloads/sluice-v0.10.3.zip -d /tmp/sluice-new
rsync -a --dry-run --itemize-changes /tmp/sluice-new/sluice/ ~/Sluice/ | head -40     # read it; add --delete only if the list is right
rsync -a /tmp/sluice-new/sluice/ ~/Sluice/; and git add -A; and git status -sb
git commit -m "Sluice 0.10.3 (beta)"; and git tag v0.10.3; and git push; and git push origin v0.10.3
```

The zip unpacks into a folder called `sluice`: check its name with `ls /tmp/sluice-new` before the `rsync` lines.
The Rust crate, the tests and the docs are part of the zip, so the dry run lists them too.

While the version starts with `0.`, every release is marked as a pre-release. When you decide it is ready, release `1.0.0`
(the workflow then publishes a normal release).

## 8. The Arch package (AUR)

The package's recipe is in this repository, in `packaging/aur/PKGBUILD`. It builds Sluice and its audio engine from a
published release's zip, with Arch's own Qt and Rust (0.15.0-beta.17: Sluice's two Rust programs, no Python), and installs
the applications-menu entry and the icons.
A copy installed this way does not update itself: Sluice tells the person to update with their AUR helper.

**Once, to set it up** (on your Arch or CachyOS computer):

1. Make an account on <https://aur.archlinux.org>, and add your SSH public key in *My Account* (the AUR pushes over SSH).
2. Search the AUR for `sluice` to make sure the name is free. If it is taken, pick another name and change `pkgname=`
   in the PKGBUILD (and the README's install line).
3. Clone the empty package: `git clone ssh://aur@aur.archlinux.org/sluice.git ~/aur/sluice`

**For each release** (after the release workflow has published it on GitHub):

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

`tools/aur-update.sh` downloads the release's checksum file and its signature, checks the signature against Sluice's two
public keys (as the updater does), and puts the checksum, the tag and the version into the PKGBUILD. It refuses a
release whose signature is not good. Commit the PKGBUILD it changed in this repository too, so the two stay the same.

The package's version drops the dashes (`0.15.0-beta.12` is `0.15.0beta12`), so pacman sorts a test version before the
release it leads to.

## Later

A Flatpak would bring Sluice to every distribution's software centre, though Sluice's own PipeWire connection and virtual
devices need permissions a Flatpak normally does not have.
