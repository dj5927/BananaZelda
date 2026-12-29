// Stand-ins for libdrm, SDL2 and SDL2_ttf, for running smz3/device.py on a Mac: two DSI panels on
// a plain file, software surfaces, CoreText for the letters.
//   clang -dynamiclib -framework CoreText -framework CoreGraphics -framework CoreFoundation
//         -I LIBDRM_HEADERS -o mock.dylib mock_device.c
#include <CoreGraphics/CoreGraphics.h>
#include <CoreText/CoreText.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <fcntl.h>
#include <unistd.h>
#include "xf86drmMode.h"        // the real header: device.py's structures are checked against it

static int W, H, leased, shown[2];
static uint32_t scan[2];
static FILE *lg(void) { static FILE *f; if (!f) { f = fopen(getenv("MOCK_LOG"), "w"); setvbuf(f, 0, _IONBF, 0); } return f; }
#define NEW(T) ((T *)calloc(1, sizeof(T)))
static uint32_t *ids(int n, ...) { va_list a; va_start(a, n); uint32_t *r = calloc(n, 4); for (int i = 0; i < n; i++) r[i] = va_arg(a, int); va_end(a); return r; }

drmModeResPtr drmModeGetResources(int fd) {
  sscanf(getenv("MOCK_SIZE"), "%dx%d", &W, &H);
  drmModeRes *r = NEW(drmModeRes);
  r->count_crtcs = 2; r->crtcs = ids(2, 71, 85); r->count_connectors = 3; r->connectors = ids(3, 200, 201, 202);
  return r;
}
drmModeConnectorPtr drmModeGetConnector(int fd, uint32_t id) {
  drmModeConnector *c = NEW(drmModeConnector);
  c->connector_id = id; c->connector_type = id == 200 ? 11 : 16; c->connector_type_id = id == 200 ? 1 : id - 200;
  c->connection = id == 200 ? 2 : 1; c->count_modes = 2; c->modes = calloc(2, sizeof(drmModeModeInfo));
  c->modes[0].hdisplay = 320; c->modes[0].vdisplay = 200;
  c->modes[1].hdisplay = W; c->modes[1].vdisplay = H; c->modes[1].type = 1 << 3;
  c->count_encoders = 1; c->encoders = ids(1, 300 + id - 200);
  return c;
}
drmModeEncoderPtr drmModeGetEncoder(int fd, uint32_t id) {
  drmModeEncoder *e = NEW(drmModeEncoder); e->encoder_id = id; e->possible_crtcs = 3; return e;
}
drmModePlaneResPtr drmModeGetPlaneResources(int fd) {
  drmModePlaneRes *r = NEW(drmModePlaneRes); r->count_planes = 4; r->planes = ids(4, 31, 32, 33, 34); return r;
}
drmModePlanePtr drmModeGetPlane(int fd, uint32_t id) {
  drmModePlane *p = NEW(drmModePlane); p->plane_id = id;
  p->possible_crtcs = id == 31 || id == 33 ? 1 : 2; p->crtc_id = id == 31 ? 71 : id == 32 ? 85 : 0; p->fb_id = id < 33;
  return p;
}
drmModeObjectPropertiesPtr drmModeObjectGetProperties(int fd, uint32_t id, uint32_t type) {
  drmModeObjectProperties *p = NEW(drmModeObjectProperties); p->count_props = 2; p->props = ids(2, 1, 2);
  p->prop_values = calloc(2, 8); p->prop_values[0] = 99; p->prop_values[1] = id < 33; return p;
}
drmModePropertyPtr drmModeGetProperty(int fd, uint32_t id) {
  drmModePropertyRes *p = NEW(drmModePropertyRes); p->prop_id = id; strcpy(p->name, id == 1 ? "zpos" : "type"); return p;
}
#define FREE(n, T) void n(T p) { free(p); }
FREE(drmModeFreeResources, drmModeResPtr) FREE(drmModeFreeConnector, drmModeConnectorPtr)
FREE(drmModeFreeEncoder, drmModeEncoderPtr) FREE(drmModeFreePlaneResources, drmModePlaneResPtr)
FREE(drmModeFreePlane, drmModePlanePtr) FREE(drmModeFreeObjectProperties, drmModeObjectPropertiesPtr)
FREE(drmModeFreeProperty, drmModePropertyPtr)
int drmSetClientCap(int fd, uint64_t c, uint64_t v) { return 0; }
int drmSetMaster(int fd) { return 0; }
int drmDropMaster(int fd) { fprintf(lg(), "drop\n"); return 0; }
int drmIoctl(int fd, unsigned long n, void *arg) {
  static uint32_t next = 1;
  uint32_t *a = arg;
  if (n == DRM_IOCTL_MODE_CREATE_DUMB) {
    struct drm_mode_create_dumb *c = arg;
    c->handle = next++; c->pitch = (c->width * 4 + 255) & ~255u; c->size = (c->pitch * c->height + 16383) & ~16383ull;
    fprintf(lg(), "dumb %d %ux%u pitch %u\n", c->handle, c->width, c->height, c->pitch); return 0;
  }
  if (n == DRM_IOCTL_MODE_MAP_DUMB) { struct drm_mode_map_dumb *m = arg; m->offset = (uint64_t)(m->handle - 1) * 0x400000; return 0; }
  fprintf(lg(), "unknown ioctl %lx %u\n", n, a[0]); return -1;
}
int drmModeAddFB2(int fd, uint32_t w, uint32_t h, uint32_t f, const uint32_t b[4], const uint32_t p[4], const uint32_t o[4], uint32_t *id, uint32_t fl) {
  *id = 500 + b[0]; return f == 0x34325258 ? 0 : -1;
}
int drmModeSetCrtc(int fd, uint32_t crtc, uint32_t fb, uint32_t x, uint32_t y, uint32_t *c, int n, drmModeModeInfoPtr m) {
  fprintf(lg(), "crtc %u fb %u connector %u mode %dx%d\n", crtc, fb, c[0], m->hdisplay, m->vdisplay); return 0;
}
int drmModePageFlip(int fd, uint32_t crtc, uint32_t fb, uint32_t fl, void *u) {
  fprintf(lg(), "flip %u fb %u%s\n", crtc, fb, leased && crtc == 85 ? " LEASED" : ""); return 0;
}
int drmModeCreateLease(int fd, const uint32_t *o, int n, int fl, uint32_t *id) {
  fprintf(lg(), "lease"); for (int i = 0; i < n; i++) fprintf(lg(), " %u", o[i]); fprintf(lg(), "\n");
  return open("/dev/null", O_RDWR);
}

