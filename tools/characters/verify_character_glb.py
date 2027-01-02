"""Validate procedural character GLB candidates (meshes, skin, clips, loops, bounds)."""
from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

ROOT = Path(r"D:\Godot\new Game\0xTream\art_src\work\characters")
SPECS = {
    "mudling": {"rig": "MudlingRig", "meshes": ["Mudling_Body"], "anims": ["Idle", "Move", "Attack", "Hit"],
                "height": 1.35, "loops": ["Idle", "Move"], "max_joints": 20},
    "boss_mud": {"rig": "BossMudRig", "meshes": ["BossMud_Body", "BossMud_Weapon"],
                 "anims": ["Intro", "Idle", "Move", "Windup", "Charge", "Summon", "Hit"],
                 "height": 3.70, "loops": ["Idle", "Move"], "max_joints": 40},
    "skeleton": {"rig": "SkeletonRig", "meshes": ["Skeleton_Body", "Skeleton_Weapon"],
                 "anims": ["Idle", "Move", "Attack", "Hit"], "height": 1.55, "loops": ["Idle", "Move"],
                 "max_joints": 28},
    "crypt_skeleton": {"rig": "CryptSkeletonRig", "meshes": ["CryptSkeleton_Body", "CryptSkeleton_Weapon"],
                       "anims": ["Idle", "Move", "Attack", "Hit"], "height": 1.55, "loops": ["Idle", "Move"],
                       "max_joints": 28},
    "rust_knight": {"rig": "RustKnightRig", "meshes": ["RustKnight_Body", "RustKnight_Weapon"],
                    "anims": ["Idle", "Move", "Attack", "Hit"], "height": 1.95, "loops": ["Idle", "Move"],
                    "max_joints": 28},
    "imp_guard": {"rig": "ImpGuardRig", "meshes": ["ImpGuard_Body", "ImpGuard_Weapon"],
                  "anims": ["Idle", "Move", "Attack", "Hit"], "height": 1.45, "loops": ["Idle", "Move"],
                  "max_joints": 28},
    "demon_caster": {"rig": "DemonCasterRig", "meshes": ["DemonCaster_Body", "DemonCaster_Weapon"],
                     "anims": ["Idle", "Move", "Attack", "Hit"], "height": 1.50, "loops": ["Idle", "Move"],
                     "max_joints": 28},
    "feast_guard": {"rig": "FeastGuardRig", "meshes": ["FeastGuard_Body", "FeastGuard_Weapon"],
                    "anims": ["Idle", "Move", "Attack", "Hit"], "height": 1.85, "loops": ["Idle", "Move"],
                    "max_joints": 30},
    "bone_brute": {"rig": "BoneBruteRig", "meshes": ["BoneBrute_Body", "BoneBrute_Weapon"],
                   "anims": ["Idle", "Move", "Attack", "Hit"], "height": 2.05, "loops": ["Idle", "Move"],
                   "max_joints": 30},
    "moss_slime": {"rig": "MossSlimeRig", "meshes": ["MossSlime_Body"],
                   "anims": ["Idle", "Move", "Attack", "Hit"], "height": 1.12, "loops": ["Idle", "Move"],
                   "max_joints": 20},
    "acid_slime": {"rig": "AcidSlimeRig", "meshes": ["AcidSlime_Body"],
                   "anims": ["Idle", "Move", "Attack", "Hit"], "height": 1.05, "loops": ["Idle", "Move"],
                   "max_joints": 20},
    "oil_blob": {"rig": "OilBlobRig", "meshes": ["OilBlob_Body"],
                 "anims": ["Idle", "Move", "Attack", "Hit"], "height": 0.90, "loops": ["Idle", "Move"],
                 "max_joints": 20},
    "gold_slime": {"rig": "GoldSlimeRig", "meshes": ["GoldSlime_Body"],
                   "anims": ["Idle", "Move", "Attack", "Hit"], "height": 1.05, "loops": ["Idle", "Move"],
                   "max_joints": 20},
    "rat": {"rig": "RatRig", "meshes": ["Rat_Body"],
            "anims": ["Idle", "Move", "Attack", "Hit"], "height": 0.85, "loops": ["Idle", "Move"],
            "max_joints": 20},
    "food_scrap": {"rig": "FoodScrapRig", "meshes": ["FoodScrap_Body"],
                   "anims": ["Idle", "Move", "Attack", "Hit"], "height": 1.05, "loops": ["Idle", "Move"],
                   "max_joints": 20},
    "cursed_book": {"rig": "CursedBookRig", "meshes": ["CursedBook_Body"],
                    "anims": ["Idle", "Move", "Attack", "Hit"], "height": 1.25, "loops": ["Idle", "Move"],
                    "max_joints": 20},
    "dust_wraith": {"rig": "DustWraithRig", "meshes": ["DustWraith_Body"],
                    "anims": ["Idle", "Move", "Attack", "Hit"], "height": 1.55, "loops": ["Idle", "Move"],
                    "max_joints": 20},
    "spike_imp": {"rig": "SpikeImpRig", "meshes": ["SpikeImp_Body", "SpikeImp_Weapon"],
                  "anims": ["Idle", "Move", "Attack", "Hit"], "height": 1.35, "loops": ["Idle", "Move"],
                  "max_joints": 28},
    "boil_goblin": {"rig": "BoilGoblinRig", "meshes": ["BoilGoblin_Body", "BoilGoblin_Weapon"],
                    "anims": ["Idle", "Move", "Attack", "Hit"], "height": 1.50, "loops": ["Idle", "Move"],
                    "max_joints": 28},
    "armor_scrap": {"rig": "ArmorScrapRig", "meshes": ["ArmorScrap_Body", "ArmorScrap_Weapon"],
                    "anims": ["Idle", "Move", "Attack", "Hit"], "height": 1.50, "loops": ["Idle", "Move"],
                    "max_joints": 28},
    "boss_feast": {"rig": "BossFeastRig", "meshes": ["BossFeast_Body"],
                   "anims": ["Intro", "Idle", "Move", "Windup", "Charge", "Summon", "Hit"], "height": 3.55,
                   "loops": ["Idle", "Move"], "max_joints": 40},
    "boss_clank": {"rig": "BossClankRig", "meshes": ["BossClank_Body", "BossClank_Weapon"],
                   "anims": ["Intro", "Idle", "Move", "Windup", "Charge", "Summon", "Hit"], "height": 3.85,
                   "loops": ["Idle", "Move"], "max_joints": 40},
    "boss_boils": {"rig": "BossBoilsRig", "meshes": ["BossBoils_Body", "BossBoils_Weapon"],
                   "anims": ["Intro", "Idle", "Move", "Windup", "Charge", "Summon", "Hit"], "height": 3.90,
                   "loops": ["Idle", "Move"], "max_joints": 40},
    "boss_lich": {"rig": "BossLichRig", "meshes": ["BossLich_Body"],
                  "anims": ["Intro", "Idle", "Move", "Windup", "Charge", "Summon", "Hit"], "height": 3.90,
                  "loops": ["Idle", "Move"], "max_joints": 40},
    "boss_bones": {"rig": "BossBonesRig", "meshes": ["BossBones_Body", "BossBones_Weapon"],
                   "anims": ["Intro", "Idle", "Move", "Windup", "Charge", "Summon", "Hit"], "height": 4.05,
                   "loops": ["Idle", "Move"], "max_joints": 40},
    "boss_ceo": {"rig": "BossCeoRig", "meshes": ["BossCeo_Body", "BossCeo_Weapon"],
                 "anims": ["Intro", "Idle", "Move", "Windup", "Charge", "Summon", "Hit"], "height": 3.95,
                 "loops": ["Idle", "Move"], "max_joints": 40},
}
CT = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def parse_glb(path: Path):
    d = path.read_bytes()
    magic, ver, total = struct.unpack("<4sII", d[:12])
    jlen, jtype = struct.unpack("<I4s", d[12:20])
    j = json.loads(d[20:20 + jlen].decode("utf-8"))
    boff = 20 + jlen
    blen, btype = struct.unpack("<I4s", d[boff:boff + 8])
    binc = d[boff + 8:boff + 8 + blen]
    return j, binc


