# claude — the crunchtools build of Claude Code in a container, for agents
# that build the fleet and the one that dispatches them
#
# Published as `claude`; it was `developer` until crunchtools/claude#41. The
# image is tooling; who runs in it is decided by the unit's mounts. Josui
# Prime runs it with Prime's identity and state, as the dispatcher on dolza.
# The workers (Vertex 1-4 on dolza, Max 1-4 on exedore) run it with the
# developer identity, their own Trentina profile and their own state, and
# none of them is given Prime's.
#
# It began as Containerfile.dev in crunchtools/josui, sharing that image's
# entrypoint and mount contract. It lives here now because the two are expected
# to diverge, and a repo named josui is the wrong home for an image that is not
# one (RT#1556). The mount contract is still josui's, deliberately: the units
# that run this image were written against it, and the JOSUI_* environment
# prefix is inherited for the same reason. Renaming that prefix is its own
# change, with a window where both are accepted — not a flag day bundled into
# a move.
#
# What it adds on top: a toolchain — python, uv, node, tmux — and a container
# engine, so an agent working in it can run a repo's real gates instead of
# waiting for CI to render them.
#
# WHY A DIFFERENT BASE, AND NOT `FROM josui`: a dev agent has to RUN
# containers, not only build them -- `sdlc` launches every check inside
# python-sdlc. On UBI 10 a nested `podman run` fails with "mount `proc` to
# `proc`: Operation not permitted", ruled out by measurement in
# crunchtools/gha-runner's Containerfile against crun versions, storage
# drivers, every userns/netns combination and --privileged. quay.io/podman/stable
# is the upstream project's own podman-in-podman image and does it correctly.
# The digest below is the one gha-runner already runs on gloval, so the two
# images share the host's layer cache.
#
# WHAT THIS COSTS, measured on gloval rather than assumed (2026-11-05,
# RT#1556). A container running this image needs, and needs no more than:
#
#   --device /dev/fuse
#   --cap-drop=all --cap-add=setuid,setgid,sys_chroot,chown,setfcap
#   --security-opt label=disable
#   the nested engine's storage on a volume (the root filesystem can stay
#   --read-only, with tmpfs on /tmp, /var/tmp and /run)
#
# How that set was arrived at: --cap-drop=all alone fails with "newuidmap:
# operation not permitted"; adding setuid and setgid gets past newuidmap and
# then fails unpacking a layer ("after fallback to chroot"); sys_chroot is the
# one that fixes it; chown and setfcap are kept because a layer carrying
# either needs them. That is 5 of podman's 11 default capabilities -- no
# SYS_ADMIN, no DAC_OVERRIDE, no MKNOD, not privileged. With SELinux
# enforcing the nested PULL works and the nested RUN fails with "crun: read
# from sync socket: Connection reset by peer", which is what label=disable is
# for; it is set on these containers only, and every other container on the
# host keeps its confinement.
#
# Josui Prime runs this image too, and gets none of those flags: it
# dispatches rather than builds, so it never runs a nested engine, and it keeps
# its SELinux label. The flags belong to the unit, not to the image.
#
# The parent is quay.io/podman/stable, mirrored at the same digest into
# quay.io/crunchtools/podman-stable and signed with the fleet key
# (crunchtools/sdlc scripts/mirror-parent.sh): the image job trusts no
# unsigned parent.

FROM quay.io/crunchtools/podman-stable:v6.2.0-immutable@sha256:39a21e7832dbf018803aae152b421fc589563678e2559d36125a9cc4aba2617a

LABEL maintainer="fatherlinux <scott.mccarty@crunchtools.com>"
LABEL version="1.31.1"
# The base sets this to its own release; the image reports ours.
LABEL org.opencontainers.image.version="1.31.1"
LABEL description="claude - the crunchtools build of Claude Code: a toolchain and nested podman for development agents"

