import { useEffect, useRef } from "react";
import { useBattleStore } from "../store/battleStore";

export function BattleLog() {
  const log = useBattleStore((s) => s.log);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (ref.current) ref.current.scrollTop = ref.current.scrollHeight;
  }, [log]);

  return (
    <div className="battle-log" ref={ref}>
      {log.length === 0 ? <p style={{ color: "var(--muted)" }}>(暂无事件)</p> :
        log.map((line, i) => <p key={i}>{line}</p>)}
    </div>
  );
}
