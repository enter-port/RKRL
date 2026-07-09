import { create } from "zustand";
import type { BattleSnapshot, Action, WSMessage } from "../api/types";
import { BattleWSClient, createBattle, getBattle, submitAction } from "../api/client";

type BattleStore = {
  battle: BattleSnapshot | null;
  wsClient: BattleWSClient | null;
  legalActions: number[];
  awaitingAction: boolean;
  log: string[];
  error: string | null;
  connected: boolean;

  createAndJoin: (req: {
    side0_sprite_ids: string[];
    side1_sprite_ids: string[];
    seed?: number;
    side1_policy?: "random" | "rule" | "human";
  }) => Promise<void>;
  joinExisting: (battleId: string) => Promise<void>;
  sendAction: (action: Action) => Promise<void>;
  appendLog: (msg: string) => void;
  reset: () => void;
};

export const useBattleStore = create<BattleStore>((set, get) => ({
  battle: null,
  wsClient: null,
  legalActions: [],
  awaitingAction: false,
  log: [],
  error: null,
  connected: false,

  createAndJoin: async (req) => {
    try {
      const created = await createBattle(req);
      await get().joinExisting(created.battle_id);
    } catch (e) {
      set({ error: String(e) });
    }
  },

  joinExisting: async (battleId) => {
    try {
      const battle = await getBattle(battleId);
      set({ battle });
      const client = new BattleWSClient();
      await client.connect(battleId, "p1");
      client.on("state", (msg: WSMessage) => {
        if (msg.type === "state") {
          // 后端 state 是 perspective 视角的 dict（这里是 P1 视角）
          // 但 we want the full snapshot - 通过 getBattle 再拉一次完整状态
          getBattle(battleId).then(b => set({ battle: b }));
          set({ connected: true });
        }
      });
      client.on("action_request", (msg: WSMessage) => {
        if (msg.type === "action_request") {
          set({ legalActions: msg.legal_actions, awaitingAction: true });
        }
      });
      client.on("battle_end", (msg: WSMessage) => {
        if (msg.type === "battle_end") {
          get().appendLog(`对战结束，胜方：${msg.winner ?? "平局"}`);
          set({ awaitingAction: false });
        }
      });
      set({ wsClient: client, connected: true });
    } catch (e) {
      set({ error: String(e) });
    }
  },

  sendAction: async (action) => {
    const { wsClient, battle, legalActions } = get();
    if (!battle) return;
    try {
      // 通过 REST 提交（WS 也可，但 REST 更简单可靠）
      const result = await submitAction(battle.battle_id, action);
      set({ battle: result.state, legalActions: [], awaitingAction: false });
      get().appendLog(`P1 ${action.kind}#${action.index} → resolved=${result.resolved}`);
    } catch (e) {
      set({ error: String(e) });
    }
  },

  appendLog: (msg) => {
    set((s) => ({ log: [...s.log.slice(-99), msg] }));
  },

  reset: () => {
    const { wsClient } = get();
    if (wsClient) wsClient.close();
    set({ battle: null, wsClient: null, legalActions: [], awaitingAction: false, log: [], error: null, connected: false });
  },
}));
