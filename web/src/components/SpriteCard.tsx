import type { SpriteSnapshot } from "../api/types";

export function SpriteCard({ sprite, isActive }: { sprite: SpriteSnapshot; isActive: boolean }) {
  if (!sprite) return <div className="sprite-card">无精灵</div>;
  const hpPct = Math.round(sprite.hp_ratio * 100);
  const low = hpPct < 33;
  return (
    <div className={`sprite-card ${isActive ? "active" : ""}`}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <strong>{sprite.name}</strong>
        <span style={{ color: "var(--muted)", fontSize: "0.8rem" }}>{sprite.types.join("/")}</span>
      </div>
      <div style={{ fontSize: "0.85rem", color: "var(--muted)" }}>HP: {sprite.hp} / {sprite.hp_max}</div>
      <div className="hp-bar">
        <div
          className={`hp-bar-fill ${low ? "low" : ""}`}
          style={{ width: `${hpPct}%` }}
        />
      </div>
      <div style={{ fontSize: "0.85rem", marginTop: "0.25rem" }}>能量: {sprite.energy}</div>
      {sprite.stat_stages && (
        <div style={{ fontSize: "0.75rem", color: "var(--muted)" }}>
          {Object.entries(sprite.stat_stages).map(([k, v]) => `${k}:${v}`).join(" ")}
        </div>
      )}
    </div>
  );
}
