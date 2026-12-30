"""What the places are called: the rooms of Super Metroid by what its players call them, and the parts of Hyrule."""
from . import where

_ROOMS = """
91F8 Landing Site|92B3 Gauntlet Entrance|92FD Parlor|93AA Crateria Power Bomb Room|93D5 Crateria Save Room|93FE West Ocean
9461 Bowling Alley Path|948C Crateria Kihunter Room|94CC Forgotten Highway Elevator|94FD East Ocean
9552 Forgotten Highway Kago Room|957D Crab Maze|95A8 Forgotten Highway Elbow|95D4 Crateria Tube|95FF The Moat
962A Red Brinstar Elevator|965B Gauntlet Energy Tank Room|968F Homing Geemer Room|96BA The Climb|975C Pit Room
97B5 Blue Brinstar Elevator|9804 Bomb Torizo Room|9879 Flyway|98E2 Pre-Map Flyway|990D Terminator Room
9938 Green Brinstar Elevator|9969 Lower Mushrooms|9994 Crateria Map Room|99BD Green Pirates Shaft
99F9 Crateria Super Room|9A44 Final Missile Bombway|9A90 The Final Missile|A5ED Statues Hallway|A66A Statues Room
9AD9 Green Brinstar Main Shaft|9B5B Spore Spawn Super Room|9B9D Brinstar Pre-Map Room|9BC8 Early Supers Room
9C07 Brinstar Reserve Tank Room|9C35 Brinstar Map Room|9C5E Green Brinstar Fireflea Room
9C89 Brinstar Missile Refill|9CB3 Dachora Room|9D19 Big Pink|9D9C Spore Spawn Kihunter Room|9DC7 Spore Spawn's Room
9E11 Pink Brinstar Power Bomb Room|9E52 Green Hill Zone|9E9F Morph Ball Room|9F11 Construction Zone
9F64 Blue Brinstar Energy Tank Room|9FBA Noob Bridge|9FE5 Green Brinstar Beetom Room|A011 Etecoon Energy Tank Room
A051 Etecoon Super Room|A07B Dachora Energy Refill|A0A4 Spore Spawn Farming Room|A0D2 Waterway Energy Tank Room
A107 First Missile Room|A130 Pink Brinstar Hopper Room|A15B Hopper Energy Tank Room|A184 Big Pink Save Room
A1AD Blue Brinstar Boulder Room|A1D8 Billy Mays Room|A201 Green Brinstar Save Room|A22A Etecoon Save Room
A253 Red Tower|A293 Red Brinstar Fireflea Room|A2CE X-Ray Scope Room|A2F7 Hellway|A322 Caterpillar Room
A37C Beta Power Bomb Room|A3AE Alpha Power Bomb Room|A3DD Bat Room|A408 Below Spazer|A447 Spazer Room
A471 Warehouse Zeela Room|A4B1 Warehouse Energy Tank Room|A4DA Warehouse Kihunter Room|A521 Baby Kraid Room
A56B Kraid Eye Door Room|A59F Kraid's Room|A618 Red Tower Energy Refill|A641 Kraid Refill Station
A6A1 Warehouse Entrance|A6E2 Varia Suit Room|A70B Warehouse Save Room|A734 Caterpillar Save Room
A75D Ice Beam Acid Room|A788 Cathedral|A7B3 Cathedral Entrance|A7DE Business Center|A815 Ice Beam Gate Room
A865 Ice Beam Tutorial Room|A890 Ice Beam Room|A8B9 Ice Beam Snake Room|A8F8 Crumble Shaft|A923 Crocomire Speedway
A98D Crocomire's Room|A9E5 Hi-Jump Boots Room|AA0E Crocomire Escape|AA41 Hi-Jump Energy Tank Room
AA82 Post Crocomire Farming Room|AAB5 Post Crocomire Save Room|AADE Post Crocomire Power Bomb Room
AB07 Post Crocomire Shaft|AB3B Post Crocomire Missile Room|AB64 Grapple Tutorial Room 3
AB8F Post Crocomire Jump Room|ABD2 Grapple Tutorial Room 2|AC00 Grapple Tutorial Room 1|AC2B Grapple Beam Room
AC5A Norfair Reserve Tank Room|AC83 Green Bubbles Missile Room|ACB3 Bubble Mountain|ACF0 Speed Booster Hall
AD1B Speed Booster Room|AD5E Single Chamber|ADAD Double Chamber|ADDE Wave Beam Room|AE07 Spiky Platforms Tunnel
AE32 Volcano Room|AE74 Kronic Boost Room|AEB4 Magdollite Tunnel|AEDF Purple Shaft|AF14 Lava Dive Room
AF3F Lower Norfair Elevator|AF72 Upper Norfair Farming Room|AFA3 Rising Tide|AFCE Acid Snakes Tunnel
AFFB Spiky Acid Snakes Tunnel|B026 Crocomire Energy Refill|B051 Purple Farming Room|B07A Bat Cave
B0B4 Norfair Map Room|B0DD Bubble Mountain Save Room|B106 Frog Speedway|B139 Red Pirate Shaft
B167 Business Center Save Room|B192 Crocomire Save Room|B1BB Lower Norfair Elevator Save|B1E5 Acid Statue Room
B236 Main Hall|B283 Golden Torizo's Room|B2DA Fast Ripper Room|B305 Golden Torizo Energy Refill|B32E Ridley's Room
B37A Lower Norfair Farming Room|B3A5 Fast Pillars Setup Room|B40A Mickey Mouse Room|B457 Pillar Room
B482 Plowerhouse Room|B4AD Worst Room in the Game|B4E5 Amphitheatre|B510 Lower Norfair Spring Ball Maze
B55A Lower Norfair Power Bomb Room|B585 Red Kihunter Shaft|B5D5 Wasteland|B62B Metal Pirates Room
B656 Three Musketeers' Room|B698 Ridley Tank Room|B6C1 Screw Attack Room|B6EE Lower Norfair Fireflea Room
B741 Red Kihunter Shaft Save Room
C98E Bowling Alley|CA08 Wrecked Ship Entrance|CA52 Wrecked Ship Attic|CAAE Assembly Line|CAF6 Wrecked Ship Main Shaft
CB8B Spiky Death Room|CBD5 Electric Death Room|CC27 Wrecked Ship Energy Tank Room|CC6F Wrecked Ship Basement
CCCB Wrecked Ship Map Room|CD13 Phantoon's Room|CD5C Sponge Bath|CDA8 Wrecked Ship West Super Room
CDF1 Wrecked Ship East Super Room|CE40 Gravity Suit Room|CE8A Wrecked Ship Save Room
CED2 Glass Tunnel Save Room|CEFB Glass Tunnel|CF54 West Tunnel|CF80 East Tunnel|CFC9 Main Street|D017 Fish Tank
D055 Mama Turtle Room|D08A Crab Tunnel|D0B9 Mt. Everest|D104 Red Fish Room|D13B Watering Hole
D16D Northwest Maridia Bug Room|D1A3 Crab Shaft|D1DD Pseudo Plasma Spark Room|D21C Crab Hole
D252 West Sand Hall Tunnel|D27E Plasma Tutorial Room|D2AA Plasma Beam Room|D2D9 Thread the Needle Room
D30B Maridia Elevator Room|D340 Plasma Spark Room|D387 Kassiuz Room|D3B6 Maridia Map Room
D3DF Maridia Elevator Save Room|D408 Toilet Bowl|D433 Bug Sand Hole|D461 West Sand Hall|D48E Oasis
D4C2 East Sand Hall|D4EF West Sand Hole|D51E East Sand Hole|D54D West Aqueduct Quicksand|D57A East Aqueduct Quicksand
D5A7 Aqueduct|D5EC Butterfly Room|D617 Botwoon Hallway|D646 Pants Room|D69A East Pants Room|D6D0 Spring Ball Room
D6FD Below Botwoon Energy Tank|D72A Colosseum|D765 Aqueduct Save Room|D78F The Precious Room
D7E4 Botwoon Energy Tank Room|D81A Draygon Save Room|D845 Maridia Missile Refill|D86E Plasma Beach Quicksand
D898 Botwoon Quicksand Room|D8C5 Shaktool Room|D913 Halfie Climb Room|D95E Botwoon's Room|D9AA Space Jump Room
D9D4 Maridia Energy Refill|D9FE West Cactus Alley|DA2B East Cactus Alley|DA60 Draygon's Room
DAAE Tourian First Room|DAE1 Metroid Room 1|DB31 Metroid Room 2|DB7D Metroid Room 3|DBCD Metroid Room 4
DC19 Blue Hopper Room|DC65 Dust Torizo Room|DCB1 Big Boy Room|DCFF Seaweed Room|DD2E Tourian Recharge Room
DD58 Mother Brain's Room|DDC4 Tourian Eye Door Room|DDF3 Rinka Shaft|DE23 Mother Brain Save Room
DF1B Upper Tourian Save Room
DE4D Tourian Escape Room 1|DE7A Tourian Escape Room 2|DEA7 Tourian Escape Room 3|DEDE Tourian Escape Room 4
"""
ROOMS = {int(r[:4], 16): r[5:] for line in _ROOMS.split("\n") for r in line.split("|") if r}
AREAS = ("Crateria", "Brinstar", "Norfair", "Wrecked Ship", "Maridia", "Tourian")

