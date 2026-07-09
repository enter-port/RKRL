import type { BattleSnapshot } from "../api/types";
import { SpriteCard } from "./SpriteCard";
import { MagicPoints } from "./MagicPoints";
import { BuffList } from "./BuffList";
import { TeamBench } from "./TeamBench";

export function BattleField({
  battle,
  activeSide,
  legalSwitchIndices,
  onSelectSwitch,
}: {
  battle: BattleSnapshot;
  activeSide: 0 | 1;
  legalSwitchIndices?: number[];
  onSelectSwitch?: (index: number) => void;
}) {
  const p0 = battle.sides[0];
  const p1 = battle.sides[1];
  return (
    <div className="battle-field">
      <div>
        <MagicPoints side={p0} label="玩家" />
        <SpriteCard sprite={p0.active!} isActive={activeSide === 0} />
        <BuffList sprite={p0.active} />
        <TeamBench
          side={p0}
          selectable={activeSide === 0}
          legalSwitchIndices={legalSwitchIndices}
          onSelect={onSelectSwitch}
        />
      </div>
      <div>
        <MagicPoints side={p1} label="对手" />
        <SpriteCard sprite={p1.active!} isActive={activeSide === 1} />
        <BuffList sprite={p1.active} />
        <TeamBench side={p1} />
      </div>
    </div>
  );
}
