import type { SpriteSnapshot } from "../api/types";

export function BuffList({ sprite }: { sprite: SpriteSnapshot | null }) {
  if (!sprite || !sprite.active_buffs || sprite.active_buffs.length === 0) {
    return null;
  }
  return (
    <div className="buffs">
      {sprite.active_buffs.map((b, i) => (
        <span key={i} className={b.polarity === "debuff" ? "debuff" : "buff"}>
          {b.buff_id.replace("buf_", "")} ×{b.layers}
        </span>
      ))}
    </div>
  );
}