# the 64 screens of each world, eight in a row; the big ones cover four
_LIGHT = """
Lost Woods|Lost Woods|Lumberjacks' Clearing|Death Mountain|Death Mountain|East Death Mountain|East Death Mountain
Far East Death Mountain
Lost Woods|Lost Woods|Foot of Death Mountain|Death Mountain|Death Mountain|East Death Mountain|East Death Mountain
Zora's Waterfall
North of Kakariko|Kakariko Fortune Teller|West of the Sanctuary|Sanctuary Grounds|Graveyard|River Bend|Potion Shop Grounds
Zora's River
Kakariko Village|Kakariko Village|East of Kakariko|Hyrule Castle Grounds|Hyrule Castle Grounds|Wooden Bridge
Eastern Ruins|Eastern Ruins
Kakariko Village|Kakariko Village|Blacksmiths' Yard|Hyrule Castle Grounds|Hyrule Castle Grounds|South of the Wooden Bridge
Eastern Ruins|Eastern Ruins
Maze Race|South Kakariko|Haunted Grove|West of Link's House|Link's House Yard|Stone Bridge|South of the Eastern Ruins
East Hyrule
Desert of Mystery|Desert of Mystery|South of the Haunted Grove|North Great Swamp|East Great Swamp|Lake Hylia|Lake Hylia
Ice Rod Cave Ledge
Desert of Mystery|Desert of Mystery|Desert Pass|Great Swamp|South Pass|Lake Hylia|Lake Hylia|East of Lake Hylia
"""
_DARK = """
Skeleton Forest|Skeleton Forest|Dark Lumberjacks' Clearing|Dark Death Mountain|Dark Death Mountain
East Dark Death Mountain|East Dark Death Mountain|Turtle Rock Summit
Skeleton Forest|Skeleton Forest|Foot of Dark Death Mountain|Dark Death Mountain|Dark Death Mountain
East Dark Death Mountain|East Dark Death Mountain|Catfish's Pond
North of the Village of Outcasts|Dark Fortune Teller|West of the Dark Chapel|Dark Chapel Grounds|Dark Graveyard
Dark River Bend|Dark Potion Shop Grounds|North of Catfish's River
Village of Outcasts|Village of Outcasts|East of the Village of Outcasts|Pyramid|Pyramid|Broken Bridge
Palace of Darkness Maze|Palace of Darkness Maze
Village of Outcasts|Village of Outcasts|Hammer Pegs Yard|Pyramid|Pyramid|South of the Broken Bridge
Palace of Darkness Maze|Palace of Darkness Maze
Digging Game|South Village of Outcasts|Stumpy's Grove|West of the Bomb Shop|Bomb Shop Yard|Hammer Bridge
South of the Palace of Darkness|East Dark World
Swamp of Evil|Swamp of Evil|South of Stumpy's Grove|North Plains of Ruin|Plains of Ruin|Ice Lake|Ice Lake|Ice Lake Ledge
Swamp of Evil|Swamp of Evil|Swamp of Evil Pass|Swamp Palace Grounds|South Dark Pass|Ice Lake|Ice Lake|East of the Ice Lake
"""
SCREENS = [[n for line in t.split("\n") for n in line.split("|") if n] for t in (_LIGHT, _DARK)]
SPOTS = {(0, 10, 12): "Master Sword Grove", (0, 181, 178): "Under the Bridge", (0, 247, 37): "Zora's Domain"}

