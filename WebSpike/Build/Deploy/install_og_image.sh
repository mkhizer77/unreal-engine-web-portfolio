#!/bin/sh
# Puts og-image-unreal.jpg (the Unreal opening view, 1200x630) up as the main site's link preview, in place of the
# older three.js one: uploads it to assets/ and points the og:image, twitter:image and schema.org image of the main
# site's index.html at it, and rewords the image's alt text.
#   Build/Deploy/install_og_image.sh <sftp user> <sftp host> <the main site's folder on the server>
# e.g. Build/Deploy/install_og_image.sh u12345678 access-1234567.webspace-host.com public
# The image gets a new name so LinkedIn and others fetch it again rather than showing their cached copy; after
# uploading, run the page through https://www.linkedin.com/post-inspector/ to refresh LinkedIn's preview.
# The page as it was is kept beside it as index.before-og.html the first time; the old og-image.jpg stays.
set -e
[ $# -eq 3 ] || { sed -n 5,6p "$0"; exit 1; }
HERE="$(cd "$(dirname "$0")" && pwd)"
TMP="$(mktemp -d)"
SSH="ssh -o ControlMaster=auto -o ControlPath=$TMP/cm -o ControlPersist=60"
rsync -t -e "$SSH" "$HERE/og-image-unreal.jpg" "$1@$2:$3/assets/og-image-unreal.jpg"
$SSH "$1@$2" "DIR='$3' sh -s" <<'REMOTE'
set -e
cd "$DIR"
[ -f index.html ] || { echo "no index.html in $DIR"; exit 1; }
[ -f index.before-og.html ] || cp index.html index.before-og.html
sed -e 's#/assets/og-image\.jpg#/assets/og-image-unreal.jpg#g' \
    -e 's#the Brandenburg Gate at sunset in his 3D portfolio#the Brandenburg Gate on a snowy evening in his Unreal Engine portfolio#' \
    index.html > index.og.part
grep -q 'og-image-unreal.jpg' index.og.part || { rm -f index.og.part; echo "no og:image line changed; index.html left as it was"; exit 1; }
mv index.og.part index.html
grep -c 'og-image-unreal.jpg' index.html | sed 's/^/image references now: /'
REMOTE
rm -rf "$TMP"
echo "done: check https://www.linkedin.com/post-inspector/ with https://www.khizerkhalid.com/"