# The same versions the production image runs. A new Claude Code or
# claude-supervisor is tested on Josui Prime before it reaches a dev container:
# bump both files together, by hand.
ARG CLAUDE_CODE_VERSION=2.1.354
# claude-supervisor (was claude-agent; the 1.x names still resolve through
# 2.x) comes from its GitHub release, like ashigaru below, pinned by the
# release's SHA256SUMS: one hash per RPM. A bump is the version, the three
# hashes, and the version in the boot gate (tests/image/boot-check.sh).
ARG CLAUDE_SUPERVISOR_VERSION=2.2.1
ARG CLAUDE_SUPERVISOR_SHA256=5921d2019ba32142ba9f53cb8a9e0854f07e70ba3c88be86d2ae7b8582f0c851
ARG CLAUDE_SUPERVISOR_MATRIX_SHA256=3e3a8909879c7b1b7ca0704256ea7779e637bb1ca70ba085fb9774a3dfff14d5
ARG CLAUDE_SUPERVISOR_TRENTINA_SHA256=eb06dab4744385ffca859fe93f083cf08d9dc5688dcc1a3e314aee4e42979982
# The Ashigaru CLI, whose `ashigaru hook` reports this seat to the Desk. 3.x
# is a Python package shipped as an RPM on each GitHub release, built on
# fedora:43, fedora:45 and centos:stream10; the fc45 build is noarch against Python 3.15,
# which is this base's too. A bump is these two lines -- the version and the
# sha256 of that release's fc45 RPM -- plus the two version pins in the boot
# gate (tests/image/boot-check.sh), which check the image independently.
# Only one RPM is installed (noarch, one dist), so one hash covers it.
ARG ASHIGARU_VERSION=7.9.1
ARG ASHIGARU_SHA256=66b1f91248d4edd08a8498701928827ccb886f2a8d5e2310544341694f76f8c5

USER 0

# Anthropic's signed repository for claude-code and crunchtools' for
# claude-agent, keys imported up front (constitution XIV: repository
# definitions and keys may live in an image). The crunchtools repo sets
# repo_gpgcheck=1, so dnf needs the key in its own keyring too -- hence -y on
# every dnf below, which answers the key prompt rather than hanging on it.
# The latest channel, not stable: stable runs about a week behind and skips
# releases, and CLAUDE_CODE_VERSION pins one exact release either way, so the
# fleet's 7-day release-age rule is what decides the version, not the channel.
RUN rpm --import https://downloads.claude.ai/keys/claude-code.asc && \
    rpm --import https://crunchtools.github.io/packages/crunchtools.asc && \
    printf '%s\n' '[claude-code]' 'name=Claude Code' \
        'baseurl=https://downloads.claude.ai/claude-code/rpm/latest' \
        'enabled=1' 'gpgcheck=1' 'gpgkey=https://downloads.claude.ai/keys/claude-code.asc' \
        > /etc/yum.repos.d/claude-code.repo && \
    curl -fsSL -o /etc/yum.repos.d/crunchtools.repo \
        https://crunchtools.github.io/packages/rpm/crunchtools.repo

# Fedora 45's python3 is 3.15, which meets Trentina's requires-python (3.14+),
# so nothing here fetches a Python runtime at run time. uv and pre-commit
# come from the distribution for the same reason: a dev container's network is
# an allowlist, and every tool it has to download is another host on it.
#
# tmux is how a person reaches the live session (README, "Attaching").
# nodejs-full-i18n: without the locale data, tests that format a date pass in
# a site's own container and fail here.
# `upgrade` before `install`, and it is load-bearing rather than tidiness:
# Trivy cannot scan Fedora packages ("Unsupported os family"), and the base is
# pinned by digest, so this line is the ONLY thing in the pipeline that moves
# the OS layer forward. It runs on every weekly `parent-image-updated` rebuild.
RUN dnf -y upgrade && \
    dnf -y install --setopt=install_weak_deps=0 \
        git-core git openssh-clients jq tar gzip findutils diffutils which \
        procps-ng hostname rsync less sqlite ripgrep tmux \
        python3 python3-devel python3-pip gcc make \
        uv pre-commit \
        nodejs nodejs-full-i18n npm \
        "claude-code-${CLAUDE_CODE_VERSION}" && \
    dnf -y clean all && \
    rm -rf /var/cache/dnf && \
    claude --version && \
    python3 -c 'import sys; assert sys.version_info[:2] >= (3, 14), sys.version' && \
    uv --version && tmux -V && podman --version

