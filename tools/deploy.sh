#!/usr/bin/env bash
# Update ph4-upsmonit and ph4-monitlib of the UPS monitoring service (ph4upsmon) on a host over one ssh login.
# Installs tracked files from this checkout and from ph4-monitlib next to it (or MONITLIB_DIR), uncommitted changes
# included. Replaces the two packages and the logrotate rule: config, launcher and unit from assets/install.sh stay.
# 1. checks that the new code loads, 2. backs up and installs, 3. restarts, 4. waits until the Telegram bot starts.
# A service that is stopped stays stopped.
# Usage: tools/deploy.sh <ssh-host>
set -euo pipefail
HOST="${1:?Usage: $0 <ssh-host>}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MONITLIB="$(cd "${MONITLIB_DIR:-$ROOT/../ph4-monitlib}" && pwd)"

STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT
stage() { # <repo> <package>: tracked files only, so that no local config or scratch file is shipped
  mkdir "$STAGE/$2"
  (cd "$1" && git ls-files -z -- setup.py setup.cfg pyproject.toml README.md LICENSE "$2" |
    COPYFILE_DISABLE=1 tar cf - --null -T -) | tar xf - -C "$STAGE/$2"
  echo "[+] $2 $(sed -n 's/^version = "\(.*\)"/\1/p' "$1/setup.py") ($(git -C "$1" describe --always --dirty --exclude '*'), $(git -C "$1" branch --show-current))"
}
stage "$MONITLIB" ph4monitlib
stage "$ROOT" ph4upsmonit
cp "$ROOT/assets/ph4upsmon.logrotate" "$STAGE/logrotate"

cat > "$STAGE/remote.sh" <<'REMOTE'
set -euo pipefail
cd "$(dirname "$0")"
LOG="$(systemctl cat ph4upsmon 2>/dev/null | sed -n 's/^StandardOutput=append://p' | tail -1)"
[ -n "$LOG" ] || { echo "ERROR: no ph4upsmon service that logs to a file on $(hostname)"; exit 1; }
BIN=/usr/local/bin/ph4-ups-mon
[ -e "$BIN" ] || { echo "ERROR: no $BIN on $(hostname)"; exit 1; }
export PYTHONDONTWRITEBYTECODE=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_ROOT_USER_ACTION=ignore
redact() { sed -E 's#bot[0-9]+:[A-Za-z0-9_-]+#bot***#g'; }

PY="$(head -1 "$BIN" | sed 's/^#! *//')"
[ -x "$PY" ] || { echo "ERROR: cannot find the Python of $BIN"; exit 1; }
ACTIVE=0
if systemctl is-active --quiet ph4upsmon; then ACTIVE=1; fi
echo "[+] $(hostname): checking the new code with $("$PY" -V), $PY"
PYTHONPATH="$PWD/ph4monitlib:$PWD/ph4upsmonit" "$PY" -c 'import ph4upsmonit.ups, ph4monitlib.tbot as t; t.TelegramBot.start_with_retry'

# Debian/Ubuntu block pip for the system Python. Only our two packages are replaced, so allow it.
PIP_ARGS=()
if "$PY" -c 'import os, sys, sysconfig as c; sys.exit(sys.prefix != sys.base_prefix or not os.path.exists(c.get_path("stdlib") + "/EXTERNALLY-MANAGED"))'; then
  PIP_ARGS=(--break-system-packages)
fi

SITE="$(cd / && "$PY" -c 'import os, ph4monitlib; print(os.path.dirname(os.path.dirname(os.path.abspath(ph4monitlib.__file__))))')"
RULE="$(grep -lsF "$LOG" /etc/logrotate.d/* | head -1 || true)"
RULE="${RULE:-/etc/logrotate.d/ph4upsmon}"
BAK="/var/backups/ph4upsmon-$(date +%Y%m%d-%H%M%S).tgz"
mkdir -p /var/backups
FILES=("$BIN")
[ ! -e "$RULE" ] || FILES+=("$RULE")
shopt -s nullglob
FILES+=("$SITE"/ph4monitlib "$SITE"/ph4upsmonit "$SITE"/ph4[_-]monitlib-*-info "$SITE"/ph4[_-]upsmonit-*-info)
shopt -u nullglob
tar czPf "$BAK" "${FILES[@]}"
ROLLBACK="sudo $PY -m pip uninstall ${PIP_ARGS[*]} -q -y ph4-upsmonit ph4-monitlib; sudo tar xzPf $BAK && sudo systemctl restart ph4upsmon"
echo "[+] backup: $BAK"

fail() { echo "ERROR: $*"; echo "Roll back: $ROLLBACK"; exit 1; }
# Local folders are always reinstalled, other packages change only if setup.py needs a newer version
"$PY" -m pip install "${PIP_ARGS[@]}" --quiet ./ph4monitlib ./ph4upsmonit || fail "pip install failed"
(cd / && "$PY" -c 'import ph4upsmonit.ups, ph4monitlib.tbot as t; t.TelegramBot.start_with_retry') ||
  fail "new code is not active in $SITE"
sed "s#^/var/log/ph4upsmon.log#$LOG#" logrotate > "$RULE"
chmod 0644 "$RULE"

if [ "$ACTIVE" = 0 ]; then
  echo "[+] installed. ph4upsmon was not running before, so it was not started."
  echo "Roll back: ${ROLLBACK% && sudo systemctl*}"
  exit 0
fi

touch "$LOG"
OFFSET=$(stat -c %s "$LOG")
new_log() { tail -c "+$((OFFSET + 1))" "$LOG" | redact; }
systemctl restart ph4upsmon || fail "restart failed"
echo "[+] restarted, waiting for the Telegram bot (at most 90 s)"
STARTED=0
for _ in $(seq 90); do
  if new_log | grep -c 'tbot.*Bot started' >/dev/null; then STARTED=1; break; fi
  sleep 1
done
PID="$(systemctl show -p MainPID --value ph4upsmon)"
sleep 10
echo "--- warnings and errors since the restart:"
new_log | grep -E ' (WARNING|ERROR|CRITICAL) |^[A-Za-z_.]*(Error|Exception)' | cut -c1-200 | tail -15 || echo "(none)"
[ "$STARTED" = 1 ] || fail "the bot did not start"
systemctl is-active --quiet ph4upsmon || fail "ph4upsmon is not running"
[ "$PID" = "$(systemctl show -p MainPID --value ph4upsmon)" ] || fail "ph4upsmon keeps restarting"
echo "[+] OK. Send /status and /log to the bot to check the replies."
echo "    Other services using ph4-monitlib get the new version when they restart."
echo "Roll back: $ROLLBACK"
REMOTE

COPYFILE_DISABLE=1 tar czf - -C "$STAGE" . |
  ssh "$HOST" "d=\$(mktemp -d) && tar --warning=no-unknown-keyword -xzf - -C \$d && sudo bash \$d/remote.sh; rc=\$?; sudo rm -rf \$d; exit \$rc"
