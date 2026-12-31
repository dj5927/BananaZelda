#!/usr/bin/env python3
"""Headless BananaOS RetroArch test, on its actual ARM64 userspace under QEMU.
This is not a physical display/DRM test. All runtime files are temporary.
"""
import os
import pathlib
import queue
import subprocess
import sys
import tempfile
import threading
import time

def main():
    if len(sys.argv)!=5:raise SystemExit("usage: test_retroarch_native.py <target-root> <retroarch> <core> <data>")
    root,ra,core,data=map(lambda x:str(pathlib.Path(x).resolve()),sys.argv[1:])
    with tempfile.TemporaryDirectory(prefix="zelda-ra-") as tmp:
        p=pathlib.Path(tmp)
        cfg=p/"qa.cfg"
        cfg.write_text("\n".join(f'{k} = "{v}"' for k,v in {
            "video_driver":"null","audio_driver":"null","input_driver":"null",
            "joypad_driver":"null","video_fullscreen":"false","video_vsync":"false",
            "video_threaded":"false","audio_enable":"false","input_autodetect_enable":"false",
            "stdin_cmd_enable":"true","network_cmd_enable":"false","cheevos_enable":"false",
            "config_save_on_exit":"false","savestate_auto_save":"false","savestate_auto_load":"false",
            "savefile_directory":tmp,"savestate_directory":tmp,"system_directory":tmp,
            "screenshot_directory":tmp,"core_options_path":str(p/"options.cfg"),
            "fastforward_ratio":"1.0","video_shader_enable":"false"
        }.items())+"\n")
        env=dict(os.environ,HOME=tmp,XDG_CONFIG_HOME=tmp,XDG_RUNTIME_DIR=tmp)
        proc=subprocess.Popen(["qemu-aarch64","-L",root,ra,"--config",str(cfg),"-L",core,data],
                              cwd=tmp,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT,text=True,bufsize=1)
        lines=queue.Queue()
        def reader():
            for line in proc.stdout:lines.put(line.strip())
        threading.Thread(target=reader,daemon=True).start()
        collected=[]
        def request(command, prefix):
            proc.stdin.write(command+"\n");proc.stdin.flush()
            deadline=time.monotonic()+4
            while time.monotonic()<deadline:
                try:line=lines.get(timeout=.2)
                except queue.Empty:
                    if proc.poll() is not None:break
                    continue
                collected.append(line)
                if line.startswith(prefix):return line
            return None
        try:
            time.sleep(4)
            result=None
            for _ in range(3):
                if proc.poll() is not None:break
                result=request("READ_CORE_MEMORY 7e0010 2","READ_CORE_MEMORY 7e0010 ")
                if result:break
            print("RA read:",result,"process:",proc.poll(),flush=True)
            if not result or "-1" in result:raise RuntimeError("RetroArch native WRAM read not verified")
            print("PASS real RetroArch command/memory bridge",flush=True)
        finally:
            if proc.poll() is None:
                try:proc.stdin.write("QUIT\n");proc.stdin.flush();proc.wait(timeout=4)
                except (OSError,subprocess.TimeoutExpired):proc.terminate();proc.wait(timeout=5)
            while not lines.empty():collected.append(lines.get_nowait())
            print("\n".join(collected[-20:]),flush=True)

if __name__=="__main__":main()