# the doors to caves and houses: the game's number for each, the room behind it
DOORS = {int(d[:2], 16): (int(d[3:6], 16), d[7:]) for line in """
06 0F0 Old Man Cave|07 0F1 Old Man Cave|0D 0F2 Elder's House|0E 0F3 Elder's House|0F 0F4 Quarreling Brothers' House
10 0F5 Quarreling Brothers' House|11 0E3 Magic Bat's Cave|12 0E2 Lumberjack Tree|13 0F8 Superbunny Cave
14 0E8 Superbunny Cave|16 0FB Bumper Cave|17 0EB Bumper Cave|1A 0FD Fairy Ascension Cave|1B 0ED Fairy Ascension Cave
1C 0FE Spiral Cave|1D 0EE Spiral Cave|1E 0FF Paradox Cave|1F 0EF Paradox Cave|20 0DF Paradox Cave
21 0F9 Spectacle Rock Cave|22 0FA Spectacle Rock Cave|23 0EA Spectacle Rock Cave|2C 0E1 Lost Woods Hideout
2E 0E6 Death Mountain Return Cave|2F 0E7 Death Mountain Return Cave|30 0E4 Old Man's Home|31 0E5 Old Man's Home
32 055 Secret Passage|36 010 Pyramid|38 008 Fairy Cave|39 02F Kakariko Well|3A 03C Hookshot Cave|3B 02C Hookshot Cave
3C 100 Lost Woods Gamble|3D 11E Hype Cave|3E 101 Kakariko House|3F 101 Kakariko House|40 102 Sick Kid's House
41 117 Spike Cave|42 103 Kakariko Tavern|43 103 Kakariko Tavern|44 103 Bush-Covered House|45 105 Sahasrahla's Hut
46 11F Kakariko Shop|47 106 Chest Game|48 106 Brewery|49 107 Library|4A 107 Kakariko Hut|4B 108 Chicken House
4C 109 Potion Shop|4D 10A Aginah's Cave|4E 10B Floodgate|4F 10C Mimic Cave|50 10C Fairy Cave
51 11B Cave South of the Grove|52 11B Graveyard Ledge Cave|53 11C Bomb Shop|54 11C C-Shaped House|55 11E Fairy Cave
56 120 Ice Rod Cave|57 110 Red Shield Shop|58 112 Cave Shop|59 111 Archery Game|5A 112 Dark Chapel|5B 113 King's Tomb
5C 114 Waterfall Fairy|5D 115 Pond of Happiness|5E 115 Fairy Cave|5F 10D Mire Shed|60 10F Dark World Shop
61 119 Blind's Hideout|62 114 Dark Desert Hint Cave|63 116 Pyramid Fairy|64 121 Blacksmiths' House|65 122 Fortune Teller
66 122 Fortune Teller|67 118 Kakariko Chest Game|68 11A Hint Cave|69 10E Hint Cave|6A 10E Hint Cave
6B 11F Lumberjacks' House|6C 123 Mini Moldorm Cave|6D 124 Rupee Cave|6E 124 Pegasus Rocks Cave|6F 125 Rupee Cave
70 125 Spike Cave by the Ice Lake|71 126 Fairy Cave|72 126 Checkerboard Cave|7B 000 Ganon's Lair|83 127 Hammer Pegs Cave
84 120 Good Bee Cave
""".split("\n") for d in line.split("|") if d}

