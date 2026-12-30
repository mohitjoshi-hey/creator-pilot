"""Run a repository script inside a bwrap sandbox with no host environment.

Usage:
    python3 scripts/run_sandboxed.py <command> [args...]

The sandbox:
- shares no network namespace,
- receives an empty environment (only PATH, HOME=/tmp, CP_SANDBOX=1),
- mounts the repository read-only except for explicit output directories,
- cannot see files outside the repository and standard system libraries.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__, file=sys.stderr)
        return 2
    bwrap = shutil.which("bwrap")
    if not bwrap:
        print("bwrap is required for isolated pickle loading.", file=sys.stderr)
        return 1

    writable_dirs = [
        REPO / "backend/data/processed",
        REPO / "backend/models",
        REPO / "docs/research",
        REPO / "backend/app/data",
    ]
    for path in writable_dirs:
        path.mkdir(parents=True, exist_ok=True)

    venv_bin = REPO / "backend/.venv/bin"
    args = [
        bwrap,
        "--ro-bind",
        "/usr",
        "/usr",
        "--ro-bind",
        "/lib",
        "/lib",
        "--ro-bind",
        "/lib64",
        "/lib64",
        "--ro-bind",
        str(REPO),
        str(REPO),
    ]
    for path in writable_dirs:
        args += ["--bind", str(path), str(path)]
    args += [
        "--tmpfs",
        "/tmp",
        "--proc",
        "/proc",
        "--dev",
        "/dev",
        "--unshare-net",
        "--unshare-pid",
        "--die-with-parent",
        "--chdir",
        str(REPO),
    ]
    env = {
        "PATH": f"{venv_bin}:/usr/bin:/bin",
        "HOME": "/tmp",
        "CP_SANDBOX": "1",
    }
    cmd = [*argv]
    if "/" in cmd[0] and not Path(cmd[0]).is_absolute():
        cmd[0] = str(REPO / cmd[0])
    env_args = [f"{k}={v}" for k, v in env.items()]
    return subprocess.call(args + ["/usr/bin/env", "-i", *env_args, *cmd])


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
