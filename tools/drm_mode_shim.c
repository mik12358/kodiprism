/* Test tool: makes Kodi (GBM) see only one display mode, the first real one at another refresh rate (env HZ).
 * The kernel's virtual display (vkms) paces its frames after that clock, so any refresh rate can be tested in CI.
 *   gcc -shared -fPIC -o shim.so tools/drm_mode_shim.c -I/usr/include/libdrm -ldl ; HZ=23.976 LD_PRELOAD=shim.so kodi ... */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <xf86drmMode.h>

static void set(drmModeModeInfo *m)
{
  double hz = atof(getenv("HZ") ? getenv("HZ") : "60");
  if (getenv("UHD") && *getenv("UHD") == '1') /* 3840x2160, CTA-861 timings */
  {
    m->hdisplay = 3840; m->hsync_start = 4016; m->hsync_end = 4104; m->htotal = 4400; m->hskew = 0;
    m->vdisplay = 2160; m->vsync_start = 2168; m->vsync_end = 2178; m->vtotal = 2250; m->vscan = 0;
  }
  m->clock = (unsigned)(m->htotal * (double)m->vtotal * hz / 1000.0 + 0.5);
  m->vrefresh = (unsigned)(hz + 0.5);
  snprintf(m->name, sizeof(m->name), "%dx%d", m->hdisplay, m->vdisplay);
}

drmModeConnectorPtr drmModeGetConnector(int fd, uint32_t id)
{
  drmModeConnectorPtr (*real)(int, uint32_t) = dlsym(RTLD_NEXT, "drmModeGetConnector");
  drmModeConnectorPtr c = real(fd, id);
  if (c && c->count_modes > 0)
  {
    for (int i = 0; i < c->count_modes; i++)
      if (c->modes[i].type & DRM_MODE_TYPE_PREFERRED) { c->modes[0] = c->modes[i]; break; }
    c->count_modes = 1;
    set(&c->modes[0]);
  }
  return c;
}

drmModeCrtcPtr drmModeGetCrtc(int fd, uint32_t id)
{
  drmModeCrtcPtr (*real)(int, uint32_t) = dlsym(RTLD_NEXT, "drmModeGetCrtc");
  drmModeCrtcPtr c = real(fd, id);
  if (c && c->mode_valid)
    set(&c->mode);
  return c;
}
