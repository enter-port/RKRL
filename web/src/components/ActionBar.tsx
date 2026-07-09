import { useBattleStore } from "../store/battleStore";
import { MAX_SKILLS_PER_SPRITE } from "../api/client";
import type { Action } from "../api/types";

const SKILL_LABELS = ["技能1", "技能2", "技能3", "技能4", "技能5", "技能6", "技能7", "聚能"];

export function ActionBar() {
  const battle = useBattleStore((s) => s.battle);
  const legalActions = useBattleStore((s) => s.legalActions);
  const sendAction = useBattleStore((s) => s.sendAction);
  const awaitingAction = useBattleStore((s) => s.awaitingAction);
  const appendLog = useBattleStore((s) => s.appendLog);

  if (!battle) return null;
  const mySide = battle.sides[0];

  const handleClick = (action: Action) => {
    sendAction(action);
  };

  // 技能按钮（最多 MAX_SKILLS_PER_SPRITE 个）
  const skillButtons = Array.from({ length: MAX_SKILLS_PER_SPRITE }, (_, i) => {
    const legal = legalActions.includes(i);
    const sprite = mySide.active;
    // 只渲染 active 精灵技能表里的技能（learnable_skills + 聚能）
    const numSkills = sprite ? sprite.seen_skills.length + 4 : MAX_SKILLS_PER_SPRITE; // approximation
    const isGather = i === MAX_SKILLS_PER_SPRITE - 1;
    const showButton = i < MAX_SKILLS_PER_SPRITE; // 简化：全部显示
    if (!showButton) return null;
    return (
      <button
        key={`skill-${i}`}
        disabled={!legal || !awaitingAction}
        onClick={() => handleClick({ kind: "skill", index: i })}
        title={isGather ? "聚能 (+5 能量)" : `技能 ${i + 1}`}
      >
        {isGather ? "聚能" : SKILL_LABELS[i] || `S${i + 1}`}
      </button>
    );
  });

  // 切换按钮（背包里 6 只精灵）
  const switchButtons = mySide.bag.map((sprite, i) => {
    const actionIdx = MAX_SKILLS_PER_SPRITE + i;
    const legal = legalActions.includes(actionIdx);
    const isCurrentActive = !!(mySide.active && mySide.bag.indexOf(mySide.active) === i);
    return (
      <button
        key={`switch-${i}`}
        disabled={!legal || !awaitingAction || sprite.fainted || isCurrentActive}
        onClick={() => handleClick({ kind: "switch", index: i })}
        title={`切换到 ${sprite.name}`}
      >
        切 → {sprite.name}
      </button>
    );
  });

  return (
    <div className="action-bar">
      <div style={{ width: "100%", color: "var(--muted)", fontSize: "0.85rem" }}>
        {awaitingAction ? "你的回合，请选择动作" : battle.ended ? `对战结束 - 胜方 ${battle.winner ?? "平局"}` : "等待中..."}
      </div>
      {skillButtons}
      <span style={{ width: "100%" }} />
      {switchButtons}
    </div>
  );
}
