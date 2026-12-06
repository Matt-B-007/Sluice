# SPDX-License-Identifier: GPL-3.0-or-later
"""Install a newer Sluice release in place, without downloading and unpacking a zip by hand.

How it works, and what it will never do:

* It only runs when you ask (Settings > Check for updates > Update now) or when you switched on *Update automatically*.
* It downloads the release zip and its ``.sha256`` file from the release page, over https, and refuses to go on unless
  the zip matches the checksum. (That catches a damaged or cut-off download. It cannot catch a release that was
  tampered with on GitHub itself: the checksum comes from the same place.)
* It unpacks into ``.update/`` inside the Sluice folder, never outside it, and refuses archives with absolute paths,
  ``..``, links, or an unreasonable size.
* Before touching anything it starts the new code once in a separate process to see that it imports, and that its
  version is the one the release promised.
* It swaps the program files (the folders and files that the release contains) and keeps the old ones in ``.previous/``.
  Your ``.venv``, your settings and everything else in the folder are not touched.
* The swap is done when Sluice closes or restarts, never while it runs, so a running Sluice never loads half of each
  version. *Go back to the previous version* (or ``sluice --rollback``) puts the old files back.

A copy of Sluice that is a git checkout, or that sits in a folder you cannot write to, is never changed: it is
updated with ``git pull`` or the way you installed it.
"""

from __future__ import annotations

import json
import logging
import os
import re
import shutil
import stat
import subprocess
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from typing import Callable, Optional

log = logging.getLogger("sluice.update_install")

WORK = ".update"  # where a downloaded release waits (inside the Sluice folder: same disk, so renames are instant)
PREVIOUS = ".previous"  # the files of the version before the last update
READY = "ready.json"
PROTECTED = {".venv", ".git", WORK, PREVIOUS, "sluice.egg-info"}  # never replaced, never removed
MAX_ZIP_BYTES = 100 * 1024 * 1024
MAX_UNPACKED_BYTES = 300 * 1024 * 1024
MAX_FILES = 5000
TRUSTED_HOST = "github.com"
CHECK_SECONDS = 180

# What the new code must be able to do before it is allowed to replace the old: import its main parts from its own folder.
_CHECK = (
    "import os, sys\n"
    "tree, root = os.path.realpath(sys.argv[1]), os.path.realpath(sys.argv[2])\n"
    # An editable install (pip install -e) lets the *installed* folder answer for sluice's submodules and adds it to
    # sys.path: switch both off, so that only the downloaded code can satisfy these imports.
    "sys.meta_path[:] = [f for f in sys.meta_path if 'editable' not in (getattr(f, '__module__', '') + repr(f)).lower()]\n"
    "sys.path[:] = [p for p in sys.path if os.path.realpath(p or '.') != root]\n"
    "sys.path.insert(0, tree)\n"
    # only modules every version has (0.11.6 renamed updates to update_check: naming it here would refuse older and newer versions)
    "import sluice, sluice.engine, sluice.model, sluice.ui\n"
    "for name, module in list(sys.modules.items()):\n"
    "    where = getattr(module, '__file__', None)\n"
    "    if (name == 'sluice' or name.startswith('sluice.')) and where:\n"
    "        assert os.path.realpath(where).startswith(tree + os.sep), (name, where)\n"
    "print(sluice.__version__)\n"
)


class UpdateError(Exception):
    """Something went wrong; the message is meant to be shown to the user. Sluice itself is left as it was."""


# ----------------------------------------------------------------------------------------------- where and whether
def install_root(package_file: Optional[str] = None) -> Optional[Path]:
    """The Sluice folder (the one with pyproject.toml and install.sh), or None if this is not such an install."""
    package = Path(package_file or __file__).resolve().parent
    root = package.parent
    if package.name != "sluice" or not (root / "pyproject.toml").is_file() or not (root / "install.sh").is_file():
        return None
    return root


SYSTEM_PREFIXES = ("/usr/lib/", "/usr/lib64/", "/usr/local/lib/", "/usr/share/")


