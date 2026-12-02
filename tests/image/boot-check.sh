#!/usr/bin/env bash
# The image's boot gate, run inside the image this PR builds (the boot-gate check
# in pyproject.toml). It was `boot-command` in [tool.sdlc.image], which sdlc does
# not enforce (crunchtools/sdlc#118). Nothing here needs /dev/fuse or a relabel:
# those are for the nested engine, and these are --version and file checks.
set -euxo pipefail

claude --version
claude-supervisor --version
test "$(claude-supervisor --version)" = "claude-supervisor 2.1.0"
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
# The Stop hook re-arms ashigaru-hook next under flock (a2118).
flock --version > /dev/null
# The old names resolve for one release (#41); the old seat hooks do not ship.
test -x /usr/local/bin/developer-entrypoint
test -x /usr/local/bin/developer-worker-claude
test -x /usr/local/bin/developer-skills-sync
test -x /usr/libexec/developer/seat-state
test ! -e /etc/claude-code/managed-settings.d/40-developer-seat.json
ashigaru --help > /dev/null
test "$(rpm -q --qf '%{VERSION}' ashigaru)" = 7.0.0
test "$(python3 -c 'import ashigaru; print(ashigaru.__version__)')" = 7.0.0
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
