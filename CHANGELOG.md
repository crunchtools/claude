# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.31.2] - 2026-12-28

### Changed

- Seats run Claude Code 2.1.354, up from 2.1.304, so the model picker offers Opus 5.6 and Sonnet 5.6 instead of showing them disabled.

### Fixed

- A crunchtools repo cloned through the Trentina gateway's git proxy now gets the sdlc hooks too; such a clone used to push with no local checks at all.

## [1.31.1] - 2026-12-25

### Changed

- Seats carry the Ashigaru CLI 7.9.0, up from 7.8.20, so they run the commands the Desk released.
- Seats carry the Ashigaru CLI 7.9.1, up from 7.9.0, so they run the commands the Desk released.

## [1.31.0] - 2026-12-24

### Added

- An agent in a seat can now open a web page on the desktop the seat runs on (Dolza or breetai). `xdg-open`, and the same tool under the names `sensible-browser`, `x-www-browser`, `www-browser` and `$BROWSER`, hands http and https links to the host-open socket the seat's quadlet mounts at `/run/host-open`, and the host opens them in Chrome. The seat needs no browser, display or network route. With no socket it prints the links and exits 3. The host side is `tools/host-open` in crunchtools/josui.

### Changed

- Seats carry the Ashigaru CLI 7.8.20, up from 7.8.19, so they run the commands the Desk released.

## [1.30.9] - 2026-12-24

### Changed

- skills-sync-push now writes status markers under pcloud:Backups/Monitoring/SkillsSync by default so pCloud keeps no top-level folder outside the standard ones.
- CI now pins the 0.35.2 sdlc-bootstrap image, which carries the Hummingbird mirror-lag fix.
- CI matches the sdlc template again: the image build sees the check result, a promote_tag dispatch republishes an existing release, and check can look up the PR a push merged.
- Seats carry the Ashigaru CLI 7.8.18, up from 7.8.16, so they run the commands the Desk released.
- Seats carry the Ashigaru CLI 7.8.19, up from 7.8.18, so they run the commands the Desk released.

### Security

- A seat no longer copies a mounted Gatehouse key file into its permanent home folder. It links to the read-only mount instead, so removing or rotating the key on the host takes effect at once, and the first start on this release replaces the old copy every seat kept.

## [1.30.8] - 2026-12-19

### Changed

- Seats carry the Ashigaru CLI 7.8.16, up from 7.8.15, so they run the commands the Desk released.

## [1.30.7] - 2026-12-19

### Changed

- Seats carry the Ashigaru CLI 7.8.15, up from 7.8.14, so they run the commands the Desk released.

## [1.30.6] - 2026-12-19

### Changed

- Seats carry the Ashigaru CLI 7.8.14, up from 7.8.13, so they run the commands the Desk released.

## [1.30.5] - 2026-12-19

### Changed

- Seats carry the Ashigaru CLI 7.8.13, up from 7.8.12, so they run the commands the Desk released.

## [1.30.4] - 2026-12-18

### Changed

- Seats carry the Ashigaru CLI 7.8.12, up from 7.8.11, so they run the commands the Desk released.

## [1.30.3] - 2026-12-18

### Changed

- Seats carry the Ashigaru CLI 7.8.11, up from 7.8.10, so they run the commands the Desk released.

## [1.30.2] - 2026-12-18

### Changed

- Seats carry the Ashigaru CLI 7.8.10, up from 7.8.9, so they run the commands the Desk released.
- Seats carry the Ashigaru CLI 7.8.9, up from 7.8.7, so they run the commands the Desk released.

## [1.30.1] - 2026-12-18

### Changed

- A nested container gets its own network namespace when the seat has `/dev/net/tun` (a2350).
  The base image's `containers.conf` sets `netns="host"`, so `podman run -p` was dropped without
  a word and a nested listener answered on every seat address. The entrypoint now writes
  `~/.config/containers/containers.conf.d/50-seat-netns.conf` (`netns = "private"`, which is
  pasta) when the device is there and removes it when it is not, because pasta without the
  device fails every nested run, gates included. Nothing changes until a seat's unit adds
  `AddDevice=/dev/net/tun`; the README's "Nested container networking" says who can reach a
  nested listener until then.
- Seats carry the Ashigaru CLI 7.8.7, up from 7.3.1, so they have the current Desk commands, including `update --blocked-on`.

## [1.30.0] - 2026-12-04

### Changed

- A seat's ssh to gloval, exedore, dolza and breetai goes through the Trentina gateway, as GitLab's
  already does (a2171). `/etc/ssh/ssh_config.d/40-claude-seat-ssh.conf` (was `-gitlab.conf`) gives
  each alias a ProxyCommand that passes the alias as typed (`%n`), not `%h`: the seat's own config
  sets an address as HostName, and the gateway takes only a name of two or more labels.
  `ssh-connect-proxy` looks the alias up in the host-provided `/etc/josui/ssh-hosts` (`alias name`
  per line), so the private overlay names stay out of the image; a missing file or alias refuses
  before reaching the gateway. gloval defaults to port 22422. Every seat gets the same file; which
  seat reaches which host is the gateway's grant, so an ungranted host is a refusal with a reason.

## [1.29.0] - 2026-12-04

### Added