# claude-supervisor 2.2.1 straight from its release, each RPM checked against
# its pinned hash (the RPMs are unsigned; the hash is what was reviewed). Its
# packages Obsolete the claude-agent ones, and /usr/bin/claude-agent is a link.
RUN base="https://github.com/crunchtools/claude-supervisor/releases/download/v${CLAUDE_SUPERVISOR_VERSION}" && \
    v="${CLAUDE_SUPERVISOR_VERSION}-1.noarch.rpm" && \
    cd /tmp && \
    for p in claude-supervisor claude-supervisor-matrix claude-supervisor-trentina; do \
        curl -fsSL -o "$p-$v" "$base/$p-$v"; done && \
    printf '%s  %s\n' \
        "$CLAUDE_SUPERVISOR_SHA256" "claude-supervisor-$v" \
        "$CLAUDE_SUPERVISOR_MATRIX_SHA256" "claude-supervisor-matrix-$v" \
        "$CLAUDE_SUPERVISOR_TRENTINA_SHA256" "claude-supervisor-trentina-$v" \
        | sha256sum -c --strict - && \
    dnf -y install --setopt=install_weak_deps=0 ./claude-supervisor*-"$v" && \
    rm -f ./claude-supervisor*-"$v" && \
    dnf -y clean all && \
    rm -rf /var/cache/dnf && \
    test "$(claude-supervisor --version)" = "claude-supervisor ${CLAUDE_SUPERVISOR_VERSION}" && \
    claude-agent --version > /dev/null

# Straight from the release, not from a dnf repository: the crunchtools repo
# does not carry ashigaru, and a release that has no RPM attached fails the
# build here rather than shipping a seat without the CLI. The RPM is unsigned
# and rpm.yml uploads with --clobber, so the asset at that URL can be replaced:
# the pinned hash, not TLS, is what says this is the file that was reviewed.
#
# The RPM ships the /ashigaru skill under /usr/share/ashigaru/skills. HOME is
# a volume, so ~/.claude/skills cannot carry it: it is linked into Claude
# Code's managed skills folder, /etc/claude-code/.claude/skills, which every
# session loads beside the josui-skills links in ~/.claude/skills. A link, not
# a copy, so a version bump brings its own skill with it.
RUN rpm=/tmp/ashigaru-${ASHIGARU_VERSION}-1.fc45.noarch.rpm && \
    curl -fsSL -o "$rpm" \
        "https://github.com/crunchtools/ashigaru/releases/download/v${ASHIGARU_VERSION}/${rpm##*/}" && \
    echo "${ASHIGARU_SHA256}  $rpm" | sha256sum -c --strict - && \
    dnf -y install --setopt=install_weak_deps=0 "$rpm" && \
    rm -f "$rpm" && \
    dnf -y clean all && \
    rm -rf /var/cache/dnf && \
    mkdir -p /etc/claude-code/.claude/skills && \
    ln -s /usr/share/ashigaru/skills/ashigaru /etc/claude-code/.claude/skills/ashigaru && \
    test -f /etc/claude-code/.claude/skills/ashigaru/SKILL.md && \
    test "$(rpm -q --qf '%{VERSION}' ashigaru)" = "$ASHIGARU_VERSION" && \
    ashigaru --help > /dev/null

# uid 1000 is the base's own `podman` user, with the subuid ranges that make
# nesting work. It is NOT renamed to josui: that layout is the reason this
# base was chosen, and HOME follows it instead.
RUN mkdir -p /etc/josui /var/lib/josui/josui-skills /var/log/josui && \
    chown 1000:1000 /var/lib/josui /var/lib/josui/josui-skills /var/log/josui

COPY rootfs/ /

RUN chmod 0755 /usr/local/bin/claude-entrypoint /usr/local/bin/claude-worker \
        /usr/local/bin/claude-skills-sync \
        /usr/libexec/claude-seat/seat-state /usr/libexec/claude-seat/ashigaru-hook \
        /usr/libexec/claude-seat/ashigaru-pane \
        /usr/libexec/claude-seat/seat-rejoin \
        /usr/libexec/claude-seat/ssh-connect-proxy \
        /usr/libexec/claude-seat/seat-preview \
        /usr/libexec/claude-seat/xdg-open && \
    ln -s /usr/libexec/claude-seat/seat-preview /usr/local/bin/seat-preview && \
    for name in xdg-open sensible-browser x-www-browser www-browser; do \
        ln -s /usr/libexec/claude-seat/xdg-open /usr/local/bin/$name; done && \
    bash -n /usr/local/bin/claude-entrypoint

# The names this image had as `developer`, kept as links for one release
# (#41) so a unit or a person still using them reaches the new ones. The
# entrypoint finds claude-skills-sync beside readlink -f "$0", the real file,
# so it behaves the same started by either name. 40-developer-seat.json is
# NOT kept: two copies of the seat hooks would run every hook twice.
RUN ln -s claude-entrypoint /usr/local/bin/developer-entrypoint && \
    ln -s claude-worker /usr/local/bin/developer-worker-claude && \
    ln -s claude-skills-sync /usr/local/bin/developer-skills-sync && \
    ln -s claude-seat /usr/libexec/developer && \
    test -x /usr/local/bin/developer-entrypoint && test -x /usr/libexec/developer/seat-state

