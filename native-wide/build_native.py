#!/usr/bin/env python3
"""Build only the portable engine (no CTR/3DS runtime) + libretro glue."""
import argparse
import os
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parent
UPSTREAM="8241b3b608b538163c8814ea778bf17d35998109"

def run(cmd, **kwargs):
    subprocess.run([str(x) for x in cmd],check=True,**kwargs)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--upstream",type=Path,required=True,help="clean pinned KR1 git checkout")
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--cc",default=os.environ.get("CC","gcc"))
    p.add_argument("--sdl-include",type=Path,required=True)
    p.add_argument("--sdl-lib",type=Path,required=True,help="target SDL2 library directory")
    p.add_argument("--windows",action="store_true")
    p.add_argument("--jobs",type=int,default=4)
    a=p.parse_args()
    a.upstream=a.upstream.resolve();a.out=a.out.resolve();a.out.mkdir(parents=True,exist_ok=True)
    sha=subprocess.check_output(["git","-C",str(a.upstream),"rev-parse","HEAD"],text=True).strip()
    if sha!=UPSTREAM:raise SystemExit(f"wrong upstream revision {sha}")
    eng=a.upstream/"app/jni/src"
    src=eng/"src"
    # Generate a target-local source copy; never modify the upstream source or real saves.
    # RetroArch owns SRAM, so the original frontend's relative saves/sram.dat writes are disabled.
    rtl=(src/"zelda_rtl.c").read_text(encoding="utf8")
    if rtl.count("void ZeldaWriteSram() {")!=2:raise SystemExit("unexpected engine write paths")
    rtl=rtl.replace("void ZeldaWriteSram() {","void ZeldaWriteSram() { return; // SRAM owned by frontend")
    needle="  Hud_ApplyTextTablePatch(hud_patch.ptr, hud_patch.size);"
    if rtl.count(needle)!=1:raise SystemExit("unexpected HUD language hook")
    rtl=rtl.replace(needle,needle+"\n  extern void NativeHudLoadJpkr(MemBlk, unsigned);\n  NativeHudLoadJpkr(g_zenv.dialogue_font_blk, g_zenv.dialogue_flags);")
    rtl_path=a.out/"zelda_rtl_native.c";rtl_path.write_text(rtl+"\n"+(ROOT/"native_state.inc").read_text(encoding="utf8"),encoding="utf8")
    files=[f for f in sorted(src.glob("*.c")) if f.name not in
           {"main.c","opengl.c","glsl_shader.c","second_screen.c","zelda_rtl.c","dump_state.c","messaging.c","hud.c","audio.c"}]
    # Native MSU playback uses the engine's existing streamed PCM mixer.
    # Strict mode never falls back to original BGM, including missing files.
    from patch_msu_audio import patch_audio
    audio_path=a.out/"audio_native.c"
    audio_path.write_text(patch_audio((src/"audio.c").read_text(encoding="utf8")),encoding="utf8")
    files.append(audio_path)
    messaging=(src/"messaging.c").read_text(encoding="utf8")
    needle="uint32 Text_DecodeCmd(uint8 a, const uint8 *src) {"
    if messaging.count(needle)!=1:raise SystemExit("unexpected message decoder")
    messaging=messaging.replace(needle,needle+"\n  if ((g_zenv.dialogue_flags & 8) && a >= 0x80 && a <= 0x83)\n    return TEXTCMD_MK(0x100 + ((a - 0x80) << 8) + *src, kTextCmd_IsLetter, 1);")
    needle="  bool korean = (g_zenv.dialogue_flags & kDialogueFlag_Korean) != 0;"
    if messaging.count(needle)!=1:raise SystemExit("unexpected font renderer")
    messaging=messaging.replace(needle,(ROOT/"jpkr_render.inc").read_text(encoding="utf8")+"\n"+needle)
    messaging=messaging.replace("if (c != 0x59)","if (c != 0x59 && c != 0x1ff)",1)
    msg_path=a.out/"messaging_native.c";msg_path.write_text(messaging,encoding="utf8")
    files.append(msg_path)
    # Extend only the generated HUD copy, not the pinned source or save data.
    hud_path=a.out/"hud_native.c"
    hud=(src/"hud.c").read_text(encoding="utf8")
    needle="void Hud_DrawAbilityBox() {"
    if hud.count(needle)!=1:raise SystemExit("unexpected HUD table hook")
    hud=hud.replace(needle,(ROOT/"jpkr_hud.inc").read_text(encoding="utf8")+"\n"+needle)
    needle="src_p = &kHudMirrorItemText[(link_item_mirror - 2) * 16];"
    if hud.count(needle)!=1:raise SystemExit("unexpected mirror table hook")
    hud=hud.replace(needle,"src_p = (g_jpkr_hud_loaded && link_item_mirror >= 3) ? g_jpkr_mirror_extra : kHudMirrorItemText;")
    hud_path.write_text(hud+"\n"+(ROOT/"native_items.inc").read_text(encoding="utf8"),encoding="utf8")
    files.append(hud_path)
    dump=(src/"dump_state.c").read_text(encoding="utf8")
    if a.windows:
        dump="#include <io.h>\n#include <direct.h>\n"+dump.replace("mkdir(root, 0777)","_mkdir(root)").replace("mkdir(out, 0777)","_mkdir(out)").replace("fsync(fileno(f))","_commit(_fileno(f))")
    dump_path=a.out/"dump_state_native.c";dump_path.write_text(dump,encoding="utf8")
    files.append(dump_path)
    files+=sorted((eng/"snes").glob("*.c"))
    files+=[eng/"third_party/opus-1.3.1-stripped/opus_decoder_amalgam.c",rtl_path,ROOT/"native_core.c"]
    flags=["-O3","-std=gnu11","-fno-strict-aliasing","-fomit-frame-pointer","-DNDEBUG",
           "-DSYSTEM_VOLUME_MIXER_AVAILABLE=0","-I"+str(eng),"-iquote"+str(src),"-I"+str(a.sdl_include),
           "-I"+str(eng/"third_party/opus-1.3.1-stripped"),"-I"+str(ROOT/"include")]
    if a.windows:flags+=["-include","setjmp.h"]
    if not a.windows:flags+=["-fPIC","-fvisibility=hidden"]
    from concurrent.futures import ThreadPoolExecutor
    def compile(f):
        obj=a.out/(f.parent.name+"_"+f.stem+".o")
        run([a.cc,*flags,"-c",f,"-o",obj])
        return obj
    with ThreadPoolExecutor(max_workers=max(1,min(a.jobs,8))) as pool:
        objs=list(pool.map(compile,files))
    lib=a.out/("bananazelda_native_libretro.dll" if a.windows else "bananazelda_native_libretro.so")
    run([a.cc,"-shared",*objs,"-L"+str(a.sdl_lib),"-lSDL2","-lm",
         *(["-Wl,--no-undefined"] if not a.windows else []),"-o",lib])
    print(lib)
if __name__=="__main__":main()
