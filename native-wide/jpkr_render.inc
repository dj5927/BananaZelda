/* Draw the JP patch's original compressed glyph layout after offline expansion.
 * Each glyph has 44 bytes: left 16 planar bytes + right 6 column bytes,
 * repeated for the lower eight rows. Advance exactly 11 source pixels. */
if ((g_zenv.dialogue_flags & 8) && c >= 0x100) {
  MemBlk atlas = FindIndexInMemblk(g_zenv.dialogue_font_blk, 2);
  unsigned glyph = (unsigned)c - 0x100;
  if (glyph >= 1024 || atlas.size != 1024 * 44) return;
  const uint8 *src = atlas.ptr + glyph * 44;
  unsigned i = vwf_var1++;
  unsigned xpos = vwf_arr[i];
  unsigned width = 11;
  vwf_arr[i + 1] = (uint8)(xpos + width);
  uint8 *buf = (uint8 *)messaging_buf;
  for (unsigned y = 0; y < 16; ++y) {
    const uint8 *half = src + (y / 8) * 22;
    unsigned row = y & 7;
    for (unsigned x = 0; x < width && xpos + x < 168; ++x) {
      unsigned p0, p1;
      if (x < 8) {
        p0 = (half[row * 2] >> (7 - x)) & 1;
        p1 = (half[row * 2 + 1] >> (7 - x)) & 1;
      } else {
        p0 = (half[16 + (x - 8) * 2] >> (7 - row)) & 1;
        p1 = (half[17 + (x - 8) * 2] >> (7 - row)) & 1;
      }
      unsigned px = xpos + x;
      unsigned off = vwf_line_ptr + (y / 8) * 0x150 + (px / 8) * 16 + row * 2;
      uint8 bit = 0x80 >> (px & 7);
      buf[off] = (buf[off] & ~bit) | (p0 ? bit : 0);
      buf[off+1] = (buf[off+1] & ~bit) | (p1 ? bit : 0);
    }
  }
  return;
}
