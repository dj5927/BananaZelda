"""Apply audited, exact hooks to the pinned engine audio source."""

def patch_audio(source):
    def replace(old, new):
        nonlocal source
        if source.count(old) != 1:
            raise ValueError("Unexpected MSU audio hook: " + old[:100])
        source = source.replace(old, new)
    replace("""  if (mp->state == 0) {
    zelda_apu_write(APUI00, music_ctrl);
  } else {
    zelda_apu_write(APUI00, 0xf0);  // pause spc player
  }""", """  // An explicit MSU selection silences SPC BGM even for absent tracks.
  // Other APU ports (SFX) continue to operate.
  zelda_apu_write(APUI00, 0xf0);""")
    replace("    resume.tag = 0;", "    memset(&resume, 0, sizeof(resume));")
    replace('  snprintf(fname, sizeof(fname), "%s%s%s%d.%s", base, *base ? "/" : "", msu_path, actual_track, mp->enabled & kMsuEnabled_Opuz ? "opuz" : "pcm");',
            '''  int path_len = snprintf(fname, sizeof(fname), "%s%s%s%d.%s", base, *base ? "/" : "", msu_path, actual_track, mp->enabled & kMsuEnabled_Opuz ? "opuz" : "pcm");
  if (path_len < 0 || path_len >= sizeof(fname)) return;''')
    replace("""    fseek(mp->f, 0, SEEK_END);
    mp->total_samples_in_file = (ftell(mp->f) - 8) / 4;
    mp->samples_until_repeat = mp->total_samples_in_file - mp->cur_file_offs;
    fseek(mp->f, mp->cur_file_offs * 4 + 8, SEEK_SET);""", """    if (fseek(mp->f, 0, SEEK_END) != 0) goto READ_ERROR;
    long size = ftell(mp->f);
    if (size < 12 || (size - 8) % 4 != 0 || (uint64)(size - 8) / 4 > 0x3fffffffu) goto READ_ERROR;
    mp->total_samples_in_file = (size - 8) / 4;
    if (mp->repeat_position >= mp->total_samples_in_file) goto READ_ERROR;
    if (mp->cur_file_offs >= mp->total_samples_in_file) {
      mp->cur_file_offs = 0; mp->resume_info.offset = 0; mp->state = kMsuState_Playing;
    }
    mp->samples_until_repeat = mp->total_samples_in_file - mp->cur_file_offs;
    if (fseek(mp->f, (long)mp->cur_file_offs * 4 + 8, SEEK_SET) != 0) goto READ_ERROR;""")
    replace("            zelda_apu_write(APUI00, mp->resume_info.orig_track);", "            zelda_apu_write(APUI00, 0xf0);")
    replace("""    if (g_msu_player.state)
      zelda_apu_write(APUI00, 0xf0);  // pause spc player
  }""", """    zelda_apu_write(APUI00, 0xf0);  // even if PCM is missing
  } else if (!is_reset && ((MsuPlayerResumeInfo*)msu_resume_info)->tag &&
             music_unk1 > 0 && music_unk1 < 0xf0) {
    // A state saved in MSU mode can be loaded in SPC mode.
    zelda_apu_write(APUI00, music_unk1);
  }""")
    replace("  memcpy(msu_resume_info, &g_msu_player.resume_info, sizeof(g_msu_player.resume_info));",
            """  memcpy(msu_resume_info, &g_msu_player.resume_info, sizeof(g_msu_player.resume_info));
  // Mark explicit MSU mode in an otherwise empty resume record (same layout).
  if (g_msu_player.enabled && !((MsuPlayerResumeInfo*)msu_resume_info)->tag)
    ((MsuPlayerResumeInfo*)msu_resume_info)->tag = 0x425a4d53u;""")
    # A truncated PCM seek/read is silent; never leave music data or handles
    # alive after retro_unload_game.
    return source + "\nvoid NativeCloseMsu(void) { MsuPlayer_CloseFile(&g_msu_player); }\n"
