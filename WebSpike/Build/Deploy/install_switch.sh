#!/bin/sh
# Puts the desktop switch (unreal-switch.html, one line of script) into the main site's index.html on IONOS, right
# after its <meta charset> line, so it runs before anything else loads. Run it yourself: it asks for your SFTP password.
#   Build/Deploy/install_switch.sh <sftp user> <sftp host> <the main site's folder on the server> [remove]
# e.g. Build/Deploy/install_switch.sh u12345678 access-1234567.webspace-host.com public
# The page as it was is kept beside it as index.before-switch.html the first time. Running it again replaces the
# switch with the current one; "remove" takes it out.
set -e
[ $# -ge 3 ] || { sed -n 2,7p "$0"; exit 1; }
HERE="$(cd "$(dirname "$0")" && pwd)"
TMP="$(mktemp -d)"
SSH="ssh -o ControlMaster=auto -o ControlPath=$TMP/cm -o ControlPersist=60"
rsync -t -e "$SSH" "$HERE/unreal-switch.html" "$1@$2:$3/unreal-switch.part"
$SSH "$1@$2" "DIR='$3' MODE='${4:-install}' sh -s" <<'REMOTE'
set -e
cd "$DIR"
[ -f index.html ] || { echo "no index.html in $DIR"; exit 1; }
grep -q '<meta charset' index.html || { echo "index.html has no <meta charset> line to put the switch after"; exit 1; }
[ -f index.before-switch.html ] || grep -v 'unreal-switch' index.html > index.before-switch.html
grep -v 'unreal-switch' index.html > index.clean.part
if [ "$MODE" = remove ]; then
  mv index.clean.part index.html
  rm -f unreal-switch.part
  echo "switch removed"
  exit 0
fi
awk 'NR==FNR { snip = snip $0 "\n"; next } { print } !done && /<meta charset/ { printf "%s", snip; done = 1 }' unreal-switch.part index.clean.part > index.new.part
if ! grep -q 'unreal-switch' index.new.part; then
  echo "the switch did not go in; index.html left as it was"
  exit 1
fi
mv index.new.part index.html
rm -f index.clean.part unreal-switch.part
echo "switch installed in $DIR/index.html ($(wc -c < index.html) bytes)"
REMOTE
$SSH -O exit "$1@$2" 2>/dev/null || true
rmdir "$TMP" 2>/dev/null || true