def system_package(package_file: Optional[str] = None) -> bool:
    """0.15.0-beta.12: installed by the system's package manager (the Arch package from the AUR puts Sluice in /usr)."""
    where = str(Path(package_file or __file__).resolve())
    return where.startswith(SYSTEM_PREFIXES)


def unavailable_reason(root: Optional[Path], package_file: Optional[str] = None) -> str:
    """Why this copy cannot update itself, or '' when it can."""
    if root is None and system_package(package_file):
        return (
            "Sluice was installed with your system's package manager, so it is updated there with the rest of your system: "
            "on Arch, with your AUR helper (for example: yay -Syu, or paru -Syu)."
        )
    if root is None:
        return (
            "This copy of Sluice was not installed from the release zip (there is no Sluice folder next to its code), "
            "so it cannot replace itself. Update it the way you installed it."
        )
    if (root / ".git").exists():
        return "This copy is a git checkout. Update it with: git pull"
    if not os.access(root, os.W_OK):
        return f"Sluice cannot write to its own folder ({root}), so it cannot update itself there."
    return ""


def offer_problem(root: Optional[Path], result) -> str:
    """Why this release cannot be installed automatically, or '' when it can (``result`` is an update_check.UpdateResult)."""
    reason = unavailable_reason(root)
    if reason:
        return reason
    if not (getattr(result, "zip_url", "") and getattr(result, "checksum_url", "")):
        return "This release does not include the zip and its checksum file, so it has to be downloaded by hand."
    return ""


def disk_version(folder: Path) -> str:
    """The version written in ``folder/sluice/__init__.py``, read as text (nothing is imported)."""
    try:
        text = (folder / "sluice" / "__init__.py").read_text(encoding="utf-8")
    except OSError:
        return ""
    match = re.search(r'__version__\s*=\s*"([^"]+)"', text)
    return match.group(1) if match else ""


def _newer(a: str, b: str) -> bool:
    from .update_check import is_newer

    return is_newer(a, b)


# -------------------------------------------------------------------------------------------------------- downloading
class _HttpsOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.lower().startswith("https://"):
            raise urllib.error.URLError("the download was redirected to an address that is not https")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _open(url: str, timeout: float):
    if not url.lower().startswith("https://"):
        raise UpdateError("The download address must start with https://")
    from . import __version__

    opener = urllib.request.build_opener(_HttpsOnly)
    return opener.open(urllib.request.Request(url, headers={"User-Agent": f"sluice/{__version__}"}), timeout=timeout)


def fetch_text(url: str, timeout: float = 20.0) -> str:
    with _open(url, timeout) as response:
        return response.read(4096).decode("utf-8", "replace")


def download(url: str, dest: Path, progress: Optional[Callable[[int, int], None]] = None, timeout: float = 20.0) -> None:
    """Save ``url`` to ``dest``; ``progress(done, total)`` is called as it goes (total is 0 when unknown)."""
    with _open(url, timeout) as response, open(dest, "wb") as out:
        total = int(response.headers.get("Content-Length") or 0)
        if total > MAX_ZIP_BYTES:
            raise UpdateError("The download is larger than a Sluice release should ever be, so it was not fetched.")
        done = 0
        while True:
            chunk = response.read(64 * 1024)
            if not chunk:
                break
            done += len(chunk)
            if done > MAX_ZIP_BYTES:
                raise UpdateError("The download is larger than a Sluice release should ever be, so it was stopped.")
            out.write(chunk)
            if progress:
                progress(done, total)


def sha256_of(path: Path) -> str:
    from . import service

    if service.rust() is not None:  # 0.15.0-beta.15: in the service (without holding up the window)
        return service.rust().sha256_file(str(path))
    import hashlib

    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def parse_checksum(text: str, filename: str) -> str:
    """The hash from a ``sha256sum`` file (``<hash>  <name>``), or a bare hash. '' when it cannot be trusted."""
    from . import service

    if service.rust() is not None:  # 0.15.0-beta.15: in the service
        return service.rust().parse_checksum(text, filename)
    for line in text.splitlines():
        parts = line.strip().split(None, 1)
        if not parts or not re.fullmatch(r"[0-9a-fA-F]{64}", parts[0]):
            continue
        if len(parts) == 2 and os.path.basename(parts[1].strip().lstrip("*")) != filename:
            continue  # a line for another file
        return parts[0].lower()
    return ""


