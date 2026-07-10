"""对比两个参考仓库的技能覆盖度。"""
import csv
import json
import re
from pathlib import Path

# NRC_AI CSV
with open('/tmp/skills_all.csv', encoding='utf-8-sig') as f:
    nrc = set(row['技能名'].strip() for row in csv.DictReader(f) if row.get('技能名'))

# HackerLion tree
lion = set()
if Path('lion_tree.json').exists():
    d = json.load(open('lion_tree.json', encoding='utf-8'))
    paths = [t['path'] for t in d.get('tree', []) if t['type'] == 'blob' and 'skills/' in t and '.png' in t]
    for p in paths:
        m = re.search(r'/skills/[^/]+/([^/]+)\.png$', p)
        if m:
            lion.add(m.group(1))

print(f"NRC_AI CSV: {len(nrc)} 技能")
print(f"HackerLion 图标: {len(lion)} 技能")
print(f"两者交集: {len(nrc & lion)}")
print(f"Lion 独有（图标存在但 NRC 无数据）: {len(lion - nrc)}")
print(f"前 30 个 Lion 独有: {sorted(lion - nrc)[:30]}")
