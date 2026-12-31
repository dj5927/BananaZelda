/* Original JP-KR HUD tilemaps are paired with their original graphics.
 * They are a separate block from the extended dialogue glyph atlas.
 * Keep the original two-row layout, not the other patch's name reflow. */
static bool g_jpkr_hud_loaded;
static uint16 g_jpkr_mirror_extra[16];
void NativeHudLoadJpkr(MemBlk font, unsigned flags) {
  g_jpkr_hud_loaded = false;
  if (!(flags & 8)) return;
  MemBlk block = FindIndexInMemblk(font, 3);
  static const uint8 signature[8] = {'B','Z','H','U','D','0','1',0};
  size_t count = 16;
  for (size_t i=0;i<countof(kHudTextTables);i++) count += kHudTextTables[i].count;
  if (block.size != 8 + count * 2 || memcmp(block.ptr,signature,8)) return;
  for (size_t i=0;i<count;i++)
    if (((block.ptr[8+2*i] | (block.ptr[9+2*i]<<8)) & 0x3ff) >= 384) return;
  /* Snapshot the native default tables before modifying them. */
  static const uint8 empty_record[6] = {0};
  Hud_ApplyTextTablePatch(empty_record,sizeof(empty_record));
  const uint8 *src = block.ptr + 8;
  for (size_t i=0;i<countof(kHudTextTables);i++) {
    const HudTextTable *t = &kHudTextTables[i];
    for (size_t j=0;j<t->count;j++,src+=2) t->data[j]=src[0]|src[1]<<8;
    if (t->data == kHudMirrorItemText)
      for (size_t j=0;j<16;j++,src+=2) g_jpkr_mirror_extra[j]=src[0]|src[1]<<8;
  }
  g_jpkr_hud_loaded = true;
}
