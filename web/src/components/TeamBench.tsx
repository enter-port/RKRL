import type { SideSnapshot } from "../api/types";

export function TeamBench({
  side,
  activeIndex,
  onSelect,
  selectable,
  legalSwitchIndices,
}: {
  side: SideSnapshot;
  activeIndex?: number;
  onSelect?: (index: number) => void;
  selectable?: boolean;
  legalSwitchIndices?: number[];
}) {
  return (
    <div className="bench">
      {side.bag.map((sprite, i) => {
        const isCurrentActive = side.active && side.bag.indexOf(side.active) === i;
        const isFainted = sprite.fainted;
        const isLegal = legalSwitchIndices?.includes(i);
        const classes = [
          "bench-sprite",
          isCurrentActive ? "active" : "",
          isFainted ? "fainted" : "",
        ].filter(Boolean).join(" ");
        return (
          <div
            key={i}
            className={classes}
            onClick={() => {
              if (selectable && isLegal && onSelect && !isFainted && !isCurrentActive) {
                onSelect(i);
              }
            }}
            style={{ cursor: selectable && isLegal ? "pointer" : "default" }}
            title={`${sprite.name} HP ${sprite.hp}/${sprite.hp_max}`}
          >
            {sprite.name}
          </div>
        );
      })}
    </div>
  );
}
