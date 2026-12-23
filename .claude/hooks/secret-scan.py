#!/usr/bin/env python3
"""PreToolUse hook: refuse `git commit` and `gh pr create` when an added line looks like a key."""
from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

GIT = r"\bgit(?:\s+(?:-[Cc]\s+\S+|--?[\w-]+(?:=\S+)?))*\s+"
COMMIT, ADD, PR = re.compile(GIT + r"commit\b"), re.compile(GIT + r"add\b"), re.compile(r"\bgh\s+pr\s+create\b")
FOLDER = re.compile(r"""(?:\bcd|\bgit\s+-C)\s+("[^"]+"|'[^']+'|[^\s;&|)]+)""")
# [x] keeps a pattern from matching this file.
KEY = re.compile(
    r"sk-ant-[\w-]{10,}|sk-(?:proj|svcacct|admin)-[\w-]{20,}|\bsk-[A-Za-z0-9]{20,}|tvly-(?:dev-|prod-)?[A-Za-z0-9]{10,}"
    r"|[ps]k-lf-[a-f0-9-]{10,}|lsv2_[a-z]{2}_[\w-]{10,}|gh[po]_[A-Za-z0-9]{20,}|github_pa[t]_\w{20,}|AKIA[0-9A-Z]{16}|AIza[\w-]{30,}"
    r"|eyJ[\w-]{20,}\.eyJ[\w-]{20,}\.[\w-]*|sb_secre[t]_[\w-]{10,}|xox[abp]-[\w-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY|[a-z0-9]{20}\.supabase\.co"
    r"|postgres(?:ql)?://[^:@/\s]+:[^@/\s]{6,}@"
    r"|(?:API_KEY|SECRET|TOKEN|PASSWORD|SERVICE_KEY)[A-Z_]*\s*[=:]\s*[\"']?[A-Za-z0-9/+_.-]{16,}")
ALLOW = re.compile(r"sangam:sangam@localhost|u:p@aws-0\.pooler\.supabase\.com/x|eyJzZWxlY3RlZExpbmVDb3VudC")
SECRET_FILE = re.compile(
    r"(^|/)(\.env(?!\.example$)(\..*)?|[^/]*\.(key|p12|pfx)|credentials(\.json)?|[^/]*service.?account[^/]*\.json)$")


PLAIN = ["--no-ext-diff", "--no-textconv", "--no-color", "--src-prefix=a/", "--dst-prefix=b/"]


def git(folder: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(folder), *args], capture_output=True, check=False)
    return done.stdout.decode(errors="replace")


def repos(command: str, cwd: str) -> set[Path]:
    """Every repository the command may commit in: each folder it names, or the current one."""
    here, found, unknown = Path(cwd), [], False
    for raw in FOLDER.findall(command):
        folder = here / os.path.expandvars(os.path.expanduser(raw.strip("\"'")))
        if folder.is_dir():
            found.append(folder)
        else:
            unknown = True
    if unknown or not found:
        found.append(here)
    return {Path(top) for f in found if (top := git(f, "rev-parse", "--show-toplevel").strip())}


def added_lines(diff: str) -> list[tuple[str, str]]:
    name, out = "", []
    for line in diff.splitlines():
        if line.startswith("+++ b/"):
            name = line[6:]
        elif line.startswith("+") and not line.startswith("+++ /dev/null"):
            out.append((name, line[1:]))
    return out


def new_files(command: str, repo: Path, cwd: str) -> list[Path]:
    """What `git add` could pick up: untracked files, and any file the command names, since -f takes ignored ones."""
    found = [repo / f for f in git(repo, "ls-files", "-z", "--others", "--exclude-standard").split("\0") if f]
    if re.search(r"\s(-\w*f\w*|--force)\b", command):
        try:
            words = shlex.split(command)
        except ValueError:
            words = command.split()
        found += [base / w for base in (Path(cwd), repo) for w in words if len(w) < 255 and (base / w).is_file()]
    return found


def main() -> int:
    event = json.load(sys.stdin)
    command, cwd = (event.get("tool_input") or {}).get("command") or "", event.get("cwd") or os.getcwd()
    commit, pr = COMMIT.search(command), PR.search(command)
    if not (commit or pr):
        return 0
    lines: list[tuple[str, str]] = []
    names: set[str] = set()
    for repo in repos(command, cwd):
        if commit:  # staged and unstaged: `-a`, `--all` and a named path all commit unstaged changes
            for scope in (["--cached"], []):
                lines += added_lines(git(repo, "diff", *PLAIN, *scope))
                names |= set(git(repo, "diff", *scope, "--name-only", "--diff-filter=d").splitlines())
        if commit and ADD.search(command):
            for path in new_files(command, repo, cwd):
                names.add(str(path))
                if path.is_file() and path.stat().st_size < 1_000_000:
                    lines += [(path.name, text) for text in path.read_text(errors="replace").splitlines()]
        base = git(repo, "merge-base", "HEAD", "origin/master").strip() if pr else ""
        if base:
            lines += added_lines(git(repo, "log", "-p", *PLAIN, "--format=", f"{base}..HEAD"))
            names |= set(git(repo, "log", "--name-only", "--diff-filter=d", "--format=", f"{base}..HEAD").splitlines())
    # Never the key itself: this output goes into the chat transcript.
    hits = {f"{name} | {KEY.sub('[hidden]', text)[:140]}" for name, text in lines
            if KEY.search(text) and not ALLOW.search(text)}
    hits |= {f"Sensitive file: {name}" for name in names if SECRET_FILE.search(name)}
    if not hits:
        return 0
    print("Secret scan blocked this. Look at each line before retrying:", *sorted(hits)[:10], sep="\n", file=sys.stderr)
    print(f"For a false positive, extend ALLOW or SECRET_FILE in {__file__}.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
