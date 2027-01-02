#!/usr/bin/env bash
# A real PhotoPrism and a real Kodi on a GitHub runner, for kodi.yml and slideshow-timing.yml.
#   real_kodi.sh prepare <x11|gbm> [stable|beta]   install everything (side by side), start PhotoPrism with test photos
#   real_kodi.sh start <x11|gbm> <Hz> <uhd 0|1>    start Kodi with KodiPrism installed and configured
# gbm = what LibreELEC uses: no X server, a virtual kernel display (vkms), any refresh rate, optionally 3840x2160.
set -eo pipefail
cd "$(dirname "$0")/../.."
: "${PP_URL:=http://127.0.0.1:2342}" "${PP_PASS:=ci-test-password-1}"
WIN=$2
HOMEDIR=$HOME; [ "$WIN" = gbm ] && HOMEDIR=/root
K=$HOMEDIR/.var/app/tv.kodi.Kodi/data

prepare() {
  local img=photoprism/photoprism:261029 beta=$1 i
  (for i in 1 2 3 4 5; do docker pull -q $img && exit 0; sleep $((i * 10)); done; exit 1) > /tmp/pull.log 2>&1 & local pull=$!
  sudo apt-get update -q > /dev/null
  local extra=""; [ "$WIN" = gbm ] && extra=libdrm-dev || extra="xvfb inotify-tools"
  # shellcheck disable=SC2086
  sudo apt-get install -y -q --no-install-recommends libjxl-tools ffmpeg libimage-exiftool-perl flatpak $extra > /dev/null
  if [ "$WIN" = gbm ] && ! modinfo vkms > /dev/null 2>&1; then sudo apt-get install -y -q "linux-modules-extra-$(uname -r)" > /dev/null; fi
  (local remote=flathub url=https://dl.flathub.org/repo/flathub.flatpakrepo ref=tv.kodi.Kodi
   sudo flatpak remote-add --if-not-exists $remote $url
   if [ "$beta" = beta ]; then
     remote=flathub-beta ref=tv.kodi.Kodi//beta
     sudo flatpak remote-add --if-not-exists $remote https://flathub.org/beta-repo/flathub-beta.flatpakrepo
   fi
   for i in 1 2 3; do sudo flatpak install -y --noninteractive $remote $ref && exit 0; sleep 10; done; exit 1) > /tmp/flatpak.log 2>&1 & local kodi=$!
  python3 tests/live_bugs.py make /tmp/pp/originals
  python3 tools/ci/big_photos.py /tmp/pp/originals
  mkdir -p /tmp/pp/storage
  wait $pull || { cat /tmp/pull.log; exit 1; }
  docker run -d --name pp -p 2342:2342 -e PHOTOPRISM_ADMIN_USER=admin -e PHOTOPRISM_ADMIN_PASSWORD="$PP_PASS" \
    -e PHOTOPRISM_SITE_URL="$PP_URL/" -e PHOTOPRISM_DISABLE_TENSORFLOW=true -e PHOTOPRISM_DISABLE_FACES=true \
    -e PHOTOPRISM_DISABLE_CLASSIFICATION=true -v /tmp/pp/originals:/photoprism/originals -v /tmp/pp/storage:/photoprism/storage $img > /dev/null
  for i in $(seq 1 90); do curl -sf "$PP_URL/api/v1/status" > /dev/null && break; sleep 2; done
  docker exec pp photoprism index > /tmp/index.log 2>&1; docker exec pp photoprism moments > /dev/null 2>&1 || true
  python3 - <<'PY'
import os, sys
sys.path.insert(0, "plugin.image.photoprism")
from resources.lib import api
a = api.PhotoPrism(os.environ.get("PP_URL", "http://127.0.0.1:2342")); a.login_password("admin", os.environ.get("PP_PASS", "ci-test-password-1"))
ps = a.photos(count=50)["items"]
for t, ids in (("Alpha, (one) & \"two\" è", [p["UID"] for p in ps]), ("Beta", [p["UID"] for p in ps[:4]]), ("Empty", [])):
    alb = a._req("POST", "/albums", body={"Title": t})
    if ids:
        a._req("POST", "/albums/%s/photos" % alb["UID"], body={"photos": ids})
a._req("POST", "/photos/%s/like" % ps[0]["UID"])
PY
  wait $kodi || { cat /tmp/flatpak.log; exit 1; }
}

start() {
  local hz=$1 uhd=$2 c d b drv
  mkdir -p /tmp/pics /tmp/shots && chmod 777 /tmp/shots && cp /tmp/pp/originals/*.jpg /tmp/pics/
  sudo mkdir -p "$K/addons" "$K/userdata/addon_data/plugin.image.photoprism"
  sudo cp -r plugin.image.photoprism tools/screenshots/script.kpshot "$K/addons/"
  sudo python3 tools/screenshots/kodi_deps.py plugin.image.photoprism/addon.xml "$K"
  sudo tee "$K/userdata/guisettings.xml" > /dev/null <<'XML'
<settings version="2">
  <setting id="services.webserver">true</setting>
  <setting id="services.webserverport">8080</setting>
  <setting id="services.webserverauthentication">false</setting>
  <resolutions></resolutions>
</settings>
XML
  sudo tee "$K/userdata/addon_data/plugin.image.photoprism/settings.xml" > /dev/null <<XML
<settings version="2">
  <setting id="server_url">$PP_URL</setting>
  <setting id="auth_mode">0</setting>
  <setting id="username">admin</setting>
  <setting id="password">$PP_PASS</setting>
</settings>
XML
  local e="--env=LIBGL_ALWAYS_SOFTWARE=1 --env=KODI_AE_SINK=NULL --filesystem=/tmp/pics:ro --filesystem=/tmp/shots"
  if [ "$WIN" = gbm ]; then
    gcc -shared -fPIC -o /tmp/pics/shim.so tools/drm_mode_shim.c -I/usr/include/libdrm -ldl
    for c in /sys/class/drm/card?; do  # only the virtual display must be left
      d=$(readlink -f "$c/device"); b=$(basename "$d"); drv=$(readlink -f "$d/driver"); echo "$b" | sudo tee "$drv/unbind" > /dev/null || true
    done
    sudo modprobe vkms enable_cursor=1 enable_overlay=1; sleep 2
    sudo chmod a+rw /dev/dri/* /dev/tty0 /dev/tty1 || true
    sudo systemctl stop getty@tty1 || true
    sudo -i sh -c "XDG_RUNTIME_DIR=/run/user/0 dbus-run-session env -u DISPLAY flatpak run --nosocket=x11 --nosocket=fallback-x11 --nosocket=wayland --unset-env=DISPLAY --unset-env=WAYLAND_DISPLAY --device=all --filesystem=/run/udev:ro $e --env=HZ=$hz --env=UHD=$uhd --env=LD_PRELOAD=/tmp/pics/shim.so tv.kodi.Kodi --windowing=gbm --debug" > /tmp/kodi.out 2>&1 &
  else
    sudo chown -R "$USER" "$HOMEDIR/.var"
    Xvfb :99 -screen 0 1920x1080x24 +extension GLX +render -noreset > /dev/null 2>&1 &
    sleep 3
    # shellcheck disable=SC2086
    DISPLAY=:99 flatpak run $e tv.kodi.Kodi --windowing=x11 -fs > /tmp/kodi.out 2>&1 &
  fi
  echo "KODI_DATA=$K" >> "${GITHUB_ENV:-/dev/null}"
}

case $1 in
  prepare) prepare "${3:-stable}";;
  start) start "${3:-60}" "${4:-0}";;
  *) echo "see the top of this file"; exit 2;;
esac
