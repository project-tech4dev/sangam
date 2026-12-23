"""The Claude Code hooks in .claude/hooks: what each one refuses and what it must leave alone."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

HOOKS = Path(__file__).resolve().parents[2] / ".claude" / "hooks"
KEY = "sk-ant-" + "a1b2c3d4e5f6g7h8"  # split, so the scan does not stop this file being committed


def run_hook(argv: list, event: str) -> int:
    done = subprocess.run(argv, input=event, text=True, capture_output=True, check=False)
    assert KEY not in done.stdout + done.stderr  # a hook's output goes into the chat transcript
    return done.returncode


def env_guard(**tool_input) -> int:
    event = json.dumps({"tool_input": tool_input})
    return run_hook([sys.executable, HOOKS / "env-guard.py"], event)


@pytest.mark.parametrize("command", [
    "cat .env", "cat ./.env", "grep KEY .env", "sed -n 1,5p backend/.env.local", "cd x && awk 1 ~/sangam/.env",
    "python3 -c 'print(open(\".env\").read())'", "python3 - <<'EOF'\nprint(open('.env').read())\nEOF",
    "while read l; do echo $l; done < .env", "bash -c 'cat .env'", "ssh box 'sudo cat /opt/sangam/deploy/aws/.env'",
    "cp .env /tmp/notes.txt", "cat .env*", "FOO=1 head -3 .env.staging",
    "d=$(basename $PWD); cat .env", "(cd backend); cat .env", "# don't guess\ncat .env\n# it's below", "ls # don't\ncat .env",
    "find . -name '.env*' -exec cat {} +", 'echo "$(cat .env)"', "docker compose exec backend cat .env",
])
def test_a_command_that_shows_env_values_is_blocked(command):
    assert env_guard(command=command) == 2


@pytest.mark.parametrize("command", [
    "cat .env.example", "cp .env.example .env", "cp ../sangam/.env .env", "set -a; . ./.env; set +a; python3 run.py",
    "docker compose --env-file .env up", "grep -q '^MODEL=' .env", "grep -rn '.env' docs", "ls -la .env",
    "git commit -m 'read .env.example, not .env'", "cat > notes.md <<'EOF'\nnever print .env\nEOF", "echo hi",
    "docker compose exec backend cat notes.md", "find . -name '.env*'", "git commit -m 'never run `cat .env`'",
])
def test_ordinary_commands_pass(command):
    assert env_guard(command=command) == 0


def test_a_recursive_grep_is_blocked_only_where_a_env_file_would_be_read(tmp_path):
    (tmp_path / "app").mkdir()
    (tmp_path / ".env").write_text("NAME=value\n")

    def run(command):
        event = {"tool_input": {"command": command}, "cwd": str(tmp_path)}
        return run_hook([sys.executable, HOOKS / "env-guard.py"], json.dumps(event))

    assert run("grep -rn NAME .") == run("cd app && grep -rn NAME ..") == 2
    assert run("grep -rn NAME app") == run("grep -rn --include=*.py NAME .") == run("grep -rl NAME .") == 0


def test_file_tools_are_checked_and_a_bad_event_is_let_through():
    assert env_guard(file_path="/x/frontend/.env.local") == 2
    assert env_guard(pattern="KEY", glob="**/.env*") == 2
    assert env_guard(file_path="/x/.env.example") == env_guard(pattern="KEY", glob="*.py") == 0
    assert run_hook([sys.executable, HOOKS / "env-guard.py"], "not json") == 0


@pytest.fixture
def repo(tmp_path):
    for args in (["init", "-q"], ["config", "user.email", "t@example.org"], ["config", "user.name", "t"],
                 ["commit", "-q", "--allow-empty", "-m", "start"]):
        subprocess.run(["git", *args], cwd=tmp_path, check=True)
    return tmp_path


def secret_scan(repo: Path, command: str) -> int:
    event = json.dumps({"tool_input": {"command": command}, "cwd": str(repo)})
    return run_hook([sys.executable, HOOKS / "secret-scan.py"], event)


def test_a_staged_key_blocks_the_commit(repo):
    (repo / "a.py").write_text(f"KEY = '{KEY}'\n")
    subprocess.run(["git", "add", "a.py"], cwd=repo, check=True)
    assert secret_scan(repo, "git commit -m x") == 2
    assert secret_scan(repo, "git status") == 0


def test_a_key_added_and_committed_in_one_command_is_seen(repo):
    (repo / "new file.py").write_text(f"KEY = '{KEY}'\n")
    assert secret_scan(repo, "git add -A && git commit -m x") == 2


def test_a_clean_commit_passes(repo):
    (repo / "a.py").write_text("x = 1\n")
    assert secret_scan(repo, "git add a.py && git commit -m x") == 0


def test_the_scan_does_not_flag_its_own_source(repo):
    (repo / "scan.py").write_text((HOOKS / "secret-scan.py").read_text())
    (repo / "test.py").write_text(Path(__file__).read_text())
    assert secret_scan(repo, "git add -A && git commit -m x") == 0


@pytest.mark.parametrize("command", [
    "git add -A && git commit -m x && git push && gh pr create --fill", "git commit --all -m x", "git commit -m x a.py",
    "git -c commit.gpgsign=false commit -am x", "git --no-pager commit -am x",
])
def test_an_unstaged_key_is_seen_however_the_commit_is_written(repo, command):
    (repo / "a.py").write_text("x = 1\n")
    subprocess.run("git add a.py && git commit -qm x", cwd=repo, check=True, shell=True)
    (repo / "a.py").write_text(f"KEY = '{KEY}'\n")
    assert secret_scan(repo, command) == 2


def test_the_right_repository_is_scanned(repo, tmp_path_factory):
    (repo / "sub").mkdir()
    (repo / "a.py").write_text(f"KEY = '{KEY}'\n")
    assert secret_scan(repo / "sub", "git add -A && git commit -m x") == 2
    elsewhere = tmp_path_factory.mktemp("elsewhere")
    assert secret_scan(elsewhere, f"git -C {repo} add -A\ngit -C {repo} commit -m x") == 2


def test_a_force_added_env_is_refused_but_an_ordinary_credentials_file_is_not(repo):
    (repo / ".gitignore").write_text(".env\n")
    (repo / ".env").write_text("NAME=value\n")
    (repo / "0080_org_credentials.sql").write_text("select 1;\n")
    assert secret_scan(repo, "git add -A && git commit -m x") == 0
    assert secret_scan(repo, "git add -f .env && git commit -m x") == 2


def test_a_key_in_an_earlier_commit_blocks_the_pr(repo):
    subprocess.run("git update-ref refs/remotes/origin/master HEAD", cwd=repo, check=True, shell=True)
    (repo / "a.py").write_text("client = Tavily('tvly-" + "dev-AbCdEfGhIjKlMnOp')\n")
    done = "git add a.py && git commit -qm x && git rm -q a.py && git commit -qm y"
    subprocess.run(done, cwd=repo, check=True, shell=True)
    assert secret_scan(repo, "gh pr create --fill") == 2


@pytest.mark.parametrize("key", ["lsv2_" + "pt_0123456789abcdef", "github_" + "pat_0123456789abcdefghij01", "sb_" + "secret_0123456789abcdef",
                                 "xo" + "xb-0123456789abcdef"])
def test_a_blocked_key_is_hidden_whole(repo, key):
    (repo / "a.json").write_text(f'{{"k": "{key}"}}\n')
    subprocess.run(["git", "add", "a.json"], cwd=repo, check=True)
    event = json.dumps({"tool_input": {"command": "git commit -m x"}, "cwd": str(repo)})
    done = subprocess.run([sys.executable, HOOKS / "secret-scan.py"], input=event, text=True, capture_output=True, check=False)
    assert done.returncode == 2
    assert key[-10:] not in done.stderr


def test_a_users_diff_settings_do_not_hide_a_key(repo):
    for args in (["config", "diff.external", "false"], ["config", "color.ui", "always"], ["config", "diff.noprefix", "true"]):
        subprocess.run(["git", *args], cwd=repo, check=True)
    (repo / "a.py").write_text(f"KEY = '{KEY}'\n")
    subprocess.run(["git", "add", "a.py"], cwd=repo, check=True)
    assert secret_scan(repo, "git commit -m x") == 2


@pytest.mark.parametrize("name", ["env-guard", "secret-scan"])
def test_a_hook_command_is_harmless_when_its_script_is_missing(tmp_path, name):
    settings = json.loads((HOOKS.parent / "settings.json").read_text())
    commands = [h["command"] for g in settings["hooks"]["PreToolUse"] for h in g["hooks"] if name in h["command"]]
    done = subprocess.run(commands[0], shell=True, env={"CLAUDE_PROJECT_DIR": str(tmp_path), "PATH": "/usr/bin:/bin"},
                          capture_output=True, check=False)
    assert done.returncode == 0
