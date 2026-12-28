#!/usr/bin/env bash
# The image's boot gate, run inside the image this PR builds (the boot-gate check
# in pyproject.toml). It was `boot-command` in [tool.sdlc.image], which sdlc does
# not enforce (crunchtools/sdlc#118). Nothing here needs /dev/fuse or a relabel:
# those are for the nested engine, and these are --version and file checks.
set -euxo pipefail

claude --version
test "$(claude --version)" = "2.1.354 (Claude Code)"
claude-supervisor --version
test "$(claude-supervisor --version)" = "claude-supervisor 2.2.1"
# The seat self-wrap runs `claude-supervisor clear`, which 2.2.0 added (a2318). With no session
# it refuses (1); a supervisor without the subcommand answers with usage (2).
rc=0
claude-supervisor clear || rc=$?
test "$rc" -eq 1
claude-agent --version
python3 -c "import sys; assert sys.version_info[:2] >= (3, 14), sys.version"
uv --version
tmux -V
git --version
node --version
pre-commit --version
podman --version
bash -n /usr/local/bin/claude-entrypoint
bash -n /usr/local/bin/claude-worker
test -x /usr/local/bin/claude-worker
test -x /usr/libexec/claude-seat/seat-state
test -x /usr/libexec/claude-seat/ashigaru-hook
# seat-rejoin types /clear into the seat's own pane (a2168).
test -x /usr/libexec/claude-seat/seat-rejoin
tmux -V > /dev/null
# Against the image's real tmux: seat-rejoin reads an idle Claude Code input box and types /clear into it.
t=$(mktemp -d)
mkdir -p "$t/.claude" "$t/run/ashigaru"
echo '{"turn": "idle"}' > "$t/.claude/seat-state.json"
# The pane draws an input box holding what is typed, and on Enter writes the line to $t/got.
cat > "$t/show" <<'PY'
import os, sys, tty
rule, line = "─" * 40, ""
tty.setraw(0)
while True:
    sys.stdout.write(f"\x1b[2J\x1b[H{rule}\r\n❯\xa0{line}\r\n{rule}\r\n")
    sys.stdout.flush()
    key = os.read(0, 1).decode()
    if key in "\r\n":
        break
    line = line[:-1] if key in "\x7f\x08" else line + key
with open(sys.argv[1], "w") as got:
    got.write(line + "\n")
PY
tmux -S "$t/sock" -f /dev/null new-session -d -x 200 -y 50 python3 "$t/show" "$t/got"
sleep 1
# Nothing registers a session here, so the try is typed and then fails on the Desk's side.
said=$(echo '{}' | HOME=$t XDG_RUNTIME_DIR=$t/run TMUX=$t/sock,0,0 SEAT_REJOIN_VERIFY_SECONDS=1 \
  TMUX_PANE=$(tmux -S "$t/sock" list-panes -F '#{pane_id}') /usr/libexec/claude-seat/seat-rejoin 2>&1 || true)
[[ $said == *"registered no new session"* ]]
test "$(cat "$t/got")" = /clear
tmux -S "$t/sock" kill-server 2> /dev/null || true
rm -rf "$t"
# ashigaru-hook matches the CLI's stale notice by its first words: a CLI whose wording moved fails here.
python3 -c 'from ashigaru.cli.hooks import _stale; assert _stale("x").startswith("Ashigaru Desk: this session is stale")'
# The Stop hook re-arms ashigaru-hook next under flock (a2118).
flock --version > /dev/null
# The old names resolve for one release (#41); the old seat hooks do not ship.
test -x /usr/local/bin/developer-entrypoint
test -x /usr/local/bin/developer-worker-claude
test -x /usr/local/bin/developer-skills-sync
test -x /usr/libexec/developer/seat-state
test ! -e /etc/claude-code/managed-settings.d/40-developer-seat.json
ashigaru --help > /dev/null
test "$(rpm -q --qf '%{VERSION}' ashigaru)" = 7.9.1
test "$(python3 -c 'import ashigaru; print(ashigaru.__version__)')" = 7.9.1
# The pane poller the entrypoint starts (a2316) runs `ashigaru pane`, which 7.3.1 added (a2318).
ashigaru pane --help > /dev/null
# Prime marks who a blocked item waits on with `update --blocked-on` (7.2.0, a2576).
ashigaru update --help | grep -- --blocked-on > /dev/null
test -f /etc/claude-code/.claude/skills/ashigaru/SKILL.md
grep -q '^name: ashigaru$' /etc/claude-code/.claude/skills/ashigaru/SKILL.md
test "$ASHIGARU_URL" = https://ashigaru.crunchtools.com
echo '{}' | /usr/libexec/claude-seat/ashigaru-hook stop
# A crunchtools clone's pre-push is Ashigaru's chain around pre-commit's hook.
test -x /usr/share/developer/git-template/hooks/pre-push.sdlc
grep -q 'pre-commit' /usr/share/developer/git-template/hooks/pre-push.sdlc
cmp -s /usr/libexec/claude-seat/pre-push /usr/share/developer/git-template/hooks/pre-push
python3 -m json.tool /etc/claude-code/managed-settings.d/40-claude-seat.json > /dev/null
# No containers.conf podman reads may bind the seat's /proc into a nested
# container (crunchtools/ashigaru#288). Every file is parsed, not one by name, so
# a renamed or new drop-in in the base image is caught. A nested run cannot be
# the check: at this depth the engine cannot map a user namespace at all.
python3 - <<'PY'
import glob, tomllib
files = [f for d in ("/usr/share/containers", "/etc/containers")
         for f in glob.glob(f"{d}/containers*.conf") + glob.glob(f"{d}/containers*.conf.d/**/*.conf", recursive=True)]
assert files, "no containers.conf found"
for f in files:
    volumes = tomllib.load(open(f, "rb")).get("containers", {}).get("volumes", [])
    assert not [v for v in volumes if v.split(":")[1:2] == ["/proc"]], f"{f} binds /proc: {volumes}"
PY