typedef struct { uint32_t flags; void *format; int w, h, pitch; void *pixels; void *user; int locked; void *list; struct { int x, y, w, h; } clip; int own; } S;
typedef struct { int x, y, w, h; } R;
static S *mk(int w, int h, int pitch, void *px, uint32_t f) { S *s = NEW(S); s->w = w; s->h = h; s->pitch = pitch; s->pixels = px ? px : calloc(h, pitch); s->own = !px; s->format = (void *)(uintptr_t)f; s->clip.w = w; s->clip.h = h; return s; }
S *SDL_CreateRGBSurfaceWithFormat(uint32_t fl, int w, int h, int d, uint32_t f) { return mk(w, h, w * 4, 0, f); }
S *SDL_CreateRGBSurfaceWithFormatFrom(void *p, int w, int h, int d, int pitch, uint32_t f) { return mk(w, h, pitch, p, f); }
int SDL_SetSurfaceBlendMode(S *s, int m) { return 0; }
void SDL_FreeSurface(S *s) { if (s->own) free(s->pixels); free(s); }
int SDL_SetClipRect(S *s, const R *r) {
  R c = {0, 0, s->w, s->h};
  if (r) { int x0 = r->x > 0 ? r->x : 0, y0 = r->y > 0 ? r->y : 0, x1 = r->x + r->w < s->w ? r->x + r->w : s->w, y1 = r->y + r->h < s->h ? r->y + r->h : s->h; c = (R){x0, y0, x1 - x0, y1 - y0}; }
  memcpy(&s->clip, &c, sizeof c); return 1;
}
static int in(S *d, int x, int y) { return x >= d->clip.x && y >= d->clip.y && x < d->clip.x + d->clip.w && y < d->clip.y + d->clip.h; }
static uint32_t *at(S *s, int x, int y) { return (uint32_t *)((char *)s->pixels + y * s->pitch) + x; }
int SDL_FillRect(S *d, const R *r, uint32_t c) {
  R a = r ? *r : (R){0, 0, d->w, d->h};
  for (int y = a.y; y < a.y + a.h; y++) for (int x = a.x; x < a.x + a.w; x++) if (in(d, x, y)) *at(d, x, y) = c;
  return 0;
}
int SDL_UpperBlitScaled(S *s, const R *sr, S *d, R *dr) {
  R from = {0, 0, s->w, s->h}, to = {0, 0, d->w, d->h}; if (!sr) sr = &from; if (!dr) dr = &to;
  for (int y = 0; y < dr->h; y++) for (int x = 0; x < dr->w; x++) {
    if (!in(d, dr->x + x, dr->y + y)) continue;
    uint32_t p = *at(s, sr->x + x * sr->w / dr->w, sr->y + y * sr->h / dr->h);
    if ((uintptr_t)s->format == 0x16762004) p = (p & 0xFF00FF00) | (p & 255) << 16 | (p >> 16 & 255);
    uint32_t a = p >> 24, *o = at(d, dr->x + x, dr->y + y), v = a + (*o >> 24) * (255 - a) / 255;
    for (int k = 16; k >= 0; k -= 8) v = v << 8 | (((p >> k & 255) * a + (*o >> k & 255) * (255 - a)) / 255);
    *o = v;
  }
  return 0;
}
int SDL_SoftStretchLinear(S *s, const R *a, S *d, const R *b) {      // (as SDL's: the four nearest)
  for (int y = 0; y < d->h; y++) for (int x = 0; x < d->w; x++) {
    float u = (x + .5f) * a->w / d->w - .5f, v = (y + .5f) * a->h / d->h - .5f; u = u < 0 ? 0 : u; v = v < 0 ? 0 : v;
    int i = u, j = v, i1 = i + 1 < a->w ? i + 1 : i, j1 = j + 1 < a->h ? j + 1 : j; float p = u - i, q = v - j; uint32_t o = 0;
    for (int k = 24; k >= 0; k -= 8) {
      #define PX(X, Y) (*at(s, a->x + X, a->y + Y) >> k & 255)
      o = o << 8 | (uint32_t)((PX(i, j) * (1 - p) + PX(i1, j) * p) * (1 - q) + (PX(i, j1) * (1 - p) + PX(i1, j1) * p) * q + .5f);
    }
    *at(d, x, y) = o;
  }
  return 0;
}
int SDL_UpperBlit(S *s, const R *sr, S *d, R *dr) { R a = sr ? *sr : (R){0, 0, s->w, s->h}, z = {0, 0, 0, 0}; if (!dr) dr = &z; dr->w = a.w; dr->h = a.h; return SDL_UpperBlitScaled(s, &a, d, dr); }
int TTF_Init(void) { return 0; }
void TTF_SetFontKerning(void *f, int k) {}
void TTF_SetFontHinting(void *f, int k) {}
void *TTF_OpenFont(const char *p, int size) {
  CGDataProviderRef d = CGDataProviderCreateWithFilename(p); if (!d) return 0;
  CGFontRef g = CGFontCreateWithDataProvider(d); return (void *)CTFontCreateWithGraphicsFont(g, size, 0, 0);
}
typedef struct { uint8_t r, g, b, a; } Col;
S *TTF_RenderUTF8_Blended(void *font, const char *t, Col c) {
  CTFontRef f = font; CFStringRef s = CFStringCreateWithCString(0, t, kCFStringEncodingUTF8);
  CGFloat rgba[] = {c.r / 255., c.g / 255., c.b / 255., 1}; float zero = 0;
  CGColorSpaceRef cs = CGColorSpaceCreateDeviceRGB(); CGColorRef col = CGColorCreate(cs, rgba);
  CFNumberRef z = CFNumberCreate(0, kCFNumberFloatType, &zero);
  const void *k[] = {kCTFontAttributeName, kCTForegroundColorAttributeName, kCTKernAttributeName}, *v[] = {f, col, z};
  CFDictionaryRef at_ = CFDictionaryCreate(0, k, v, 3, &kCFTypeDictionaryKeyCallBacks, &kCFTypeDictionaryValueCallBacks);
  CTLineRef l = CTLineCreateWithAttributedString(CFAttributedStringCreate(0, s, at_));
  int w = CTLineGetTypographicBounds(l, 0, 0, 0) + 1.5, h = CTFontGetAscent(f) + CTFontGetDescent(f) + 1;
  S *o = mk(w, h, w * 4, 0, 0x16362004);
  CGContextRef x = CGBitmapContextCreate(o->pixels, w, h, 8, w * 4, cs, kCGImageAlphaPremultipliedFirst | kCGBitmapByteOrder32Little);
  CGContextSetTextPosition(x, 0, h - CTFontGetAscent(f)); CTLineDraw(l, x); CGContextRelease(x);
  for (int i = 0; i < w * h; i++) { uint32_t *p = (uint32_t *)o->pixels + i; *p = (*p & 0xFF000000) | c.r << 16 | c.g << 8 | c.b; }
  return o;
}
