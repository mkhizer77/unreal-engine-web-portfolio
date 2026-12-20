#!/bin/sh
# Uploads the packaged web build to IONOS web hosting over SSH/SFTP. Run it yourself: it asks for your SFTP password.
#   Build/Deploy/upload_ionos.sh <sftp user> <sftp host> <folder on the server>
# e.g. Build/Deploy/upload_ionos.sh u12345678 access-1234567.webspace-host.com berlin
# The user and host are in the IONOS control panel under Hosting > SFTP & SSH.
set -e
[ $# -eq 3 ] || { sed -n 2,5p "$0"; exit 1; }
HERE="$(cd "$(dirname "$0")/../.." && pwd)"
STAGE="$HERE/Packaged/Wasm"
[ -f "$STAGE/index.html" ] || { echo "no packaged build at $STAGE"; exit 1; }
TMP="$(mktemp -d)"; cp "$HERE/Build/Deploy/ionos.htaccess" "$TMP/.htaccess"
# One connection for both steps, so the password is asked once.
SSH="ssh -o ControlMaster=auto -o ControlPath=$TMP/cm -o ControlPersist=60"
rsync -rtv --partial --progress --delete -e "$SSH" "$STAGE/" "$1@$2:$3/"
rsync -tv -e "$SSH" "$TMP/.htaccess" "$1@$2:$3/.htaccess"
rm -rf "$TMP"
echo "uploaded to $3"
