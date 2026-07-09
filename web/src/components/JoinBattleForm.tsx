import { useState } from "react";
import { useBattleStore } from "../store/battleStore";

export function JoinBattleForm() {
  const createAndJoin = useBattleStore((s) => s.createAndJoin);
  const joinExisting = useBattleStore((s) => s.joinExisting);
  const [p1Team, setP1Team] = useState(["spr_ignis", "spr_torrent", "spr_verdant", "spr_voltaic", "spr_draco", "spr_ignis"]);
  const [p2Team, setP2Team] = useState(["spr_draco", "spr_voltaic", "spr_torrent", "spr_verdant", "spr_ignis", "spr_draco"]);
  const [seed, setSeed] = useState(42);
  const [existingId, setExistingId] = useState("");
  const [policy, setPolicy] = useState<"random" | "rule" | "human">("random");

  const handleCreate = () => {
    createAndJoin({
      side0_sprite_ids: p1Team,
      side1_sprite_ids: p2Team,
      seed,
      side1_policy: policy,
    });
  };

  const handleJoin = () => {
    if (existingId.trim()) joinExisting(existingId.trim());
  };

  return (
    <div className="join-form">
      <h2>新建对战</h2>
      <div>
        <label>玩家队（6 个 sprite_id，逗号分隔）</label>
        <input
          style={{ width: "100%" }}
          value={p1Team.join(",")}
          onChange={(e) => setP1Team(e.target.value.split(",").map(s => s.trim()).slice(0, 6))}
        />
      </div>
      <div>
        <label>对手队</label>
        <input
          style={{ width: "100%" }}
          value={p2Team.join(",")}
          onChange={(e) => setP2Team(e.target.value.split(",").map(s => s.trim()).slice(0, 6))}
        />
      </div>
      <div>
        <label>Seed: </label>
        <input type="number" value={seed} onChange={(e) => setSeed(Number(e.target.value))} />
        <label style={{ marginLeft: "1rem" }}>对手策略: </label>
        <select value={policy} onChange={(e) => setPolicy(e.target.value as "random" | "rule" | "human")}>
          <option value="random">random</option>
          <option value="rule">rule</option>
          <option value="human">human</option>
        </select>
      </div>
      <button onClick={handleCreate}>创建并加入</button>

      <hr style={{ borderColor: "var(--border)", margin: "1rem 0" }} />

      <h2>或加入已有对战</h2>
      <input
        style={{ width: "100%" }}
        placeholder="battle_id"
        value={existingId}
        onChange={(e) => setExistingId(e.target.value)}
      />
      <button onClick={handleJoin}>加入</button>
    </div>
  );
}
