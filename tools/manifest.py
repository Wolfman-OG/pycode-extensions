"""Extension manifest format (schema 1) and helpers.

No Qt imports here, so this file can also run inside the registry repo's tools.

A manifest looks like this (only id, name, version and category are required):

{
  "schema": 1,
  "id": "python",                       lowercase letters, digits and dashes
  "name": "Python",
  "version": "1.0.0",
  "category": "Languages",              Languages | Runtimes | Frameworks | Tools | Themes
  "publisher": "Wolfman-OG",
  "description": "…",
  "dependencies": ["…"],                other extension ids, installed first
  "size": {"download_mb": 30, "disk_mb": 120},   estimates shown on the Setup screen
  "language": {"provides": ["python"], "monaco": "python", "file_types": [".py"]},
  "detect": {
    "files": ["requirements.txt"],      file names that mean "this project needs me"
    "file_types": [".py"],              file extensions that mean the same
    "contains": {"package.json": ["\"react\""]}   text inside a file
  },
  "toolchain": {
    "check": {"all": "python3 --version", "windows": "python --version"},
    "install": {
      "linux":   {"apt": ["python3"], "dnf": ["python3"]},
      "windows": {"winget": ["Python.Python.3.12"]},
      "macos":   {"brew": ["python"]}
    },
    "manual_url": "https://www.python.org/downloads/"
  },
  "theme": {"base": "dark", "qt": {…}, "monaco": {…}}     Themes only
}

Install methods per OS: apt, dnf, winget, brew, brew_cask, script (shell command),
portable ({"url", "sha256", "archive": "zip"|"tar.gz"|"tar.xz", "bin": "sub/folder"}).
"""
import os
import re
import shlex
import shutil
import sys

SCHEMA = 1
CATEGORIES = ["Languages", "Runtimes", "Frameworks", "Tools", "Themes"]
ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")


def os_key() -> str:
    if sys.platform.startswith("win"):
        return "windows"
    if sys.platform == "darwin":
        return "macos"
    return "linux"


def parse_version(text: str) -> tuple:
    parts = [int(p) for p in re.findall(r"\d+", str(text))[:3]]
    return tuple(parts + [0] * (3 - len(parts)))


def is_newer(candidate: str, current: str) -> bool:
    return parse_version(candidate) > parse_version(current)


def validate(m: dict) -> list[str]:
    """Return a list of problems (empty list = valid)."""
    errors = []
    if not isinstance(m, dict):
        return ["manifest is not a JSON object"]
    for key in ("id", "name", "version", "category"):
        if not m.get(key):
            errors.append(f"missing '{key}'")
    if m.get("id") and not ID_PATTERN.match(str(m["id"])):
        errors.append("id must use lowercase letters, digits and dashes")
    if m.get("category") and m["category"] not in CATEGORIES:
        errors.append(f"category must be one of {', '.join(CATEGORIES)}")
    deps = m.get("dependencies", [])
    if not isinstance(deps, list) or not all(isinstance(d, str) for d in deps):
        errors.append("dependencies must be a list of extension ids")
    if m.get("id") in deps:
        errors.append("an extension can't depend on itself")
    if m.get("category") == "Themes" and not isinstance(m.get("theme"), dict):
        errors.append("theme extensions need a 'theme' section")
    return errors


# ---- toolchain helpers -------------------------------------------------------
def check_command(m: dict) -> list[str] | None:
    """The command (as argv) that proves the toolchain is installed, or None."""
    check = (m.get("toolchain") or {}).get("check")
    if isinstance(check, dict):
        check = check.get(os_key()) or check.get("all")
    if not check:
        return None
    return shlex.split(check, posix=os_key() != "windows")


def install_methods(m: dict) -> dict:
    return ((m.get("toolchain") or {}).get("install") or {}).get(os_key()) or {}


def manual_url(m: dict) -> str:
    return (m.get("toolchain") or {}).get("manual_url", "")


def plan_install(m: dict) -> list[dict]:
    """Pick the install steps for this computer. [] = no automatic method."""
    methods = install_methods(m)
    os_name = os_key()
    if "portable" in methods:
        return [{"kind": "portable", **methods["portable"]}]
    if os_name == "linux":
        if methods.get("apt") and shutil.which("apt-get"):
            return [{"kind": "apt", "packages": methods["apt"]}]
        if methods.get("dnf") and shutil.which("dnf"):
            return [{"kind": "dnf", "packages": methods["dnf"]}]
    elif os_name == "windows":
        if methods.get("winget") and shutil.which("winget"):
            return [{"kind": "winget", "id": pkg} for pkg in methods["winget"]]
    elif os_name == "macos":
        steps = []
        if methods.get("brew") and shutil.which("brew"):
            steps.append({"kind": "brew", "packages": methods["brew"]})
        if methods.get("brew_cask") and shutil.which("brew"):
            steps.append({"kind": "brew_cask", "packages": methods["brew_cask"]})
        if steps:
            return steps
    if methods.get("script"):
        return [{"kind": "script", "command": methods["script"]}]
    return []


def _elevate(argv: list[str]) -> list[str] | None:
    """Run as administrator on Linux: pkexec shows a graphical password prompt."""
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        return argv
    if shutil.which("pkexec"):
        return ["pkexec", "env", "DEBIAN_FRONTEND=noninteractive", *argv]
    return None


def step_argv(step: dict) -> tuple[list[str] | None, str]:
    """(argv, human description) for a command step. argv None = can't run here."""
    kind = step["kind"]
    if kind == "apt":
        pkgs = " ".join(shlex.quote(p) for p in step["packages"])
        # If the package lists are out of date the install fails, so refresh them and retry
        # (one password prompt for both).
        script = f"apt-get install -y {pkgs} || (apt-get update && apt-get install -y {pkgs})"
        return _elevate(["/bin/sh", "-c", script]), f"sudo apt install {pkgs}"
    if kind == "dnf":
        pkgs = step["packages"]
        return _elevate(["dnf", "install", "-y", *pkgs]), f"sudo dnf install {' '.join(pkgs)}"
    if kind == "winget":
        return (["winget", "install", "--id", step["id"], "-e", "--silent",
                 "--accept-package-agreements", "--accept-source-agreements"],
                f"winget install {step['id']}")
    if kind == "brew":
        return ["brew", "install", *step["packages"]], f"brew install {' '.join(step['packages'])}"
    if kind == "brew_cask":
        return (["brew", "install", "--cask", *step["packages"]],
                f"brew install --cask {' '.join(step['packages'])}")
    if kind == "script":
        cmd = step["command"]
        if os_key() == "windows":
            return ["cmd", "/c", cmd], cmd
        return ["/bin/sh", "-c", cmd], cmd
    return None, kind


def language_ids(m: dict) -> list[str]:
    return list((m.get("language") or {}).get("provides", []))


def file_types(m: dict) -> list[str]:
    types = set((m.get("language") or {}).get("file_types", []))
    types |= set((m.get("detect") or {}).get("file_types", []))
    return sorted(t.lower() for t in types)