- `seat-preview <port>` shows a seat's dev server to the person at its desktop. A seat's
  rootless network is unreachable from the host, so it opens a reverse ssh tunnel onto the
  host's 127.0.0.1, on the seat's own ten ports (Max 1 is 5050-5059, Vertex 1 is 5010-5019).
  The tunnel reconnects on its own until `seat-preview stop`; `seat-preview list` shows what
  is forwarded where. The host must grant the ports: `seat-ssh grant` in crunchtools/josui.
  `--wireguard` also serves it on the host's wg0 address (Max 1: http://192.0.2.20:5050), so
  a phone on the WireGuard network can try it; the relay runs over the same ssh and ends
  with it.
- Scott can press /cc or /clear on a seat's page on the Ashigaru Desk and watch its terminal there (a2316). Every worker seat now runs a small poller beside Claude Code that picks up those button presses, types them into the seat's pane and shows the pane while he watches. It needs the ashigaru package that ships `ashigaru pane` and does nothing, quietly, on a seat without it or without the Desk configured. `JOSUI_PANE=0` turns it off.

### Changed

- ashigaru 7.0.0 -> 7.3.1 (a2318). It carries the self-wrap, which after a seat's CC-DONE runs
  `claude-supervisor clear` from `ashigaru hook next`, and `ashigaru pane`, which the pane poller
  the entrypoint starts runs. The boot gate checks `ashigaru pane` is there.
- claude-supervisor 2.1.0 -> 2.2.1, so a seat's self-wrap can run `claude-supervisor clear`
  and type /clear into its own idle session (a2318). 2.2.0 shipped no packages; 2.2.1 is its
  first installable release. The boot gate checks the image's supervisor offers `clear`.

- ci.yml's `gate` job gains `id-token: write`, so sdlc's scott-rules check can ask the Ashigaru Desk whether Scott approved a fenced rule change (a2271).

### Fixed

- The scroll wheel scrolls the seat's tmux history again instead of paging through Claude
  Code's prompt history: `/etc/tmux.conf` turns tmux mouse handling on. Shift+drag still
  selects text in the terminal.

## [1.28.1] - 2026-12-02

### Fixed

- A seat whose session the Desk ended rejoins on its own (a2168). After 24 hours silent, a
  reassign, a halt or a wrap closed before its /clear, the Desk answers the seat's `next` with a
  stale notice telling the model to ask for /clear; a restarted seat resumes that same session, so
  it and an idle one sat missing until a person typed /clear. `ashigaru-hook next` now hands that
  notice to `/usr/libexec/claude-seat/seat-rejoin`, which types /clear into the seat's own tmux
  pane only when seat-state says it is idle and no person typed into it, the pane is not in
  copy-mode, and its input box is empty (no half-typed text, no dialog), checked just before
  send-keys. It types /clear without Enter, reads the pane again, and sends Enter only when the
  input line is exactly `❯ /clear`; otherwise it refuses, erasing the six characters it typed
  only while the line still ends with them, so a person's keystroke is never submitted or erased.
  It also refuses while a client attached to the pane pressed a key in the last 30 seconds,
  checked before typing and again just before Enter. A lock on the
  hooks' tmpfs keeps two stale `next`s from both typing. It tries once per ended session, at most every 10 minutes, doubling after each try
  the Desk did not register, and succeeds only once the Desk has registered the new session within
  60 seconds; anything else reaches the model as the notice plus why.
- A restarted worker no longer stops at Claude Code's resume questions (resume from summary,
  cold-resume quota, newer model): the entrypoint sets `resumeReturnDismissed`, their "never ask
  again" answer, with the other first-run answers.

## [1.28.0] - 2026-12-01

### Added

- GitLab ssh goes through the Trentina gateway (a2165). `/etc/ssh/ssh_config.d/40-claude-seat-gitlab.conf`
  gives `gitlab.cee.redhat.com` a ProxyCommand, `/usr/libexec/claude-seat/ssh-connect-proxy`, which
  sends `CONNECT host:port` to `HTTPS_PROXY` in python3 (the seat has no ncat or socat) and relays.
  The gateway resolves the name, checks the host-key pin and writes the audit row. No proxy, or a
  refusal, is an error naming the gateway's reason, never a direct dial.

### Fixed

- `.sdlc/bin/sdlc` is sdlc's current bootstrap again: cosign comes from Red Hat's hardened image on registry.access.redhat.com, never ghcr.io (a2130).
- A working seat hears the Desk again (a2118). `ashigaru-hook next` started only at SessionStart
  and exits once it hands over a brief, so a seat at work had no poller and the stall nudge could
  not reach it. Every Stop now re-arms it, async with asyncRewake, under `flock -n -E 0` on a lock
  named for the seat, so turns do not stack pollers. The boot gate checks flock ships.

## [1.27.0] - 2026-11-30

### Added

