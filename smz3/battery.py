"""How full the handheld's battery is"""
import os

FOLDER = "/sys/class/power_supply"


def _line(*path):
    try:
        with open(os.path.join(FOLDER, *path)) as f:
            return f.readline().strip()
    except OSError:
        return ""


def read():
    """(percent, whether it charges), or None where there is no battery to ask"""
    try:
        names = sorted(os.listdir(FOLDER))
    except OSError:
        return None
    percent, charging = None, False
    for n in names:
        if _line(n, "type") != "Battery":
            # (this handheld's battery says "Discharging" on the cable too: the charger knows better)
            charging = charging or _line(n, "online") == "1"
        elif percent is None and _line(n, "capacity").isdigit():
            percent = min(100, int(_line(n, "capacity")))
            charging = charging or _line(n, "status") in ("Charging", "Full")
    return None if percent is None else (percent, charging)