def read_accessor(j, binc, idx):
    acc = j["accessors"][idx]
    bv = j["bufferViews"][acc["bufferView"]]
    fmt, size = CT[acc["componentType"]]
    n = NC[acc["type"]]
    stride = bv.get("byteStride", size * n)
    off = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    out = []
    for i in range(acc["count"]):
        vals = struct.unpack_from("<" + fmt * n, binc, off + i * stride)
        out.append(vals if n > 1 else vals[0])
    return out


def verify(name: str):
    spec = SPECS[name]
    path = ROOT / name / f"{name}.glb"
    errs = []
    j, binc = parse_glb(path)
    jm = [m.get("name") for m in j.get("meshes", [])]
    for want in spec["meshes"]:
        if not any(m == want or m == want + "_mesh" or m.startswith(want + "_") for m in jm):
            errs.append(f"missing mesh {want} (have {jm})")
    skins = j.get("skins", [])
    if len(skins) != 1:
        errs.append(f"skins={len(skins)}")
    joints = len(skins[0]["joints"]) if skins else 0
    if joints > spec["max_joints"] or joints < 4:
        errs.append(f"joints={joints} outside budget (max {spec['max_joints']})")
    anims = {a.get("name"): a for a in j.get("animations", [])}
    for want in spec["anims"]:
        if want not in anims:
            errs.append(f"missing animation {want}")
    # loop check: first and last output values must match for every channel
    for loop in spec["loops"]:
        a = anims.get(loop)
        if not a:
            continue
        bad = 0
        for ch in a["channels"]:
            s = a["samplers"][ch["sampler"]]
            vals = read_accessor(j, binc, s["output"])
            if vals and max(abs(x - y) for x, y in zip(vals[0], vals[-1])) > 1e-3:
                bad += 1
        if bad:
            errs.append(f"loop {loop}: {bad} channels do not match first/last pose")
    # durations
    durations = {}
    for an, a in anims.items():
        mx = 0.0
        for s in a["samplers"]:
            inp = read_accessor(j, binc, s["input"])
            if inp:
                mx = max(mx, float(max(inp)))
        durations[an] = round(mx, 3)
    # geometry bounds (Y up after glTF conversion)
    lo_y, hi_y, tris, verts = 1e9, -1e9, 0, 0
    for m in j.get("meshes", []):
        for p in m.get("primitives", []):
            pos = j["accessors"][p["attributes"]["POSITION"]]
            lo_y = min(lo_y, pos["min"][1])
            hi_y = max(hi_y, pos["max"][1])
            tris += j["accessors"][p["indices"]]["count"] // 3
            verts += pos["count"]
            if "JOINTS_0" not in p["attributes"] or "WEIGHTS_0" not in p["attributes"]:
                errs.append(f"mesh {m.get('name')} not skinned")
    if lo_y < -0.03:
        errs.append(f"geometry below ground: minY={lo_y:.3f}")
    if abs(hi_y - spec["height"]) > spec["height"] * 0.06:
        errs.append(f"authored height {hi_y:.3f} drifts from target {spec['height']}")
    # only one skinning joint influence check: weights sum
    return {
        "name": name, "ok": not errs, "errors": errs, "bytes": path.stat().st_size,
        "meshes": jm, "joints": joints, "tris": tris, "verts": verts,
        "materials": len(j.get("materials", [])), "animations": durations,
        "bounds_y": [round(lo_y, 3), round(hi_y, 3)],
    }


if __name__ == "__main__":
    names = sys.argv[1:] or list(SPECS)
    all_ok = True
    for n in names:
        r = verify(n)
        all_ok = all_ok and r["ok"]
        print(json.dumps(r))
    sys.exit(0 if all_ok else 1)
