"""Build a standalone Windows (.exe) bundle of the HomeScope AI Flet desktop frontend.

Usage:
    python scripts/build_windows_exe.py
    python scripts/build_windows_exe.py --version 0.2.0 --release-tag v0.2.0
    python scripts/build_windows_exe.py --default-api-base-url https://crawler.example.com
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tomllib
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENTRY_SCRIPT = ROOT / "scripts" / "run_frontend.py"
PYPROJECT_FILE = ROOT / "pyproject.toml"
BUILD_DEFAULTS_FILE = ROOT / "frontend" / "app" / "_build_defaults.py"
DEFAULT_ICON_PATH = ROOT / "frontend" / "assets" / "app.ico"

# Never accidentally bundle server-only or heavy data-science dependencies into the desktop UI exe
EXCLUDED_BACKEND_MODULES = (
    "backend",
    "fastapi",
    "starlette",
    "uvicorn",
    "sqlalchemy",
    "alembic",
    "psycopg",
    "asyncpg",
    "aiosqlite",
    "pandas",
    "pyarrow",
    "numpy",
    "bs4",
    "lxml",
    "structlog",
    "pytest",
    "pytest_asyncio",
)


def read_pyproject_version() -> str:
    data = tomllib.loads(PYPROJECT_FILE.read_text(encoding="utf-8"))
    return str(data.get("project", {}).get("version", "0.1.0")).strip()


def normalize_win_file_version(version_str: str, build_number: int = 0) -> str:
    """Convert semver/tag string (e.g. 'v0.1.0' or '1.2.3') into Windows n.n.n.n file version."""
    clean = version_str.strip().lstrip("vV")
    nums = [int(p) for p in re.findall(r"\d+", clean)[:3]]
    while len(nums) < 3:
        nums.append(0)
    nums.append(max(0, min(65535, int(build_number))))
    return ".".join(str(min(65535, n)) for n in nums[:4])


def compute_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_windows_pe_binary(exe_path: Path) -> None:
    if not exe_path.is_file():
        raise RuntimeError(f"Expected executable not found at {exe_path}")
    size = exe_path.stat().st_size
    if size < 5 * 1024 * 1024:
        raise RuntimeError(
            f"Executable {exe_path} is unexpectedly small ({size:,} bytes); packaging may have failed."
        )
    with exe_path.open("rb") as f:
        magic = f.read(2)
    if magic != b"MZ":
        raise RuntimeError(f"File {exe_path} does not have a valid Windows PE 'MZ' header.")


def write_release_notes(
    *,
    dist_dir: Path,
    canonical_exe: Path,
    sha_path: Path,
    release_tag: str,
    product_version: str,
    build_number: int,
    commit_sha: str,
) -> Path:
    """Write GitHub Release markdown notes with exact size and SHA-256 checksum."""
    sha_content = sha_path.read_text(encoding="utf-8").strip()
    size_mb = canonical_exe.stat().st_size / (1024 * 1024)
    built_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    tag_label = release_tag or "latest"
    sha_label = commit_sha or "local"

    lines = [
        "## HomeScope AI — Windows Desktop Client (`.exe`)",
        "",
        "Standalone Windows x64 build of the Flet desktop frontend (no Python installation required).",
        "",
        f"- **Release Tag:** `{tag_label}`",
        f"- **App Version:** `{product_version}` (build `#{build_number}`)",
        f"- **Commit:** `{sha_label}`",
        f"- **Built At:** {built_at}",
        f"- **File Size:** {size_mb:.2f} MB",
        "",
        "### Quick Start (Windows 10 / 11)",
        f"1. Download **`{canonical_exe.name}`** below and double-click to launch.",
        "2. Click the **Settings (gear)** icon in the bottom-left sidebar (or **Server Settings** on the top banner) to enter your FastAPI backend URL (`API_BASE_URL`) and `X-API-Key`.",
        "   - *Alternatively, place a `.env` file next to the `.exe` containing `API_BASE_URL=...` and `API_KEY=...`.*",
        "3. *(Windows SmartScreen notice)* Because this community binary is unsigned, click **More info -> Run anyway** on first launch if SmartScreen prompts you.",
        "",
        "### SHA-256 Checksum",
        "```text",
        sha_content,
        "```",
        "",
    ]
    notes_path = dist_dir / "RELEASE_NOTES.md"
    notes_path.write_text("\n".join(lines), encoding="utf-8")
    return notes_path


def build_exe(
    *,
    version: str,
    build_number: int = 0,
    dist_dir: Path,
    app_name: str = "HomeScopeAI",
    release_tag: str = "",
    commit_sha: str = "",
    default_api_base_url: str = "",
    icon_path: Path | None = None,
    onedir: bool = False,
) -> list[Path]:
    """Run `flet pack` to generate a standalone Windows executable and SHA-256 checksum."""
    product_version = version.strip().lstrip("vV") or "0.1.0"
    file_version = normalize_win_file_version(product_version, build_number)
    dist_dir = dist_dir.resolve()
    dist_dir.mkdir(parents=True, exist_ok=True)

    # Optionally embed a non-secret default backend URL (NEVER embed API_KEY!)
    created_defaults = False
    clean_default_url = (default_api_base_url or "").strip().rstrip("/")
    if clean_default_url:
        BUILD_DEFAULTS_FILE.write_text(
            '"""Auto-generated build-time non-secret frontend defaults (gitignored)."""\n\n'
            f"DEFAULT_API_BASE_URL = {clean_default_url!r}\n",
            encoding="utf-8",
        )
        created_defaults = True

    cmd: list[str] = [
        sys.executable,
        "-m",
        "flet.cli",
        "pack",
        str(ENTRY_SCRIPT),
        "--yes",
        "--name",
        app_name,
        "--distpath",
        str(dist_dir),
        "--product-name",
        "HomeScope AI",
        "--file-description",
        "HomeScope AI - Tehran Real Estate Dataset Studio",
        "--product-version",
        product_version,
        "--file-version",
        file_version,
        "--company-name",
        "HomeScope AI",
        "--hidden-import",
        "flet_charts",
        "--hidden-import",
        "httpx",
        "--hidden-import",
        "dotenv",
    ]
    if onedir:
        cmd.append("--onedir")

    resolved_icon = icon_path if icon_path and icon_path.is_file() else (
        DEFAULT_ICON_PATH if DEFAULT_ICON_PATH.is_file() else None
    )
    if resolved_icon is not None:
        cmd.extend(["--icon", str(resolved_icon)])

    # Pass PyInstaller flags after `--`
    cmd.extend(
        [
            "--",
            "--clean",
            "--paths",
            str(ROOT),
            "--collect-submodules",
            "frontend",
            "--collect-submodules",
            "flet_charts",
        ]
    )
    for mod in EXCLUDED_BACKEND_MODULES:
        cmd.extend(["--exclude-module", mod])

    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONPATH"] = str(ROOT)

    print(f"==> Building {app_name} v{product_version} (file version {file_version})...")
    print("==> Command:", " ".join(cmd))

    try:
        subprocess.run(cmd, cwd=str(ROOT), env=env, check=True)
    finally:
        if created_defaults and BUILD_DEFAULTS_FILE.exists():
            BUILD_DEFAULTS_FILE.unlink()

    if onedir:
        bundle_dir = dist_dir / app_name
        raw_exe = bundle_dir / f"{app_name}.exe"
        verify_windows_pe_binary(raw_exe)
        archive_base = dist_dir / f"{app_name}-windows-x64"
        zip_path = Path(shutil.make_archive(str(archive_base), "zip", root_dir=dist_dir, base_dir=app_name))
        digest = compute_sha256(zip_path)
        sha_path = zip_path.with_suffix(".zip.sha256")
        sha_path.write_text(f"{digest}  {zip_path.name}\n", encoding="utf-8")
        print(f"==> Created {zip_path} ({zip_path.stat().st_size:,} bytes) sha256={digest}")
        return [zip_path, sha_path]

    raw_exe = dist_dir / f"{app_name}.exe"
    verify_windows_pe_binary(raw_exe)

    artifacts: list[Path] = []
    canonical_exe = dist_dir / f"{app_name}-windows-x64.exe"
    if raw_exe.resolve() != canonical_exe.resolve():
        raw_exe.replace(canonical_exe)
    artifacts.append(canonical_exe)

    digest = compute_sha256(canonical_exe)
    checksum_lines = [f"{digest}  {canonical_exe.name}"]

    clean_tag = (release_tag or "").strip()
    if clean_tag and clean_tag.lower() != "latest":
        safe_tag = re.sub(r"[^A-Za-z0-9._-]+", "-", clean_tag)
        versioned_exe = dist_dir / f"{app_name}-{safe_tag}-windows-x64.exe"
        shutil.copy2(canonical_exe, versioned_exe)
        artifacts.append(versioned_exe)
        checksum_lines.append(f"{digest}  {versioned_exe.name}")

    sha_path = dist_dir / f"{app_name}-windows-x64.exe.sha256"
    sha_path.write_text("\n".join(checksum_lines) + "\n", encoding="utf-8")
    artifacts.append(sha_path)

    notes_path = write_release_notes(
        dist_dir=dist_dir,
        canonical_exe=canonical_exe,
        sha_path=sha_path,
        release_tag=clean_tag or "latest",
        product_version=product_version,
        build_number=build_number,
        commit_sha=commit_sha,
    )
    artifacts.append(notes_path)

    size_mb = canonical_exe.stat().st_size / (1024 * 1024)
    print(f"==> Build succeeded: {canonical_exe} ({size_mb:.2f} MB) sha256={digest}")
    return artifacts


def main() -> int:
    parser = argparse.ArgumentParser(description="Package HomeScope AI frontend as a Windows .exe")
    parser.add_argument("--version", default=None, help="Product version (defaults to pyproject.toml)")
    parser.add_argument("--build-number", type=int, default=0, help="4th numeric component for Windows file version")
    parser.add_argument("--dist-dir", default="dist/release", help="Output directory for built .exe and checksum")
    parser.add_argument("--app-name", default="HomeScopeAI", help="Base name for output executable")
    parser.add_argument("--release-tag", default="", help="Optional release tag (e.g. v0.2.0) for versioned asset copy")
    parser.add_argument("--commit-sha", default="", help="Optional short git commit SHA for release notes")
    parser.add_argument(
        "--default-api-base-url",
        default=os.getenv("DEFAULT_API_BASE_URL", ""),
        help="Optional non-secret default API_BASE_URL embedded in the binary (NEVER pass API_KEY)",
    )
    parser.add_argument("--icon", default="", help="Optional path to .ico file")
    parser.add_argument("--onedir", action="store_true", help="Package as one-folder zip instead of single-file .exe")
    args = parser.parse_args()

    version = args.version or read_pyproject_version()
    icon = Path(args.icon) if args.icon else None

    build_exe(
        version=version,
        build_number=args.build_number,
        dist_dir=Path(args.dist_dir),
        app_name=args.app_name,
        release_tag=args.release_tag,
        commit_sha=args.commit_sha,
        default_api_base_url=args.default_api_base_url,
        icon_path=icon,
        onedir=args.onedir,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
