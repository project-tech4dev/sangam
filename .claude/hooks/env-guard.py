#!/usr/bin/env python3
"""PreToolUse hook: refuse a command that would print a .env file. It stops mistakes, not a determined bypass."""
from __future__ import annotations

import json
import os
import re
import shlex
import sys
from pathlib import Path, PurePath

WRAPPERS = {"sudo", "env", "time", "nohup", "command", "exec", "xargs", "then", "do", "else", "if", "while", "!", "{"}
SHELLS = {"bash", "sh", "zsh", "ssh", "eval", "docker"}
INTERPRETER = re.compile(r"^(python[\d.]*|node|ruby|perl|deno|bun|uv|npx)$")
# They use or name the file without printing it.
QUIET = {"ls", "stat", "test", "[", "[[", "source", ".", "chmod", "touch", "rm", "ln", "echo", "printf", "git", "find",
         "make", "docker", "cd", "mkdir", "export", "gh", "for", "basename", "dirname", "realpath", "cmp"}
READERS = {"cat", "less", "more", "head", "tail", "bat", "sed", "awk", "cut", "strings", "grep", "egrep", "rg",
           "xargs", "sh", "bash"}
IN_CODE = re.compile(r"""(['"])([^'"\s]*/)?\.env(?!\.example)(\.[\w.*-]+)?\1""")
HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n(.*?)\n\s*\2(?=\s|$)", re.DOTALL)


def is_env(token: str) -> bool:
    name = PurePath(token).name
    return bool(re.fullmatch(r"\.env([.*?].*)?", name)) and name != ".env.example"


def outside_quotes(command: str) -> tuple[str, str]:
    """The command with comments dropped and line ends as `;`, and the same without its single-quoted text."""
    text, live, quote, i = "", "", "", 0
    while i < len(command):
        c = command[i]
        if c == "\\" and quote != "'":
            text, live, i = text + command[i:i + 2], live + command[i:i + 2], i + 2
            continue
        if not quote and c == "#" and (i == 0 or command[i - 1] in " \t\n;"):
            i = command.find("\n", i) if "\n" in command[i:] else len(command)
            continue
        if c in "'\"" and quote in ("", c):
            quote = "" if quote else c
        c = " ; " if c == "\n" and not quote else c
        text, live, i = text + c, live + ("" if quote == "'" else c), i + 1
    return text, live


def simple_commands(text: str) -> list[list[str]]:
    lexer = shlex.shlex(text, posix=True, punctuation_chars=";|&()<>")
    lexer.whitespace_split = True
    lexer.commenters = ""
    out: list[list[str]] = [[]]
    for token in lexer:
        if re.fullmatch(r"[;|&()]+", token):
            out.append([])
        else:
            out[-1].append(token)
    return [c for c in out if c]


def searches_env(args: list[str], cwd: Path) -> bool:
    """A recursive grep over a folder that holds a .env; plain grep does not read .gitignore."""
    if any(a.startswith(("--include", "--exclude=")) for a in args):
        return False
    if not any(re.fullmatch(r"-[a-zA-Z]*[rR][a-zA-Z]*|--recursive", a) for a in args):
        return False
    folders = [a for a in args if not a.startswith("-")][1:] or ["."]
    return any(is_env(str(p)) for f in folders for pattern in (".env*", "*/.env*") for p in (cwd / f).glob(pattern))


def prints_env(words: list[str], cwd: Path) -> bool:
    while words and (words[0] in WRAPPERS or re.match(r"^\w+=", words[0])):
        words = words[1:]
    if any(a == "<" and is_env(b) for a, b in zip(words, words[1:])):  # noqa: RUF007 (macOS Python is 3.9)
        return True
    if not words:
        return False
    name, args = PurePath(words[0]).name or words[0], words[1:]
    if name in SHELLS and any(blocked(a, cwd) for a in args if " " in a):
        return True
    if INTERPRETER.match(name) and any(IN_CODE.search(a) for a in args if " " in a or "(" in a):
        return True
    if name in ("find", "docker"):  # `find -exec cat`, `docker compose exec backend cat .env`
        inner = next((i for i, a in enumerate(args) if a in READERS and "exec" in " ".join(args[:i])), None)
        if inner is not None:
            return any(is_env(a) for a in (args if name == "find" else args[inner:]))
    named = [i for i, a in enumerate(args) if is_env(a) and (i == 0 or args[i - 1] not in ("--env-file", ">", ">>"))]
    if name in ("grep", "egrep") and not named and searches_env(args, cwd):
        return not any(re.fullmatch(r"-[a-zA-Z]*[qcl][a-zA-Z]*", a) for a in args)
    if not named or name in QUIET:
        return False
    if name in ("cp", "mv", "rsync", "install"):  # to another .env (a worktree's), never to a name that can be read
        return not is_env(args[-1])
    if name in ("grep", "egrep", "rg"):
        if any(re.fullmatch(r"-[a-zA-Z]*[qcl][a-zA-Z]*|--(quiet|count|files-with-matches)", a) for a in args):
            return False  # says whether, not what
        pattern = next((i for i, a in enumerate(args) if not a.startswith("-")), -1)
        return any(i != pattern for i in named)
    return True


def blocked(command: str, cwd: Path) -> bool:
    for before, rest, body in ((command[:m.start()], m[3], m[4]) for m in HEREDOC.finditer(command)):
        line = before.rsplit("\n", 1)[-1] + rest
        if re.search(r"\b(python[\d.]*|node|ruby|perl)\b", line) and IN_CODE.search(body):
            return True
        if re.search(r"\b(bash|sh|zsh|ssh)\b", line) and blocked(body, cwd):
            return True
    text, live = outside_quotes(HEREDOC.sub(lambda m: m[3], command).replace("\\\n", " "))
    if any(blocked(a or b, cwd) for a, b in re.findall(r"\$\(([^()]+)\)|`([^`]+)`", live)):
        return True
    try:
        commands = simple_commands(text)
    except ValueError:  # quotes shlex cannot read: fall back to the plain readers
        readers = r"\b(cat|less|more|head|tail|bat|sed|awk|cut|strings|grep|rg)\s[^;|&\n]*\.env(?!\.example)\b"
        return bool(re.search(readers, text))
    for words in commands:
        if words[0] == "cd" and len(words) > 1:
            cwd = cwd / os.path.expanduser(words[1])
        elif prints_env(words, cwd):
            return True
    return False


def main() -> int:
    try:
        event = json.load(sys.stdin)
        given = event.get("tool_input") or {}
        glob = given.get("glob") or ""
        hit = (blocked(given.get("command") or "", Path(event.get("cwd") or "."))
               or any(is_env(given.get(key) or "") for key in ("file_path", "path"))
               or (not glob.startswith("!") and bool(re.search(r"\.env(?!\.example)", glob))))
    except Exception:  # noqa: BLE001 - a broken guard must not stop every command; the deny rules still apply
        return 0
    if hit:
        print("Blocked: this would show a .env file's values. Read .env.example for the names, and ask the person for a "
              "value. Allowed: `--env-file`, `source`, `grep -q`, copying it to another .env; for a "
              "recursive search, `git grep` or `--exclude=.env*`.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
