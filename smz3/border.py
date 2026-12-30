"""What surrounds the game with a pixel-perfect picture: each of its pixels is a block of whole ones, so the picture
doesn't fill the panel. RetroArch lays a picture with a clear hole over it (an overlay) and draws the game right in the
hole (its custom viewport), in the way Banana OS has its own borders."""
import os
import struct
import zlib

from . import mapmaker, ui

GAME = 256, 224                 # the pixels of both games
LOOK = 1                        # counts up when the picture changes
RIM = ((1, (11, 10, 13)), (2, (255, 217, 90)), (3, (201, 160, 69)), (4, (90, 66, 24)), (5, (11, 10, 13)))  # around the hole


def hole(w, h):
    """-> (x, y, w, h) of the game on such a panel, or None where it doesn't fit"""
    k = min(w // GAME[0], h // GAME[1])
    return ((w - GAME[0] * k) // 2, (h - GAME[1] * k) // 2, GAME[0] * k, GAME[1] * k) if k else None


def picture(w, h):
    """-> a PNG: the backdrop of both games, dimmed, with a gold rim around the hole"""
    with open(os.path.join(ui.HERE, "data", "theme.pack"), "rb") as f:
        bw, bh, px = mapmaker.unpack(f.read())["bg.both"]
    dim = bytes(n * 3 // 4 for n in range(256))
    x0, y0, gw, gh = hole(w, h)
    x1, y1 = x0 + gw, y0 + gh
    lines, out = {}, []
    for y in range(h):
        v = y * bh // h
        if v not in lines:
            row = px[v * bw * 4:(v + 1) * bw * 4]
            line = bytearray(b"".join(row[u * 4:u * 4 + 4] for u in (x * bw // w for x in range(w))).translate(dim))
            line[3::4] = b"\xff" * w
            lines[v] = line
        line = bytearray(lines[v])
        for far, color in reversed(RIM):
            if y0 - far <= y < y1 + far:
                a, b = max(0, x0 - far), min(w, x1 + far)
                line[a * 4:b * 4] = bytes(color + (255,)) * (b - a)
        if y0 <= y < y1:
            line[x0 * 4:x1 * 4] = bytes(4 * gw)
        out.append(b"\0" + line)
    chunk = lambda k, d: struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) + \
        chunk(b"IDAT", zlib.compress(b"".join(out), 6)) + chunk(b"IEND", b"")


def make(folder, w, h):
    """the picture and what RetroArch wants to know of it, once -> the path of the latter"""
    os.makedirs(folder, exist_ok=True)
    name = os.path.join(folder, "border-%dx%d-%d" % (w, h, LOOK))
    if not os.path.exists(name + ".cfg"):
        for end, data in ((".png", picture(w, h)), (".cfg", (
                'overlays = 1\noverlay0_overlay = "%s.png"\noverlay0_full_screen = true\noverlay0_normalized = true\n'
                'overlay0_descs = 0\n' % os.path.basename(name)).encode())):
            with open(name + end + ".new", "wb") as f:
                f.write(data)
            os.replace(name + end + ".new", name + end)
    return name + ".cfg"


def settings(path, w, h):
    """RetroArch's. It centres a custom viewport by its bias, to which x and y would be added."""
    _, _, gw, gh = hole(w, h)
    out = dict(aspect_ratio_index="23", custom_viewport_x="0", custom_viewport_y="0", custom_viewport_width=str(gw),
               custom_viewport_height=str(gh), video_viewport_bias_x="0.500000", video_viewport_bias_y="0.500000",
               video_scale_integer="false", input_overlay_enable="true", input_overlay=path, input_overlay_opacity="1.000000",
               input_overlay_hide_in_menu="true", input_overlay_behind_menu="false", input_overlay_auto_scale="false",
               input_overlay_scale_landscape="1.000000", input_overlay_show_inputs="0",
               input_overlay_hide_when_gamepad_connected="false", input_overlay_enable_autopreferred="false")
    out.update({"input_overlay_%s_landscape" % k: "0.000000" for k in (
        "aspect_adjust", "x_offset", "y_offset", "x_separation", "y_separation")})
    return out