# what a place is called after what is found there, and as a place
PLACES = {"Magic Bat": "Magic Bat's Cave", "Sick Kid": "Sick Kid's House", "Floodgate Chest": "Floodgate",
          "Link's Uncle": "Secret Passage", "South of Grove": "Cave South of the Grove",
          "Graveyard Ledge": "Graveyard Ledge Cave", "Pegasus Rocks": "Pegasus Rocks Cave",
          "Hammer Pegs": "Hammer Pegs Cave", "Paradox Cave Upper": "Paradox Cave", "Paradox Cave Lower": "Paradox Cave"}


def cave(pos):
    """the name of a room that is no dungeon's and has nothing to find in it"""
    room, door = pos["room"], pos.get("door")
    if DOORS.get(door, (None,))[0] == room:
        return DOORS[door][1]
    if room == 0x18:                    # (one falls in by the witch's hut)
        return "Fairy Cave"
    known = {n for r, n in DOORS.values() if r == room}
    return known.pop() if len(known) == 1 else CAVE


CAVE = "Cave or house"
_titles = {}


def title(place):
    """what one of where.find()'s places is called"""
    if isinstance(place, str):
        return PLACES.get(place, place)
    if place not in _titles:            # by the doors that lead there from outside
        known = {DOORS[e][1] for _, _, _, r, x, y, e in where.ENTRANCES
                 if r == place[0] and e in DOORS and where.find({"room": r, "x": x, "y": y})[0] == place}
        _titles[place] = known.pop() if len(known) == 1 else cave({"room": place[0]})
        if _titles[place] == CAVE:      # (a room behind another is part of that)
            near = [title(to[0]) for f in where.floors(place) for _, _, kind, to in where.ways(f) if kind == "door"]
            _titles[place] = next((n for n in near if n != CAVE), CAVE)
    return _titles[place]


def here(pos):
    """where.read()'s answer -> (the place, what goes with it: the floor, the world or the area)"""
    if pos["g"] == "s":
        name = ROOMS.get(pos.get("id"))
        area = AREAS[pos["a"]]
        return (name or area, "" if not name or area in name else area)
    if "w" in pos:
        w, x, y = pos["w"], pos["x"], pos["y"]
        name = SPOTS.get((w, x, y)) or SCREENS[w][min(7, int(y // 32)) * 8 + min(7, int(x // 32))]
        return name, ("Light World", "Dark World")[w]
    place, n, _, _ = where.find(pos)
    if not isinstance(place, str):
        return cave(pos), ""
    if pos["room"] == 0x12:
        return "Sanctuary", ""
    floor = where.floors(place)[n]["l"]
    if floor.startswith("S "):
        return "Hyrule Castle Sewers", floor[2:]
    return PLACES.get(place, place), floor
