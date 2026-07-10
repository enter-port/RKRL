"""统计当前已实现技能的分布。"""
import json
from collections import Counter
from pathlib import Path

SKILLS_DIR = Path("rkrl/data/skills")

skills = []
for f in sorted(SKILLS_DIR.glob("sk_*.json")):
    skills.append(json.loads(f.read_text(encoding="utf-8")))

print(f"技能总数: {len(skills)}")
print()

by_type = Counter(s["skill_type"] for s in skills)
print("按属性分布:")
type_zh = {
    "normal":"普通","grass":"草","fire":"火","water":"水","light":"光",
    "ground":"地","ice":"冰","dragon":"龙","electric":"电","poison":"毒",
    "bug":"虫","martial":"武","wing":"翼","cute":"萌","ghost":"幽",
    "dark":"恶","machine":"机械","illusion":"幻",
}
for t in sorted(by_type, key=lambda x: -by_type[x]):
    print(f"  {type_zh.get(t, t)} ({t}): {by_type[t]}")

print()
by_class = Counter(s["damage_class"] for s in skills)
print("按伤害类别:", dict(by_class))

by_tactic = Counter(s["tactic_class"] for s in skills)
print("按战术类别:", dict(by_tactic))

counter_count = sum(1 for s in skills if s["can_counter"])
print(f"可应对技能: {counter_count} / {len(skills)}")

# 有 effect 描述的
with_desc = sum(1 for s in skills if s.get("_description"))
print(f"有效果描述: {with_desc} / {len(skills)}")
