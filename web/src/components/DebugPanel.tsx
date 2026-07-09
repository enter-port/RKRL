import { useBattleStore } from "../store/battleStore";

export function DebugPanel() {
  const battle = useBattleStore((s) => s.battle);
  const legalActions = useBattleStore((s) => s.legalActions);
  const connected = useBattleStore((s) => s.connected);

  return (
    <div className="debug-panel">
      <div>connected: {String(connected)}</div>
      <div>legal_actions: {JSON.stringify(legalActions)}</div>
      <div>turn: {battle?.turn ?? "?"}</div>
      <div>ended: {String(battle?.ended ?? false)}</div>
      <div>winner: {battle?.winner ?? "—"}</div>
      <hr style={{ borderColor: "var(--border)" }} />
      <pre>{battle ? JSON.stringify(battle, null, 2) : "no battle"}</pre>
    </div>
  );
}