- A crunchtools clone's pre-push runs Ashigaru's step around sdlc's: `ashigaru hook pre-push
  before` (the Desk refuses a seat that no longer holds the item the push names), the repo's own
  pre-commit pre-push (sdlc, unchanged, now `hooks/pre-push.sdlc` in the git template), then
  `ashigaru hook pre-push after` (records the pass a DONE needs), stopping at the first failure.
  sdlc never calls the Desk. Without an ashigaru that has the step, including the pinned 6.0.2,
  only the repo's own hook runs; the step turns on when the pin moves to a release that ships it.

### Changed

- Ashigaru is pinned to 7.0.0 (was 6.0.2): its pre-push step records the push evidence a DONE
  needs, so the step above is live, and the /ashigaru skill no longer asks for a second-seat review.
- A release moves the image's two version LABELs with pyproject.toml (`version-files`): the 1.27.0
  release PR left them at 1.26.0, and sdlc's PR-time version check refused it.

## [1.26.0] - 2026-11-29

### Fixed

- A container that `sdlc` starts on a seat gets a procfs of its own (a2043,
  crunchtools/ashigaru#288). The base image's
  `containers.rootless.conf.d/20-image_build.conf` bound the seat's `/proc`
  into it, so it saw the seat's pids and a test reading `/proc/<own pid>`
  failed collection. The seats already unmask `/proc`; the image now replaces
  that file without the bind. The boot gate parses every containers.conf the
  image ships and fails if one binds `/proc`, so a renamed or new drop-in in
  the base image cannot bring the bind back.
- A restarted seat's nested podman no longer reports a lock deadlock. The lock
  table in `/dev/shm` starts empty at every seat start while the storage
  volume keeps its old lock numbers; the entrypoint now runs
  `podman system renumber` before Claude starts, and logs rather than stops
  if it fails.

## [1.25.0] - 2026-11-29

### Changed

- claude-supervisor 2.0.0 -> 2.1.0: the repeat-call breaker restarts its run
  at each prompt, so a scheduled `/loop` that runs the same command every
  firing no longer trips it (crunchtools/claude-supervisor#63, RT#1677).

### Fixed

- `[tool.sdlc.image]` names `quay.io/crunchtools/claude`, the repo's own image,
  so sdlc/check passes again (a1879). It still named `developer`, which sdlc
  refuses since the repository was renamed. The boot gate runs
  `localhost/claude:sdlc`, the tag the image build now gives it.
- pyproject.toml carries the release version, which the Ashigaru App checks
  before it tags a release merge. At `0` it refused, so 1.23.0 and 1.24.0
  merged but were never tagged.

## [1.24.0] - 2026-11-27

### Changed

- claude-agent 1.2.0 -> claude-supervisor 2.0.0 (crunchtools/claude-supervisor#35),
  installed from its GitHub release and pinned by hash. The settings are
  `CLAUDE_SUPERVISOR` and `CLAUDE_SUPERVISOR_*`, and the entrypoint runs
  `claude-supervisor run`; `claude-agent` and `CLAUDE_AGENT_*` still resolve
  through 2.x. The tmux socket and session keep the `claude-agent` name.
- Renamed for the software rather than one role (#41): the repository is
  `crunchtools/claude` and the image `quay.io/crunchtools/claude`. In the
  image, `developer-entrypoint` is `claude-entrypoint`,
  `developer-worker-claude` is `claude-worker`, `developer-skills-sync` is
  `claude-skills-sync`, `/usr/libexec/developer` is `/usr/libexec/claude-seat`
  and the seat hooks are `40-claude-seat.json`.
- The parent is podman 6.2.0 on Fedora 45,
  `quay.io/crunchtools/podman-stable:v6.2.0-immutable`, the fleet-signed mirror
  of upstream's amd64 image (a1730). podman 5.8.9's binary carried
  grpc-go 1.72.2, golang.org/x/net 0.57.0 and podman's own fixable Criticals,
  and no Fedora 44 podman build moves grpc (5.8.11 in updates-testing still
  carries 1.72.2); 6.2.0 has grpc 1.84.0. Python is 3.15, so the Ashigaru CLI
  is the release's fc45 RPM. Fedora 45 also clears python3-anyio's Critical
  (4.16.0).
- `.grype.yaml` accepts GHSA-6q48-6c7w-9gw2 in certifi 2026.1.4 only, until
  2026-12-26: Fedora's python3-certifi ships no CA bundle (`certifi.where()` is
  the system trust store), so the emSign roots the advisory is about are not
  in it, and no Fedora build is newer.
- The parent is `quay.io/crunchtools/podman-stable:v5.8.9-immutable`, the
  same digest as `quay.io/podman/stable`'s, mirrored and signed with the fleet
  key by crunchtools/sdlc `scripts/mirror-parent.sh` (a1730). The fleet image
  job refuses an unsigned parent, so the image could not be released since the
  `ci.yml` cutover. The image's content is unchanged.

- Ashigaru CLI 5.3.0 -> 6.0.2 (a1730). A seat whose SessionStart hook timed
  out rejoins through its `next` hook instead of going dark, and a seat keeps
  its key's seat name on tmpfs so `session-start` makes one round trip. Pairs
  with the 6.0.2 Desk (schema 14), which must be deployed first.

### Deprecated
- Until 1.25.0 removes them, the old command and hook paths are links to the new ones.
  `40-developer-seat.json` is not kept, since two copies would run every seat
  hook twice. `quay.io/crunchtools/developer` is not published again: every
  unit on Dolza, Exedore and breetai is repointed to `quay.io/crunchtools/claude`
  in the same change, so nothing auto-updates onto the old name.

## [1.23.0] - 2026-11-23

### Added

- `release.yml`, so a release cut by hand is tagged by the Ashigaru app, the
  only actor the cosign release-tag ruleset lets create `v*.*.*` tags (a965).
  README.md's "How to release" has the steps. The constitution's "no tag
  release" now says what it meant: no tag-triggered build. A tag marks a
  version and builds nothing.
- Gatehouse calls OpenRouter directly when the host mounts its own capped key
  at `/run/secrets/gatehouse-openrouter-key` (a968), so a local review is no
  longer L3-judged by Trentina and paid for twice. `gatehouse.env` names the
  file as `OPENROUTER_API_KEY_FILE` and never holds the key; it needs
  crunchtools/sdlc 0.12.0 to mount the file into the gate. With no key file the
  gateway route is unchanged.
- A fresh seat commits with no manual setup (a1124). With no `JOSUI_GIT_NAME`
  or `JOSUI_GIT_EMAIL`, a named seat's git identity is the fleet's
  `Claude ($JOSUI_NAME) <noreply@anthropic.com>`, and `/etc/gitconfig` gives
  any clone whose remote is `https://github.com/crunchtools/...` pre-commit's
  pre-commit, pre-merge-commit and pre-push hooks through `core.hooksPath`, so
  `sdlc commit`'s hooks-installed gate passes first time. Other clones get no
  hooks.

