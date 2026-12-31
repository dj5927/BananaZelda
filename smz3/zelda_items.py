"""Validated native Y item touch selection. No game memory or SRAM writes.
Only an isolated, versioned request mailbox is written; the core validates
inventory and gameplay again and performs the same HUD operation as itself.
"""
import time
from . import emu as emu_module

ADDRESS=0x1100000
MAGIC=b"BZIT\x01"
# Old Inventory Y slots, verified against kHudItemBoxGfxPtrs and the engine
# Hud_LookupInventoryItem. Sword etc are equipment and never appear here.
SLOTS={"bow":1,"boom":2,"hookshot":3,"bombs":4,"mushroom":5,"powder":5,
       "firerod":6,"icerod":7,"bombos":8,"ether":9,"quake":10,"lamp":11,
       "hammer":12,"shovel":13,"flute":13,"net":14,"book":15,"somaria":17,
       "byrna":18,"cape":19,"mirror":20}
MAX_VALUES=(0,4,2,1,99,2,1,1,1,1,1,1,1,3,1,1,0,1,1,1,3)
MESSAGES={1:"Y 버튼 장착",2:"사용할 수 없는 아이템",3:"현재 상태에서는 장착할 수 없습니다",
          4:"아이템 상태가 변경되었습니다",5:"장착할 수 없는 아이템"}


def _request(key,snapshot):
    if not snapshot or not snapshot.get("playing"):
        return None
    item=SLOTS.get(key)
    raw=snapshot.get("inventory_raw")
    if item is None or raw is None or len(raw)<20:
        return None
    value=raw[item-1]
    if not isinstance(value,int) or not 1<=value<=MAX_VALUES[item]:
        return None
    if key=="mushroom" and value!=1 or key=="powder" and value!=2:
        return None
    if key=="shovel" and value!=1 or key=="flute" and value<2:
        return None
    if key=="mirror" and value<2:
        return None
    return item,value


def selectable(key,snapshot):
    return bool(snapshot and snapshot.get("equip_ready") and _request(key,snapshot))


def is_selected(key,snapshot):
    request=_request(key,snapshot)
    return bool(request and snapshot.get("selected_item")==request[0])


def equip(emulator,key,snapshot):
    """Return (success, notice). The core owns all item changes and validation."""
    request=_request(key,snapshot)
    if request is None:return False,MESSAGES[2]
    if not snapshot.get("equip_ready"):return False,MESSAGES[3]
    if getattr(emulator,"paused",False) or not emulator.running:return False,MESSAGES[3]
    try:
        with emulator.lock:
            before=emulator.read(ADDRESS,16)
            if len(before)!=16 or before[:5]!=MAGIC:
                return False,"아이템 장착 기능을 사용할 수 없습니다"
            if before[8]==0xA5:
                return False,"아이템 장착 처리 중입니다"
            serial=(before[9]+1)&255
            emulator.write(ADDRESS+5,bytes((serial,request[0],request[1],0xA5)))
            limit=time.monotonic()+.8
            while time.monotonic()<limit:
                after=emulator.read(ADDRESS,16)
                if len(after)!=16 or after[:5]!=MAGIC:
                    return False,"아이템 장착 응답 오류"
                if after[8]==0 and after[9]==serial:
                    status=after[10]
                    if status==1:
                        # Update only the selected-item visual hint; the actual
                        # inventory remains the monitor's read-only snapshot.
                        snapshot["selected_item"]=after[11]
                    return status==1,MESSAGES.get(status,"아이템 장착 응답 오류")
                time.sleep(.015)
            return False,"아이템 장착 응답 시간 초과"
    except (emu_module.EmuError,OSError,ValueError):
        return False,"아이템 장착 기능을 사용할 수 없습니다"