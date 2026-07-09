import type { SideSnapshot } from "../api/types";

export function MagicPoints({ side, label }: { side: SideSnapshot; label: string }) {
  return (
    <div className="magic-points">
      {label}: 魔力值 {side.magic_points} / 4
    </div>
  );
}