### Fixed

- `gatehouse.env` planted as a symlink to a directory no longer takes the
  gateway token inside that directory: the rename is `mv -T`.

### Changed

- The entrypoint now says what the gateway-address pin (#89) needs from the
  host: the gateway container keeps a fixed bridge address. Resolved once at
  seat start, an address that moves on a gateway restart breaks every seat's
  pre-push Gatehouse until the seat restarts. Dolza's gateway is now pinned.

## [1.22.0] - 2026-11-21

### Changed

- Ashigaru CLI 5.2.0 -> 5.3.0. The /ashigaru skill text now treats Renovate
  PRs like Dependabot's; pairs with the 5.3.0 Desk.

## [1.21.0] - 2026-11-21

### Fixed
- Ashigaru CLI 5.1.0 -> 5.2.0. Prime can no longer hand an item to one seat
  while another seat's hook has already claimed it: create-and-assign is one
  request, and an assign over a held item is refused. Needs the 5.2.0 Desk,
  which is deployed.

## [1.20.0] - 2026-11-20

### Changed
- Ashigaru CLI 5.0.1 -> 5.1.0. Seats keep no local Ashigaru state: every request
  names its Claude Code session, so a seat whose `~/.local` is not writable no
  longer drops off the Desk board. Needs the 5.1.0 Desk, which is deployed.

## [1.19.1] - 2026-11-20

### Fixed
- Ashigaru CLI 5.0.0 -> 5.0.1. An idle seat stays on the Desk board instead of
  showing `missing`: `ashigaru hook next` keeps checking in every 3 minutes
  rather than exiting when the Desk says the seat cannot take work.

## [1.19.0] - 2026-11-20

### Changed
- Ashigaru CLI 4.2.0 -> 5.0.0. The seat hooks register each Claude Code session
  with the Desk and send its epoch and session on every request, so the Desk
  refuses writes from a session it has ended or replaced; CLI writes carry the
  item version (If-Match). Needs the 5.0.0 Desk, which is deployed.

## [1.18.2] - 2026-11-19

### Changed
- Constitution 3.1.0: Attended mode names Josui Prime's brief through the
  Ashigaru Desk as a sanctioned input, gated by `autodispatch` and an idle,
  free seat. Docs only. #101

## [1.18.1] - 2026-11-19

### Fixed
- The Desk's `ashigaru hook next` SessionStart hook also runs on `resume`.
  Seats restart with `claude --resume`, so with only `startup|clear` no seat
  asked the Desk for work after a restart. `compact` stays excluded; the Desk
  only claims for an idle, free seat, so a resumed busy seat is not handed work.

## [1.18.0] - 2026-11-19

### Added
- Seats can be handed work by the Desk itself: a SessionStart hook (startup and
  `/clear`, async with `asyncRewake`) runs `ashigaru hook next`, which waits for
  the Desk to assign this free seat an item and wakes the session with Prime's
  brief. Nothing flows until the Desk's `autodispatch` mark is `on`.

### Changed
- The Ashigaru CLI moves from 4.0.2 to 4.2.0: bare `ashigaru work` is the seat
  board, with `--markdown` and `--wide`.

## [1.17.2] - 2026-11-19

### Changed
- The Ashigaru CLI moves from 3.3.0 to 4.0.2, matching the Desk. 3.3.0 dropped the
  fields the 4.x Desk already sends: the seat tally, open count, queue and catch-up.

### Fixed
- Gatehouse gates no longer "COULD NOT RUN" on seats whose gateway URL names
  the gateway over plain http (`http://trentina:8019`, the Vertex seats)
  (#89). Gatehouse accepts plain http only to a literal private address, so
  the entrypoint resolves the name once at start and writes the address into
  `gatehouse.env` when it is private. A name resolving to a public address, or
  to nothing, is left for Gatehouse to refuse; https and literal addresses are
  untouched.

### Changed
- Gatehouse triage gets `review_result` from the review job, so a pull request
  whose review died before posting anything is held instead of passing.
- Promote signs the image with the fleet cosign key (`sign: true`), because
  bootc hosts are moving to trust only signed `quay.io/crunchtools` images
  (crunchtools/rhel10-bootc-server#47). Needs the repo's `cosign-signing`
  environment to hold `COSIGN_PRIVATE_KEY` and `COSIGN_PASSWORD`.
- The container release runs constitution v1.51.0's `container-release.yml`
  (was v1.46.0) and grants it `issues: write`, so a failed scheduled rebuild
  opens an issue instead of only warning. A `v*` promote now also refuses an
  image whose `version` label names a different release of this repo. The release PR
  must keep moving the Containerfile label along with the other version strings.

## [1.17.1] - 2026-11-18

### Fixed
- `podman build` in a seat no longer runs out of space on the 1 GB `/var/tmp`
  tmpfs: `/etc/containers/containers.conf.d/50-image-copy-tmp-dir.conf` sets
  `image_copy_tmp_dir = "storage"`, so podman and buildah stage under the
  nested engine's storage volume. The entrypoint creates that directory
  (`~/.local/share/containers/storage/tmp`), which buildah will not. The
  units' `/var/tmp` cap stays as it is.

## [1.17.0] - 2026-11-18

### Added
- The `/ashigaru` skill, from the Ashigaru RPM, linked into Claude Code's
  managed skills folder (`/etc/claude-code/.claude/skills/ashigaru`), so every
  seat and Josui Prime can run it. josui-skills' `/agents` is unchanged.
- `ASHIGARU_URL` defaults to `https://ashigaru.crunchtools.com`. The key still
  comes only from the unit; without it `ashigaru` says "no API key" and
  ashigaru-hook stays silent.

### Changed
- Ashigaru 3.0.0 to 3.3.0 (`ASHIGARU_VERSION`, `ASHIGARU_SHA256`).

## [1.16.0] - 2026-11-18

### Added
- `TRENTINA_MCP_TOKEN_FILE`: the entrypoint reads the gateway token from that
  file, stripping one trailing newline, and it wins over `TRENTINA_MCP_TOKEN`.
  A file that is missing, unreadable, empty, over 4096 bytes, holds a NUL or
  is more than one line stops the start with a message naming the variable,
  never the value (#77).

### Fixed
- Managed settings deny `EnterPlanMode`. A seat that entered plan mode left it
  through ExitPlanMode's approval dialog, which only a person at the pane can
  answer and a cross-session message cannot, so a dispatched seat waited there
  overnight (a314). The brief a seat is dispatched with is the approved plan.
- `developer-skills-sync` no longer reports `state=current` when this pass's
  fetch failed. A checkout whose fetches always fail (a 401 from GitHub) kept
  comparing HEAD with a stale `origin/main` and read current with `fetched=0`.
  It now writes `state=stale`, aged from `drift_since`, so `check_skills_sync.sh`
  warns after an hour and goes critical after six.

## [1.15.0] - 2026-11-18

### Added
- The `ashigaru` CLI, from the Ashigaru 3.x release RPM (`ASHIGARU_VERSION`,
  pinned to 3.0.0), checked against `ASHIGARU_SHA256` before it is installed.
- Managed hooks run `/usr/libexec/developer/ashigaru-hook` beside seat-state
  on SessionStart, UserPromptSubmit, Stop, StopFailure and the idle_prompt
  Notification, reporting the seat's turn and task to the Desk through
  `ashigaru hook`. It does nothing until the seat has `ASHIGARU_URL` and a key
  (`ASHIGARU_API_KEY_FILE` or `ASHIGARU_API_KEY`). seat-state stays until the
  cutover.

### Fixed
- `sdlc` runs a converted repo's own `.sdlc/bin/sdlc` instead of exiting 2
  for want of a pinned python-sdlc `rev:`.

## [1.14.1] - 2026-11-17

### Fixed
- seat-state's handlers take an exclusive flock on
  `~/.claude/.seat-state.lock` around their read-modify-write, so two hooks
  running at once cannot interleave. An `idle_prompt` leaves alone a turn
  that started less than a minute ago: the notice comes at least that long
  after the turn it reports on, so a younger turn is a prompt that landed
  meanwhile, and the seat no longer reads idle while busy. A `turn_started`
  that is missing, malformed or has no timezone ends the turn.

## [1.14.0] - 2026-11-17

### Fixed
- seat-state treats a background task's result (a prompt opening with
  `<task-notification>`) like a peer's message: the turn is active, and
  `state`, `owner` and `task` are left alone, instead of the seat turning
  busy/manual with the XML as its task (#61).
- A turn interrupted with Esc no longer reads `active` until the next turn
  ends. A managed `Notification` hook on `idle_prompt`, which Claude Code
  sends a minute after any turn ends, interrupted ones included, runs
  `seat-state stop`. A seat that is already idle keeps its `turn_ended`.

### Added
- seat-state records each turn (#46): every prompt, a peer's message
  included, writes `turn: active` and `turn_started`; managed `Stop` and
  `StopFailure` hooks write `turn: idle` and `turn_ended`. A start or resume
  is idle too, so a seat that died mid-turn does not read active forever.
  /agents can check the turn before it types `/clear` instead of scraping the
  pane for a spinner.

## [1.13.0] - 2026-11-17

### Added
- A josui-skills merge reaches a running seat (#42, #48). `developer-skills-sync`
  runs at start, as the inline block did, and then every
  `JOSUI_SKILLS_SYNC_INTERVAL` seconds (600) in the background: it moves the
  checkout to the default branch, fetches, and fast-forwards. It never merges
  or resets, so a diverged checkout is left as it is and logged every pass.
  Skill links are updated one at a time, so a new skill appears and a removed
  one goes without a restart, and a running session never sees an empty
  skills directory. A checkout the seat cannot write (Dolza's shared one,
  read-only everywhere but Josui Prime) is only relinked. The loop is not
  supervised, so a sync that dies never takes the seat down, and it is
  stopped at every exit.
- Each pass over a checkout the seat can write records one `SKILLSSYNC`
  line in `.git/skills-sync.status` (state, HEAD, origin, when the drift
  began, the last good fetch); on Dolza that is Josui Prime's.
  `deploy/` holds the host side: `skills-sync-push` and a 10-minute user
  timer for Dolza and for Exedore copy those lines to
  `pcloud:Monitoring/SkillsSync/<host>.<seat>`, where nagios-agent's
  `check_skills_sync.sh` alerts on drift older than an hour.

### Changed
- claude-agent 1.2.0 (was 1.1.0): it requires tmux >= 3.2, logs keys it
  drops, and carries the supervisor fixes from crunchtools/claude-agent
  #30-#33.

### Fixed
- The background skills sync no longer ends without a word when its sleep
  is killed from outside: the loop is not under `set -e`, so the next pass
  just runs early (#49, review of #48).
- A checkout that cannot be fast-forwarded logs one line a pass with git's
  own reason, not git's hint block every ten minutes.
- `deploy/`: Exedore's push timer is a system unit. Its seats run under
  root's podman and root has no linger, so a user timer would never have
  fired. It reads `/etc/rclone.conf`, where Exedore keeps the `pcloud:`
  remote, and runs sandboxed. The README gives the install order (#51).

## [1.12.0] - 2026-11-17

### Added
- Seat state for /agents (#44). A managed hook writes
  `~/.claude/seat-state.json`: a prompt a person types marks the seat busy
  and manual, with the session's first prompt as its task; a cross-session
  message, which reaches the same hook, changes nothing. `/clear` frees the
  seat and pins the new conversation's UUID, so `developer-worker-claude`
  does not resume the cleared one after a respawn.
- Managed `autoCompactWindow: 500000`, so seats compact well before their
  conversations get huge.
- An empty skills volume is cloned from `crunchtools/josui-skills` at start
  (#42); an existing checkout is fast-forwarded as before.

### Fixed
- `org.opencontainers.image.version` is this image's release, not the base
  image's (it read 5.8.9 on 1.11.0). The boot check fails the build when it
  and `version` disagree.

## [1.11.0] - 2026-11-16

### Changed
- A worker seat (`JOSUI_MODE=worker`) keeps one conversation, and so one
  claude.ai Remote Control entry, across restarts instead of adding a new
  one each time. The new `developer-worker-claude` pins a session UUID in
  `~/.config/josui/session-id`, resumes it (`--resume <uuid>`) when its
  transcript holds a user turn, and otherwise starts it (`--session-id
  <uuid>`). A transcript with no conversation in it (empty, corrupt, only
  metadata), on which Claude Code exits 1, gets a new UUID rather than a
  respawn loop. A conversation run by hand in the work dir is never taken
  over. The tmux pane runs the wrapper; the texted worker (Josui Prime) runs
  it through claude-agent's `CLAUDE_AGENT_CLAUDE`. It decides at every
  launch, so the pane-died hook and `CLAUDE_AGENT_RESPAWN` resume too.

### Fixed
- The entrypoint's usage comment names this image, not the retired
  `quay.io/crunchtools/josui` (crunchtools/josui#71).

## [1.10.0] - 2026-11-16

### Changed
- claude-agent 1.1.0 (was 1.0.1): it holds Claude Code in tmux itself, on a
  server of its own. A texted worker (Josui Prime) no longer gets a `dev`
  session running `claude-agent attach --rw` in a loop, which would now nest
  tmux; a person attaches with `podman exec -it <service> claude-agent attach
  --rw`, and the startup line says so. Worker seats without a homeserver are
  unchanged.

## [1.9.1] - 2026-11-16

### Fixed
- `PYTEST_XDIST_AUTO_NUM_WORKERS=4` in the image. A repo with `-n auto` in its
  pytest addopts (trentina) started 24 xdist workers on a 24-core host, ~280 MB
  each, past the seat's memory limit; the OOM killer took the Claude session
  with them, three times on Exedore in one night. An explicit `-n N` still wins.

## [1.9.0] - 2026-11-14

### Added
- ssh for Dolza admin seats (constitution 3.0.0): a unit that mounts a seat's
  key, ssh config and known_hosts at `JOSUI_SSH_DIR` gets them copied to tmpfs
  (`JOSUI_SSH_RUNTIME`, default `/tmp/josui-ssh`) with `~/.ssh` linked there,
  so no key is ever written to the `$HOME` volume. With nothing mounted,
  nothing happens.

## [1.8.2] - 2026-11-14

### Fixed
- `LANG=C.UTF-8` in the image. `podman exec -it <seat> tmux attach -t dev`
  had no locale, so tmux replaced every non-ASCII character with `_` and the
  Claude Code screen came out garbled.

## [1.8.1] - 2026-11-14

### Fixed
- claude-agent 1.0.1 (was 0.2.1): the Matrix bridge names itself, so a
  homeserver behind Cloudflare no longer refuses it with error 1010. Josui
  Prime's texting depends on it.

## [1.8.0] - 2026-11-14

### Added

- A worker with `JOSUI_MATRIX_HOMESERVER` (Josui Prime, texted over RCS) runs
  its one session under `claude-agent run`, so texts, Remote Control, voice
  and the terminal all reach the same conversation. tmux window 0 runs
  `claude-agent attach --rw`.

## [1.7.0] - 2026-11-14

### Added

- Josui Prime runs this image (worker mode with `JOSUI_RC=1`), replacing the
  separate UBI `josui` image for the dispatcher.

### Fixed

- A person's acceptance of the Bypass Permissions warning survives a restart.
  The mounted `settings.json` replaced it at every start, so each restart
  asked again and a respawned worker waited at the warning.

## [1.6.0] - 2026-11-12

### Fixed

- `:latest` follows the gated `:main` (`cascade: true`). With no tag releases it
  had frozen on the last image built before build-once (RT#1550).

### Changed

- Builds move to constitution v1.39.1's container-release workflow: build once, gate the pushed digest (the toolchain check, run with podman against the digest), promote by digest. This image does not tag-release: `:main` follows merges and the units pull `:main`. GHCR is dropped; Quay.io is the only registry. RT#1550

## [1.5.1] - 2026-11-08

### Fixed

- The image carries a `version` label (1.5.0). The release sweep moves the
  version in tracked files, and with none stating it outside the changelog it
  refused to cut this repository's next release.

## [1.5.0] - 2026-11-07

### Changed

- **Gatehouse gets its own LLM endpoint on the gateway**, not the one the L3
  defense judge uses. `GATEHOUSE_LLM_BASE_URL` now derives
  `/proxy/llm/openrouter-gatehouse/v1`. The gateway serves OpenRouter twice
  under two names, because `llm_keys` is *both* the judge's credential
  (resolved by `defense.provider`) and what the proxy injects on
  `/proxy/llm/<name>` — so one provider forced judging and Gatehouse onto one
  key and made per-function spend unreadable. Two names, two keys, one
  upstream, and all Gatehouse usage lands on the Gatehouse key wherever it
  runs: seats, breetai, CI and Ashigaru. RT#1559

### Fixed

- **A seat runs the skills repository's default branch, whatever its volume
  was seeded with.** The entrypoint pulled whichever branch the checkout was
  on. A volume left on a feature branch therefore pulled that branch's upstream
  on every start, which never moved, and reported success: developer1 ran
  skills three weeks and 91 commits behind `main`, and `/feature` still sent
  deploys to lotor. It now refreshes `origin/HEAD`, moves to that branch, and
  then pulls. A move that would overwrite local changes is refused and logged,
  and the checkout keeps working as it is.

## [1.4.0] - 2026-11-07

### Changed

- **Gatehouse reviews through the gateway, not straight to OpenRouter.**
  `developer-entrypoint` now writes `~/.config/mcp-env/gatehouse.env` itself,
  setting `GATEHOUSE_LLM_BASE_URL` to the gateway's
  `/proxy/llm/openrouter/v1` route and using the seat's own
  `TRENTINA_MCP_TOKEN` as the key. The URL's origin is derived from
  `TRENTINA_MCP_URL` and is not settable on its own: this file carries the
  gateway token, so anything able to set the URL independently could redirect
  that token. Gatehouse's own review of the change raised that, correctly.
  A `gatehouse.env` in the mount **wins**, and
  the entrypoint writes nothing when one is there, so deploying this image
  changes nothing by itself. Deleting the mounted key is the cutover, per
  seat; re-placing it is the rollback. A seat with no gateway token or no
  gateway URL also leaves the mount alone, because failing there would take
  away the only Gatehouse it can run.

### Deprecated

- **The mounted OpenRouter API key.** It is a second, spendable copy of a
  credential the gateway already holds, with no per-seat accounting and no
  revocation short of editing files on gloval. Its *route* was never outside
  the gateway — `openrouter.ai` is on the profile's egress allowlist and the
  CONNECT proxy carries the traffic — but the key is. This release makes the
  gateway route available; removing the key is an operator step, taken once
  every repo a seat pushes is pinned to python-sdlc v0.5.2 or later, and the
  `openrouter.ai` egress grant comes off with it. RT#1559

  **The floor is per pushed repo, not per image.** A seat's gate runs
  Gatehouse out of the python-sdlc image at the rev the *pushed repo* pins, so
  this image cannot raise that floor for anything but itself. At the time of
  writing `trentina`, `josui` and `acquacotta` pin v0.5.1, `rotv` v0.5.0 and
  `claude-agent` v0.3.6 — all baking Gatehouse below 0.24.0. Deleting the key
  before those move would turn their push gates into 401s.

- **The pinned `python-sdlc` rev moves to v0.5.2**, which bakes Gatehouse
  0.24.0. That is a requirement of the change above, not housekeeping: 0.23.0
  and earlier ignore `GATEHOUSE_LLM_BASE_URL` and would send the gateway token
  to openrouter.ai as an OpenRouter key — a 401 on every push gate on every
  seat. 0.24.0 is also where a plaintext base URL to a private address became
  acceptable, which this route needs because the gateway has no TLS listener
  on the container bridge (crunchtools/gatehouse#115). The rev and the
  entrypoint function move together.

### Verified

- The gateway's LLM route answers from both the seat and the nested gate
  container that actually runs Gatehouse (`podman run` inside the seat
  inherits the seat's proxy environment and empty `resolv.conf`, so it is
  fenced the same way). Gatehouse's
  `provider: {"zdr": true, "data_collection": "deny"}` is an allowed key on
  the gateway's OpenRouter shape and the body is forwarded verbatim, so the
  zero-retention guarantee survives the move — the gateway returned 200 rather
  than refusing it as an unknown parameter.

## [1.3.0] - 2026-11-06

### Fixed

- **The GHCR mirror pushes, and the `continue-on-error` guard is gone.** Scott
  added `crunchtools/developer` to the existing package's *Manage Actions
  access* on 2026-11-06; the next run pushed clean to both registries. The
  package had been created by `crunchtools/josui` at 57c8e37, when this image
  was that repo's `Containerfile.dev`, and was still linked there, so this
  repo's token was granted nothing on it. RT#1556

### Changed

- **`permissions.defaultMode` is not used, and is not shipped.** It was added to
  one seat on gloval to make Remote Control sessions start in
  `bypassPermissions`. Scott tested write and delete from his phone in all three
  seats on 2026-11-06 and all three worked unprompted, while only that one seat
  carried the setting — so `JOSUI_PERMISSION_MODE` in the unit environment,
  which reaches each spawned child as `--permission-mode bypassPermissions`, is
  what carries it, and the claude.ai app does not override it per session. The
  setting was removed from that seat rather than rolled into this image: two
  mechanisms for one behaviour is how a later change breaks something nobody
  can explain. RT#1556

## [1.2.1] - 2026-11-06

### Fixed

- **A wrong explanation, which is a defect in its own right.** The 1.2.0 note
  and the workflow comment both said the GHCR mirror failed because
  `ghcr.io/crunchtools/developer` did not exist and CI could not create it. The
  package does exist, is publicly readable, and was created by
  `crunchtools/josui` at 57c8e37 when this image lived there; it is still linked
  to that repository, so this repo's `GITHUB_TOKEN` is granted nothing on it.

  Left standing, that comment sends the next person to create a package that is
  already there, watch the push fail again, and conclude the registry is broken.
  The real fix is one grant on the existing package — its settings, Manage
  Actions access, add `crunchtools/developer` with Write — after which the
  `continue-on-error` guard comes off. RT#1556

## [1.2.0] - 2026-11-06

### Added

- **`sdlc` on `PATH`.** The pre-push hook always found it, because pre-commit
  manages its own cache; a person typing in a seat's terminal did not, and
  running a repository's own gates by hand is what this image is for. The
  wrapper reads the `rev:` the repo pins for python-sdlc, clones that exact tag
  once into `~/.cache/crunchtools-sdlc`, and execs its launcher.

  It never guesses a version. python-sdlc's contract is that the `rev:` line
  fixes the launcher, the image and every tool in it for this machine and for
  CI, which read the same line — so a wrapper that defaulted would hand back a
  verdict CI does not share. No repo, no config, no python-sdlc entry, or a rev
  that is not a plain tag all exit 2, which is python-sdlc's own "could not
  run" and never to be worked around.

  Closes the last item of crunchtools/developer#2.

RT#1556

### Changed

- The GHCR mirror push is `continue-on-error`. It fails with
  `denied: permission_denied: write_package` on every merge. Quay is what
  production pulls and it succeeds; a default branch left red over a mirror only
  teaches the fleet's red-branch alert to be ignored. RT#1556

  **Corrected in 1.2.1:** this entry first said the package did not exist and
  that `GITHUB_TOKEN` could not create one. Both are wrong.
  `ghcr.io/crunchtools/developer` exists and is publicly readable; it was
  created by [crunchtools/josui](https://github.com/crunchtools/josui) at
  57c8e37, when this image was that repo's `Containerfile.dev`, and is still
  linked to that repository. The token here is scoped to this repo, which the
  package grants nothing. The fix is a grant on the existing package, not a
  creation.

## [1.1.0] - 2026-11-06

### Added

- **What a seat needs before `sdlc push` can run**, in the image rather than
  applied by hand to one container. Nothing is shared between developer1,
  developer2 and developer3 — separate state, nested-image, audit, skills and
  identity mounts, no overlap — so a fix applied to one seat exists only there,
  which is how these came to be hand-applied in the first place.
  - A git identity from `JOSUI_GIT_NAME` and `JOSUI_GIT_EMAIL`, set only when
    nothing is configured already, plus `advice.detachedHead false` because a
    pinned tool is cloned at its tag.
  - `*.env` files from a read-only `/etc/josui/mcp-env` mount, installed to
    `~/.config/mcp-env` at 0600, the way the identity is. Gatehouse dies
    without `gatehouse.env`, and that file holds an API key, so it belongs in a
    mount: not in the image, and not in the environment where `envscrub` would
    find it.

  Measured on developer3 against a trentina clone: the tier went from two gates
  reporting `COULD NOT RUN` to **293s, against 416s on the laptop** the same
  night, with mypy, gourmand, semgrep, pip-audit, constitution, codeql and
  gatehouse all green.

### Documented

- The two seat needs the image cannot supply on its own, both measured: `NO_PROXY`
  must list loopback, because podman passes `HTTP(S)_PROXY` into every nested
  gate container by default and a test talking to its own local server is
  otherwise tunnelled to the gateway; and the constitution checkout must be
  seeded per inherited version, because `sdlc`'s validator runs with `HOME=/tmp`
  and its plain clone never sees the gateway's `insteadOf` rewrite.

RT#1556

## [1.0.0] - 2026-11-06

### Added

- Extracted from [crunchtools/josui](https://github.com/crunchtools/josui) 0.8.0,
  where this image was `Containerfile.dev`. It publishes the same names —
  `quay.io/crunchtools/developer` and `ghcr.io/crunchtools/developer` — because
  the name was already right; what moved is where it is built. It lives here
  because the two images are expected to diverge, and a repo called josui is
  the wrong home for an image that is deliberately not one.
- The entrypoint is `developer-entrypoint`, and the tests run against it. The
  `JOSUI_*` environment prefix and the `/etc/josui`, `/var/lib/josui`,
  `/var/log/josui` mount paths are inherited unchanged: the three units on
  gloval were written against that contract, and renaming it is its own change
  with a window where both prefixes are accepted, not a flag day bundled into
  a move.
- Its own constitution (1.0.0), carrying the measurements that justify what
  this image is allowed to do: the five-capability set for nested podman,
  `label=disable` with the finding that no AVC exists to write a policy module
  from, `unmask=/proc/*`, the unprivileged UID map, and the fact that Remote
  Control liveness is not monitorable from inside.

RT#1556
