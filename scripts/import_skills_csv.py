"""把 NRC_AI 仓库的 skills_all.csv 批量转换为 rkrl/data/skills/*.json。

用法：
    curl -sL "https://raw.githubusercontent.com/ColinHong10/NRC_AI/main/data/skills_all.csv" -o /tmp/skills_all.csv
    python scripts/import_skills_csv.py /tmp/skills_all.csv

输出：rkrl/data/skills/sk_0001.json ... sk_0468.json
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path


# 中文系别 → 英文（对齐 typechart.json 的 18 种）
TYPE_ZH_TO_EN = {
    "普通系": "normal",
    "草系": "grass",
    "火系": "fire",
    "水系": "water",
    "光系": "light",
    "地系": "ground",
    "冰系": "ice",
    "龙系": "dragon",
    "电系": "electric",
    "毒系": "poison",
    "虫系": "bug",
    "武系": "martial",
    "翼系": "wing",
    "萌系": "cute",
    "幽系": "ghost",
    "恶系": "dark",
    "机械系": "machine",
    "幻系": "illusion",
}

# 中文类型 → damage_class + tactic_class
# 物攻 → physical + attack
# 魔攻 → magical + attack
# 变化 → status + state
# 防御 → status + defense
CLASS_MAP = {
    "物攻": ("physical", "attack"),
    "魔攻": ("magical", "attack"),
    "变化": ("status", "state"),
    "防御": ("status", "defense"),
}

# 描述含这些关键词时推断 can_counter
COUNTER_KEYWORDS = ["应对"]


def parse_effect(description: str) -> dict:
    """从中文描述中粗略解析 effect 字段。

    v1 阶段：不解析具体效果，只保留描述文本作为 _description。
    后续可以按需扩展（燃烧/中毒/能力等级等）。
    """
    desc = (description or "").strip()
    return {"_description": desc} if desc else {}


def infer_can_counter(description: str) -> bool:
    desc = (description or "")
    return any(kw in desc for kw in COUNTER_KEYWORDS)


def parse_row(row: dict) -> dict | None:
    name = (row.get("技能名") or "").strip()
    type_zh = (row.get("属性") or "").strip()
    class_zh = (row.get("类型") or "").strip()
    power_str = (row.get("威力") or "0").strip()
    energy_str = (row.get("耗能") or "0").strip()
    description = (row.get("效果描述") or "").strip()

    # 跳过 header
    if not name or name == "技能名":
        return None
    if type_zh not in TYPE_ZH_TO_EN:
        return None
    if class_zh not in CLASS_MAP:
        return None

    try:
        power = int(power_str) if power_str else 0
    except ValueError:
        power = 0
    try:
        energy_cost = int(energy_str) if energy_str else 0
    except ValueError:
        energy_cost = 0

    skill_type = TYPE_ZH_TO_EN[type_zh]
    damage_class, tactic_class = CLASS_MAP[class_zh]
    can_counter = infer_can_counter(description)

    return {
        "name": name,
        "skill_type": skill_type,
        "damage_class": damage_class,
        "tactic_class": tactic_class,
        "power": power,
        "energy_cost": energy_cost,
        "hp_cost": 0,
        "priority": 0,
        "can_counter": can_counter,
        "combo_tag": False,
        "effects": [],
        "_description": description,
        "_source_spirit": (row.get("所属精灵") or "").strip(),
    }


def main():
    if len(sys.argv) < 2:
        print("用法: python import_skills_csv.py <skills.csv> [output_dir]")
        sys.exit(1)

    csv_path = Path(sys.argv[1])
    output_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("rkrl/data/skills")

    # 先清空旧的占位技能
    output_dir.mkdir(parents=True, exist_ok=True)
    for old in output_dir.glob("sk_*.json"):
        old.unlink()

    # 读取 CSV（带 BOM 处理）
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    count = 0
    skipped = 0
    for i, row in enumerate(rows, start=1):
        parsed = parse_row(row)
        if parsed is None:
            skipped += 1
            continue
        skill_id = f"sk_{i:04d}"
        parsed["id"] = skill_id
        # 按 schema 字段顺序输出
        out = {
            "id": skill_id,
            "name": parsed["name"],
            "skill_type": parsed["skill_type"],
            "damage_class": parsed["damage_class"],
            "tactic_class": parsed["tactic_class"],
            "power": parsed["power"],
            "energy_cost": parsed["energy_cost"],
            "hp_cost": parsed["hp_cost"],
            "priority": parsed["priority"],
            "can_counter": parsed["can_counter"],
            "combo_tag": parsed["combo_tag"],
            "effects": parsed["effects"],
            "_description": parsed["_description"],
            "_source_spirit": parsed["_source_spirit"],
        }
        out_path = output_dir / f"{skill_id}.json"
        out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
        count += 1

    print(f"Generated {count} skill JSON files in {output_dir} (skipped {skipped})")

    # 同时生成一个 index 文件：{skill_id: name}
    index = {}
    for i, row in enumerate(rows, start=1):
        parsed = parse_row(row)
        if parsed is None:
            continue
        index[f"sk_{i:04d}"] = parsed["name"]
    index_path = output_dir / "_index.json"
    index_path.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Index written to {index_path} ({len(index)} entries)")


if __name__ == "__main__":
    main()