def _check_url(url: str) -> None:
    if not url.lower().startswith("https://"):
        raise UpdateError("The download address must start with https://")
    host = url.split("/", 3)[2].lower()
    if host != TRUSTED_HOST and not os.environ.get("SLUICE_UPDATE_URL"):
        raise UpdateError(f"Updates are only downloaded from {TRUSTED_HOST}; this release points to {host}.")


# --------------------------------------------------------------------------------------------------------- unpacking
def extract(zip_path: Path, dest: Path) -> Path:
    """Unpack the release zip safely into ``dest`` and return the folder that holds ``pyproject.toml``."""
    try:
        archive = zipfile.ZipFile(zip_path)
    except zipfile.BadZipFile as exc:
        raise UpdateError("The downloaded file is not a valid zip.") from exc
    with archive:
        infos = archive.infolist()
        if not infos or len(infos) > MAX_FILES:
            raise UpdateError("The downloaded zip is empty or has an unreasonable number of files.")
        if sum(i.file_size for i in infos) > MAX_UNPACKED_BYTES:
            raise UpdateError("The downloaded zip would unpack to an unreasonable size.")
        names = []
        for info in infos:
            name = info.filename
            parts = name.split("/")
            if name.startswith("/") or "\\" in name or ".." in parts or re.match(r"^[A-Za-z]:", name):
                raise UpdateError(f"The downloaded zip contains an unsafe path ({name!r}).")
            if (info.external_attr >> 16) & 0o170000 == stat.S_IFLNK:
                raise UpdateError(f"The downloaded zip contains a link ({name!r}), which a release never does.")
            names.append(name)
        tops = {n.split("/", 1)[0] for n in names}
        strip = len(tops) == 1 and all("/" in n for n in names)  # one folder around everything (git archive --prefix)
        dest.mkdir(parents=True, exist_ok=True)
        base = dest.resolve()
        for info in infos:
            relative = info.filename.split("/", 1)[1] if strip else info.filename
            if not relative:
                continue
            target = (base / relative).resolve()
            if base not in target.parents and target != base:
                raise UpdateError(f"The downloaded zip tries to write outside its folder ({info.filename!r}).")
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info) as source, open(target, "wb") as out:
                shutil.copyfileobj(source, out)
            mode = (info.external_attr >> 16) & 0o777
            os.chmod(target, 0o755 if mode & 0o111 else 0o644)
    return dest


def check_tree(tree: Path, expected: str) -> None:
    """The unpacked release must look like Sluice and carry the version the release page promised."""
    for needed in ("pyproject.toml", "install.sh", "sluice/__init__.py"):
        if not (tree / needed).is_file():
            raise UpdateError(f"The downloaded release is missing {needed}, so it was not installed.")
    found = disk_version(tree)
    if found != expected.lstrip("vV"):
        raise UpdateError(f"The download says it is version {found or 'unknown'}, not {expected}, so it was not installed.")


def dependencies(pyproject_text: str) -> list:
    """The ``dependencies = [...]`` of a pyproject.toml (the runtime ones, not the optional ones)."""
    match = re.search(r"^dependencies\s*=\s*\[(.*?)\]", pyproject_text, re.S | re.M)
    return re.findall(r'"([^"]+)"', match.group(1)) if match else []


