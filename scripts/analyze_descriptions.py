"""抽样分析所有技能描述，找出常见模式。"""
import json
import re
import sys
import io
from collections import Counter
from pathlib import Path

# 强制 stdout 为 utf-8（Windows 控制台兼容）
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

SKILLS_DIR = Path("rkrl/data/skills")

skills = []
for f in sorted(SKILLS_DIR.glob("sk_*.json")):
    skills.append(json.loads(f.read_text(encoding="utf-8")))

# 1. 看前 50 个描述
print("=== 前 30 个技能描述 ===")
for s in skills[:30]:
    print(f"[{s['id']}] {s['name']} ({s['skill_type']}/{s['damage_class']}/{s['tactic_class']} P{s['power']} E{s['energy_cost']})")
    print(f"  {s.get('_description', '')}")

# 2. 按关键词统计常见效果
print("\n=== 关键词频次 ===")
keywords = [
    "燃烧", "中毒", "冻结", "麻痹", "睡眠", "迷惑",  # 状态
    "中毒", "剧毒", "流血",
    "攻击+", "攻击-", "防御+", "防御-", "魔攻+", "魔攻-", "魔防+", "魔防-", "速度+", "速度-",
    "威力+", "威力-", "威力×", "威力*", "威力提升", "威力增加", "永久",
    "能量", "回复", "扣除", "获得",
    "应对",  # can_counter
    "连击",
    "天气",
    "印记",
    "护盾", "减伤",
    "本系", "STAB",
    "条件", "HP低于", "HP <", "受到",
    "复制", "镜像", "随机",
    "波及", "全体",
    "异常",
    "驱散", "清除",
    "免疫",
]
counts = {}
for kw in keywords:
    counts[kw] = sum(1 for s in skills if kw in s.get("_description", ""))
sorted_counts = sorted(counts.items(), key=lambda x: -x[1])
for kw, c in sorted_counts:
    if c > 0:
        print(f"  {kw}: {c}")

# 3. 描述长度分布
print("\n=== 描述长度分布 ===")
lengths = [len(s.get("_description", "")) for s in skills]
print(f"  最短: {min(lengths)}, 最长: {max(lengths)}, 平均: {sum(lengths)//len(lengths)}")
print(f"  空描述: {sum(1 for l in lengths if l == 0)}")

# 4. 短描述（前 10 字符）模式
print("\n=== 描述前缀模式 (前 12 字符，前 30) ===")
prefix_counts = Counter()
for s in skills:
    desc = s.get("_description", "")
    # 取第一个分句
    first_clause = re.split(r"[，。；,;]", desc)[0] if desc else ""
    prefix_counts[first_clause[:20]] += 1
for p, c in prefix_counts.most_common(40):
    print(f"  [{c}] {p}")
