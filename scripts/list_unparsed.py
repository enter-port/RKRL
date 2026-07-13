"""列出所有未解析 clause 完整内容，按 skill_id 分组。"""
import sys
import io
import json
from collections import defaultdict
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

skills_by_id = {}
unparsed_by_skill = defaultdict(list)
for f in sorted(Path("rkrl/data/skills").glob("sk_*.json")):
    s = json.loads(f.read_text(encoding="utf-8"))
    skills_by_id[s["id"]] = s
    for c in s.get("_unparsed_clauses", []):
        unparsed_by_skill[s["id"]].append(c)

print(f"含未解析 clause 的技能: {len(unparsed_by_skill)} 个")
print(f"未解析 clause 总数: {sum(len(v) for v in unparsed_by_skill.values())}")
print()
print("=" * 80)
for sid, clauses in sorted(unparsed_by_skill.items()):
    s = skills_by_id[sid]
    print(f"\n[{sid}] {s['name']} ({s['skill_type']}/{s['damage_class']}/{s['tactic_class']} P{s['power']} E{s['energy_cost']})")
    print(f"  desc: {s['_description']}")
    print(f"  unparsed:")
    for c in clauses:
        print(f"    - {c}")