def _install_dependencies(root: Path, tree: Path, run: Callable) -> None:
    def read(folder: Path) -> list:
        try:
            return dependencies((folder / "pyproject.toml").read_text(encoding="utf-8"))
        except OSError:
            return []

    wanted, have = read(tree), read(root)
    if not wanted or set(wanted) == set(have):
        return
    log.info("the new version needs other packages: %s", wanted)
    try:
        done = run(
            [sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", *wanted],
            capture_output=True,
            text=True,
            timeout=900,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise UpdateError(f"The new version needs packages that could not be installed ({exc}). Sluice is unchanged.") from exc
    if done.returncode != 0:
        tail = (done.stderr or done.stdout or "").strip().splitlines()[-3:]
        raise UpdateError("The new version needs packages that could not be installed. Sluice is unchanged.\n" + "\n".join(tail))


# ---------------------------------------------------------------------------------------------------------- staging
def staged(root: Path) -> Optional[dict]:
    """The downloaded and verified release waiting to be installed, or None."""
    try:
        data = json.loads((root / WORK / READY).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("version"), str) or not (root / WORK / "tree").is_dir():
        return None
    return data


def discard_staged(root: Path) -> None:
    shutil.rmtree(root / WORK, ignore_errors=True)


def _check_signature(result, checksum_text: str, fetch_text: Callable) -> None:
    """0.13.1 (House Standard): the checksum file must carry a good minisign signature from one of Sluice's two keys. A
    signature that is there but wrong always stops the update; a missing one does too once signing.REQUIRE_SIGNATURE is on."""
    from . import signing

    url = getattr(result, "signature_url", "")
    if not url:
        if signing.REQUIRE_SIGNATURE:
            raise UpdateError("This release is not signed, so Sluice will not install it. Try again later.")
        log.info("the release has no signature yet; accepted (signatures are required from the next release)")
        return
    _check_url(url)
    try:
        signature = fetch_text(url)
    except UpdateError:
        raise
    except Exception as exc:
        raise UpdateError(f"Could not download the signature: {exc}") from exc
    if not signing.available() and not signing.REQUIRE_SIGNATURE:
        log.warning("the cryptography package is missing, so the signature was not checked")
        return
    try:
        who = signing.verify(checksum_text.encode("utf-8"), signature)
    except signing.SignatureError as exc:
        raise UpdateError(f"The release's signature is not valid ({exc}). Nothing was downloaded or installed.") from exc
    log.info("the release's checksum file is signed with Sluice's %s key", who)


def stage(
    result,
    root: Path,
    progress: Optional[Callable[[int, int], None]] = None,
    fetch_text: Callable = fetch_text,
    download: Callable = download,
    run: Optional[Callable] = None,
) -> str:
    """Download, verify and unpack the release in ``result`` (an update_check.UpdateResult) into ``root/.update``.

    Nothing of the running Sluice is changed. Returns the version. Raises UpdateError with a readable message."""
    run = run or subprocess.run
    problem = offer_problem(root, result)
    if problem:
        raise UpdateError(problem)
    version = result.latest.lstrip("vV")
    current = disk_version(root)
    if current and not _newer(version, current):
        raise UpdateError(f"Sluice {current} is already installed here.")
    waiting = staged(root)
    if waiting and waiting["version"] == version:
        return version  # downloaded earlier (for example by the automatic update); nothing more to fetch
    _check_url(result.zip_url)
    _check_url(result.checksum_url)
    name = os.path.basename(result.zip_url.split("?", 1)[0])
    work = root / WORK
    shutil.rmtree(work, ignore_errors=True)
    try:
        work.mkdir()
        try:
            text = fetch_text(result.checksum_url)
        except UpdateError:
            raise
        except Exception as exc:
            raise UpdateError(f"Could not download the checksum file: {exc}") from exc
        _check_signature(result, text, fetch_text)
        wanted = parse_checksum(text, name)
        if not wanted:
            raise UpdateError("The checksum file for this release could not be read, so it was not downloaded.")
        archive = work / name
        try:
            download(result.zip_url, archive, progress)
        except UpdateError:
            raise
        except Exception as exc:
            raise UpdateError(f"Could not download the update: {exc}") from exc
        if sha256_of(archive) != wanted:
            raise UpdateError(
                "The downloaded file does not match its checksum (it is damaged or incomplete). Nothing was installed."
            )
        tree = extract(archive, work / "tree")
        archive.unlink()
        check_tree(tree, version)
        _install_dependencies(root, tree, run)
        (work / READY).write_text(json.dumps({"version": version, "sha256": wanted, "name": name}), encoding="utf-8")
    except BaseException:
        shutil.rmtree(work, ignore_errors=True)
        raise
    log.info("update %s downloaded and verified", version)
    return version


# ----------------------------------------------------------------------------------------------------- the swap itself
def _verify_new_code(tree: Path, root: Path, expected: str, run: Callable) -> None:
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME")}
    env.setdefault("QT_QPA_PLATFORM", "offscreen")
    try:
        done = run(
            [sys.executable, "-I", "-c", _CHECK, str(tree.resolve()), str(root.resolve())],
            capture_output=True,
            text=True,
            timeout=CHECK_SECONDS,
            env=env,
            cwd=str(tree),
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise UpdateError(f"The new version could not be tried out ({exc}), so it was not installed.") from exc
    if done.returncode != 0 or done.stdout.strip().splitlines()[-1:] != [expected]:
        tail = (done.stderr or done.stdout or "").strip().splitlines()[-3:]
        raise UpdateError(
            "The new version did not start properly when tried, so it was not installed. Sluice is unchanged.\n" + "\n".join(tail)
        )
    if (tree / "sluice" / "selftest.py").is_file():  # 0.13.1 (House Standard): the new version's own quick self-test too
        code = "import sys; sys.path.insert(0, sys.argv[1]); from sluice.selftest import quick; raise SystemExit(quick())"
        try:
            done = run(
                [sys.executable, "-I", "-c", code, str(tree.resolve())],
                capture_output=True,
                text=True,
                timeout=CHECK_SECONDS,
                env=env,
                cwd=str(tree),
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise UpdateError(f"The new version's self-test could not run ({exc}), so it was not installed.") from exc
        if done.returncode != 0:
            tail = (done.stdout or done.stderr or "").strip().splitlines()[-2:]
            raise UpdateError(
                "The new version failed its own self-test, so it was not installed. Sluice is unchanged.\n" + "\n".join(tail)
            )


def _remove(path: Path) -> None:
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.exists():
        shutil.rmtree(path)


def _restore(root: Path, previous: Path, moved: list, added: list) -> None:
    for name in added:
        if (root / name).exists() or (root / name).is_symlink():
            _remove(root / name)
    for name in moved:
        saved = previous / name
        if saved.exists() or saved.is_symlink():
            if (root / name).exists() or (root / name).is_symlink():
                _remove(root / name)
            os.replace(saved, root / name)


def apply_staged(root: Path, run: Optional[Callable] = None) -> Optional[str]:
    """Install the release waiting in ``root/.update`` and keep the old files in ``root/.previous``.

    Returns the new version, or None when nothing was waiting. Raises UpdateError (and leaves the old files in place)
    when it cannot. Call it only when Sluice is closing or about to restart."""
    run = run or subprocess.run
    waiting = staged(root)
    if waiting is None:
        return None
    tree = root / WORK / "tree"
    version = waiting["version"]
    current = disk_version(root)
    if disk_version(tree) != version or (current and not _newer(version, current)):
        discard_staged(root)  # stale: already installed, or not what it claims
        return None
    try:
        _verify_new_code(tree, root, version, run)
    except UpdateError:
        discard_staged(root)
        raise
    names = sorted(n for n in os.listdir(tree) if n not in PROTECTED)
    moved = [n for n in names if (root / n).exists() or (root / n).is_symlink()]
    added = [n for n in names if n not in moved]
    previous = root / PREVIOUS
    shutil.rmtree(previous, ignore_errors=True)
    previous.mkdir()
    (previous / "manifest.json").write_text(
        json.dumps({"version": current, "moved": moved, "added": added, "installed": version}), encoding="utf-8"
    )
    try:
        for name in names:
            if name in moved:
                os.replace(root / name, previous / name)
            os.replace(tree / name, root / name)
    except Exception as exc:
        log.warning("the update failed half-way (%s); putting the old files back", exc)
        try:
            _restore(root, previous, moved, added)
        except Exception:
            log.exception("could not put the old files back")
            raise UpdateError(
                f"The update failed and the old files could not be fully restored ({exc}). "
                f"Unpack the release zip by hand; your settings are not affected."
            ) from exc
        raise UpdateError(f"The update could not be installed ({exc}). Sluice is as it was.") from exc
    discard_staged(root)
    log.info("updated %s -> %s", current, version)
    return version


def apply_staged_quietly() -> Optional[str]:
    """Used when Sluice closes: install a waiting update if there is one; log, never raise."""
    try:
        root = install_root()
        if root is None or unavailable_reason(root):
            return None
        return apply_staged(root)
    except Exception as exc:
        log.warning("could not install the waiting update: %s", exc)
        return None


# ------------------------------------------------------------------------------------------------------ going back
def previous_version(root: Optional[Path]) -> str:
    """The version that *Go back* would restore, or '' when there is nothing to go back to."""
    if root is None:
        return ""
    try:
        data = json.loads((root / PREVIOUS / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    if not isinstance(data, dict) or not data.get("moved"):
        return ""
    return str(data.get("version") or "an earlier version")


def rollback(root: Path) -> str:
    """Put the files of the version before the last update back. Returns that version."""
    version = previous_version(root)
    if not version:
        raise UpdateError("There is no earlier version to go back to.")
    reason = unavailable_reason(root)
    if reason:
        raise UpdateError(reason)
    previous = root / PREVIOUS
    data = json.loads((previous / "manifest.json").read_text(encoding="utf-8"))
    try:
        _restore(root, previous, list(data.get("moved", [])), list(data.get("added", [])))
    except Exception as exc:
        raise UpdateError(f"Could not go back to the earlier version ({exc}).") from exc
    from . import engine_install

    put_back = engine_install.restore_saved(previous)  # 0.15.0: the engine the earlier version came with, too
    if put_back:
        log.info("put back the earlier audio engine: %s", put_back)
    shutil.rmtree(previous, ignore_errors=True)
    discard_staged(root)
    log.info("went back to %s", version)
    return version


# ----------------------------------------------------------------------------- the audio engine (0.11.6; 0.15.0)
def venv_for(python: str, root: Optional[Path] = None, prefix: Optional[str] = None, base: Optional[str] = None) -> Path:
    """The environment Sluice runs in, as maturin must be told it (VIRTUAL_ENV). 0.11.7: never follow the link a venv's python is
    (``.venv/bin/python`` is usually a link to ``/usr/bin/python``): following it named ``/usr``, where there is no pip."""
    prefix = sys.prefix if prefix is None else prefix
    base = getattr(sys, "base_prefix", prefix) if base is None else base
    if prefix and prefix != base:  # running inside a venv: Python knows which
        return Path(prefix)
    if root is not None and (root / ".venv" / "bin" / "python").exists():
        return root / ".venv"
    return Path(os.path.abspath(python)).parent.parent  # the folder above bin/, the link itself left alone


def rebuild_state_path() -> Optional[Path]:
    try:
        from .logs import log_path

        return log_path().parent / "engine-rebuild.json"
    except Exception:  # no log folder: nothing remembered
        return None


def remember_rebuild(result: str, path: Optional[Path] = None, when: Optional[float] = None, how: str = "built here") -> None:
    """Keep the last time the engine was put in for the bug report: when, "ok" or what went wrong, and how (0.15.0-beta.14:
    "installed ready-built" as well as "built here")."""
    import time

    path = path or rebuild_state_path()
    if path is None:
        return
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"at": time.time() if when is None else when, "result": result or "ok", "how": how}))
    except OSError:
        pass


def last_rebuild(path: Optional[Path] = None) -> Optional[dict]:
    path = path or rebuild_state_path()
    try:
        data = json.loads(path.read_text()) if path is not None else None
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and "at" in data and "result" in data else None


def rebuild_engine(
    root: Path,
    run: Callable = subprocess.run,
    python: str = sys.executable,
    prefix: Optional[str] = None,
    base: Optional[str] = None,
    remember: Optional[Callable] = None,
) -> str:
    """Build the Rust engine again, as ./install.sh does (maturin, into the environment Sluice runs in). Returns "" when it worked,
    else what went wrong, ending with the build's last lines (all of them are in the log)."""
    remember_rebuild_ = remember or remember_rebuild
    venv = venv_for(python, root, prefix, base)
    bin_dir = venv / "bin"
    env = dict(os.environ, VIRTUAL_ENV=str(venv), PATH=f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}")
    env.pop("PYTHONHOME", None)
    venv_python = bin_dir / "python" if (bin_dir / "python").exists() else Path(python)
    maturin = bin_dir / "maturin"
    steps = []
    if not maturin.exists():
        steps.append([str(venv_python), "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "maturin"])
    steps.append([str(maturin), "develop", "--release"])
    for command in steps:
        try:
            done = run(command, cwd=str(root / "rust" / "sluice_dsp"), env=env, capture_output=True, text=True, timeout=1800)
        except (OSError, subprocess.SubprocessError) as error:
            problem = f"{Path(command[0]).name} could not run ({error})"
            remember_rebuild_(problem)
            return problem
        if done.returncode != 0:
            lines = (done.stderr or done.stdout or "").strip().splitlines()
            log.warning(
                "rebuilding the Rust engine failed (%s, VIRTUAL_ENV=%s):\n%s",
                " ".join(command[-2:]),
                venv,
                "\n".join(lines[-12:]),
            )
            last = [line.strip() for line in lines if line.strip()][-2:]
            problem = "the build failed" + (f" ({' / '.join(last)})" if last else "") + "; the rest is in the log"
            remember_rebuild_(problem)
            return problem
    log.info("rebuilt the Rust engine (VIRTUAL_ENV=%s)", venv)
    remember_rebuild_("")
    return ""


# ----------------------------------------------------------------------------- moving out of the download folder (0.12.0)
def _program_dir() -> Path:
    from .launcher import program_dir

    return program_dir()


def runs_from_download(root: Optional[Path]) -> bool:
    """True when this Sluice runs from the folder it was downloaded to (how it was installed before 0.12.0), so it can be
    moved to its own folder and the download deleted. Never for a git clone (that is someone working on Sluice) or for the
    installed copy itself."""
    if root is None or (root / ".git").exists() or not (root / "install.sh").is_file():
        return False
    try:
        return root.resolve() != _program_dir().resolve()
    except OSError:
        return False


def move_log() -> Path:
    from . import logs

    return logs.state_dir() / "move.log"


def move_script(root: Path) -> list:
    """The command that moves Sluice, run after it has closed: install.sh copies it to its own folder (with its own
    environment, the Rust engine if it was built, the command and the menu entry), then the new copy starts with
    ``--finish-move``, which deletes the old folder. If install.sh fails, the old folder is untouched and still works."""
    new = _program_dir() / ".venv" / "bin" / "sluice"
    log_file = move_log()
    script = (
        'sleep 3; mkdir -p "$(dirname "$3")"; '
        'command -v notify-send >/dev/null 2>&1 && notify-send -i sluice "Moving Sluice" '
        '"This takes a minute or two. Sluice starts again when it is done."; '
        'if bash "$1/install.sh" --no-system --yes > "$3" 2>&1; then exec "$2" --finish-move "$1"; fi; '
        'command -v notify-send >/dev/null 2>&1 && notify-send -i sluice "Sluice could not be moved" '
        '"It still works from where it was. Details: $3"; exec "$1/.venv/bin/sluice"'
    )
    return ["sh", "-c", script, "sluice-move", str(root), str(new), str(log_file)]


def finish_move(old: Path) -> str:
    """In the moved copy: delete the old download folder, if it plainly is one. Returns a sentence for the status bar."""
    from .uninstall import folder_problem

    old = Path(old)
    if not old.exists():
        return f"Sluice now runs from {_program_dir()}."
    if not runs_from_download(old):
        return f"Sluice now runs from {_program_dir()}. {old} was left as it is."
    problem = folder_problem(old)
    if problem:
        return f"Sluice now runs from {_program_dir()}. The old folder {old} stays: {problem}."
    try:
        shutil.rmtree(old)
    except OSError as exc:
        log.warning("could not delete the old Sluice folder %s: %s", old, exc)
        return f"Sluice now runs from {_program_dir()}. Could not delete the old folder {old} ({exc}); you can delete it."
    log.info("moved: deleted the old Sluice folder %s", old)
    return f"Sluice moved to its own folder ({_program_dir()}), and the old folder {old} was deleted."
