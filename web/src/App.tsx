import { useBattleStore } from "./store/battleStore";
import { JoinBattleForm } from "./components/JoinBattleForm";
import { BattleField } from "./components/BattleField";
import { ActionBar } from "./components/ActionBar";
import { BattleLog } from "./components/BattleLog";
import { DebugPanel } from "./components/DebugPanel";

export default function App() {
  const battle = useBattleStore((s) => s.battle);
  const error = useBattleStore((s) => s.error);
  const reset = useBattleStore((s) => s.reset);

  return (
    <div className="app">
      <h1>RKRL 对战环境</h1>
      {error && <div style={{ color: "var(--danger)" }}>错误：{error}</div>}
      {!battle ? (
        <JoinBattleForm />
      ) : (
        <>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <div>回合 {battle.turn} | {battle.ended ? `已结束 - 胜方 ${battle.winner ?? "平局"}` : "进行中"}</div>
            <button onClick={reset}>退出</button>
          </div>
          <BattleField battle={battle} activeSide={0} />
          <ActionBar />
          <h2>事件日志</h2>
          <BattleLog />
          <h2>调试</h2>
          <DebugPanel />
        </>
      )}
    </div>
  );
}
