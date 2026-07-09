// 与后端 api/schemas.py 对齐

export type SpriteSnapshot = {
  id: string;
  name: string;
  types: string[];
  hp: number;
  hp_max: number;
  hp_ratio: number;
  energy: number;
  fainted: boolean;
  seen_skills: string[];
  stat_stages?: Record<string, number>;
  active_buffs?: Array<{ buff_id: string; polarity: string; layers: number }>;
};

export type SideSnapshot = {
  magic_points: number;
  active: SpriteSnapshot | null;
  bag: SpriteSnapshot[];
  positive_mark: { mark_id: string; polarity: string } | null;
  negative_mark: { mark_id: string; polarity: string } | null;
};

export type BattleSnapshot = {
  battle_id: string;
  turn: number;
  ended: boolean;
  winner: number | null;
  sides: [SideSnapshot, SideSnapshot];
  weather: string | null;
  weather_turns: number;
};

export type Action = {
  kind: "skill" | "switch";
  index: number;
};

export type WSMessage =
  | { type: "state"; state: Record<string, unknown>; turn: number; state_hash: string }
  | { type: "event"; event: Record<string, unknown> }
  | { type: "action_request"; side: "p1" | "p2"; legal_actions: number[] }
  | { type: "battle_end"; winner: number | null }
  | { type: "pong" };

export type BattleCreated = {
  battle_id: string;
  config: {
    battle_id: string;
    side0_sprite_ids: string[];
    side1_sprite_ids: string[];
    seed: number;
  };
};

export type BattleCreateRequest = {
  side0_sprite_ids: string[];
  side1_sprite_ids: string[];
  seed?: number;
  side1_policy?: "random" | "rule" | "human";
};

export type SpriteInfo = {
  name: string;
  types: string[];
};