# A clone of a crunchtools repo runs pre-commit's hooks with nobody running
# `pre-commit install` first, so `sdlc commit`'s hooks-installed gate passes on
# a fresh clone and on one made before this image (a1124). Only crunchtools
# remotes: core.hooksPath comes from an includeIf on the remote URL, because a
# hook in every clone would run any repo's own hook entries on commit. The
# hook environments still install on first run. System config, not global:
# ~/.gitconfig is on the HOME volume, which an image cannot reach.
# pre-push is Ashigaru's chain (rootfs/usr/libexec/claude-seat/pre-push):
# `ashigaru hook pre-push before`, pre-commit's own hook (renamed
# pre-push.sdlc, so sdlc's stage runs as before), then `... after`, stopping
# at the first failure. It needs the RPM's ashigaru and does without it.
RUN git config --system \
        'includeIf.hasconfig:remote.*.url:https://github.com/crunchtools/**.path' \
        /usr/share/developer/crunchtools-hooks.gitconfig && \
    pre-commit init-templatedir -t pre-commit -t pre-merge-commit -t pre-push \
        /usr/share/developer/git-template && \
    mv /usr/share/developer/git-template/hooks/pre-push \
        /usr/share/developer/git-template/hooks/pre-push.sdlc && \
    install -m 0755 /usr/libexec/claude-seat/pre-push \
        /usr/share/developer/git-template/hooks/pre-push && \
    test -x /usr/share/developer/git-template/hooks/pre-push.sdlc

# A seat that clones through the Trentina gateway's git proxy records the
# proxy URL as its remote, which the GitHub condition above never matches: such
# a clone pushed with no hooks at all, and CI was its first check (a2747). Each
# gateway is named exactly -- Dolza's in-pod address, Exedore's public one -- so
# no other host can borrow the trusted condition, and only for crunchtools repos.
RUN git config --system \
        'includeIf.hasconfig:remote.*.url:http://10.89.0.55:8019/proxy/git/github/crunchtools/**.path' \
        /usr/share/developer/crunchtools-hooks.gitconfig && \
    git config --system \
        'includeIf.hasconfig:remote.*.url:https://trentina.crunchtools.com/proxy/git/github/crunchtools/**.path' \
        /usr/share/developer/crunchtools-hooks.gitconfig

# HOME is a volume: the Claude login, sessions, git identity and the agent's
# clones live there and survive a restart. The nested engine's storage is a
# volume of its own mounted over .local/share/containers -- it is a cache, and
# it does not belong in the state backup.
# LANG: a tmux client started by `podman exec ... tmux attach` has no locale
# otherwise, and tmux then draws every non-ASCII character as "_".
# PYTEST_XDIST_AUTO_NUM_WORKERS: `-n auto` (trentina's addopts) otherwise
# starts one ~280 MB worker per host core -- 24 here -- which is past the
# seat's memcg, and the OOM killer takes the Claude session with the tests.
# ASHIGARU_URL is where the Desk is, which is config: the image says it once
# rather than every unit. The key is not, and comes only from the unit
# (ASHIGARU_API_KEY_FILE); without one `ashigaru` stops with "no API key" and
# ashigaru-hook stays silent, as before.
# BROWSER: tools that ask for a browser by variable (Python's webbrowser, gh,
# git web--browse) get the same xdg-open shim as those that run it by name; it
# hands web links to the host's browser through host-open (xdg-open's docstring).
ENV HOME=/home/podman \
    BROWSER=xdg-open \
    ASHIGARU_URL=https://ashigaru.crunchtools.com \
    LANG=C.UTF-8 \
    PYTEST_XDIST_AUTO_NUM_WORKERS=4 \
    JOSUI_CONFIG_DIR=/etc/josui \
    JOSUI_SKILLS_DIR=/var/lib/josui/josui-skills \
    CLAUDE_SUPERVISOR=1 \
    CLAUDE_SUPERVISOR_AUDIT_DIR=/var/log/josui \
    CLAUDE_SUPERVISOR_BREAKER_DIR=/tmp/josui-breaker \
    DISABLE_AUTOUPDATER=1 \
    DISABLE_ERROR_REPORTING=1 \
    DISABLE_TELEMETRY=1

USER 1000
WORKDIR /home/podman

ENTRYPOINT ["/usr/local/bin/claude-entrypoint"]
