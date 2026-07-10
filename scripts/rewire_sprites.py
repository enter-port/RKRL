"""把示例 sprites 的 learnable_skills 重接到新生成的 sk_NNNN 技能 ID。

按精灵主属性，从 _index.json 找出对应系别的若干技能（前 4-5 个）填进去。
这只是过渡占位——Phase B 会按真实数据重写 sprites。
"""
from __future__ import annotations

import json
from pathlib import Path


SKILLS_DIR = Path("rkrl/data/skills")
SPRITES_DIR = Path("rkrl/data/sprites")
GATHER_ID = "sk_gather"

# 加载 _index 与每个技能的 skill_type
index = json.loads((SKILLS_DIR / "_index.json").read_text(encoding="utf-8"))
type_by_id = {}
for sid in index:
    skill_json = json.loads((SKILLS_DIR / f"{sid}.json").read_text(encoding="utf-8"))
    type_by_id[sid] = skill_json["skill_type"]

# 按 skill_type 分组
skills_by_type: dict[str, list[str]] = {}
for sid, st in type_by_id.items():
    skills_by_type.setdefault(st, []).append(sid)

# sprite 主属性 → 取该系别前 5 个 attack 类技能
for sprite_path in sorted(SPRITES_DIR.glob("*.json")):
    data = json.loads(sprite_path.read_text(encoding="utf-8"))
    primary_type = data["types"][0]
    candidates = skills_by_type.get(primary_type, [])
    # 优先选 attack 类（物攻/魔攻）
    attack_ids = []
    for sid in candidates:
        skill = json.loads((SKILLS_DIR / f"{sid}.json").read_text(encoding="utf-8"))
        if skill["damage_class"] in ("physical", "magical"):
            attack_ids.append(sid)
        if len(attack_ids) >= 5:
            break
    if len(attack_ids) < 5:
        # 补 state/defense
        for sid in candidates:
            if sid in attack_ids:
                continue
            attack_ids.append(sid)
            if len(attack_ids) >= 5:
                break
    data["learnable_skills"] = attack_ids
    sprite_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{sprite_path.name}: types={data['types']} skills={attack_ids}")
