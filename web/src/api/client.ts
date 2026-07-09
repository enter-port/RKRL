import {
  Action, BattleCreateRequest, BattleCreated, BattleSnapshot, WSMessage, SpriteInfo,
} from "./types";

const API_BASE = "/api";
export const MAX_SKILLS_PER_SPRITE = 8;

// === REST ===

export async function createBattle(req: BattleCreateRequest): Promise<BattleCreated> {
  const r = await fetch(`${API_BASE}/battle/create`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(req),
  });
  if (!r.ok) throw new Error(`createBattle failed: ${r.status}`);
  return r.json();
}

export async function getBattle(battleId: string): Promise<BattleSnapshot> {
  const r = await fetch(`${API_BASE}/battle/${battleId}`);
  if (!r.ok) throw new Error(`getBattle failed: ${r.status}`);
  return r.json();
}

export async function getSprites(): Promise<Record<string, SpriteInfo>> {
  const r = await fetch(`${API_BASE}/data/sprites`);
  return r.json();
}

export async function submitAction(battleId: string, action: Action): Promise<{ resolved: boolean; state: BattleSnapshot }> {
  const r = await fetch(`${API_BASE}/battle/${battleId}/action`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(action),
  });
  if (!r.ok) throw new Error(`submitAction failed: ${r.status}`);
  return r.json();
}

// === WebSocket ===

export class BattleWSClient {
  private ws: WebSocket | null = null;
  private listeners: { [type: string]: Array<(msg: WSMessage) => void> } = {};

  async connect(battleId: string, side: "p1" | "p2"): Promise<void> {
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const url = `${protocol}//${window.location.host}${API_BASE}/battle/${battleId}/stream?side=${side}`;
    this.ws = new WebSocket(url);
    return new Promise((resolve, reject) => {
      if (!this.ws) return reject(new Error("WebSocket creation failed"));
      this.ws.onopen = () => resolve();
      this.ws.onerror = (e) => reject(e);
      this.ws.onmessage = (event) => {
        try {
          const msg = parseWSMessage(event.data);
          (this.listeners[msg.type] || []).forEach((fn) => fn(msg));
          // 通用 "any" 监听
          (this.listeners["*"] || []).forEach((fn) => fn(msg));
        } catch (e) {
          console.error("WS parse error", e);
        }
      };
    });
  }

  on(type: string, fn: (msg: WSMessage) => void): void {
    if (!this.listeners[type]) this.listeners[type] = [];
    this.listeners[type].push(fn);
  }

  sendAction(action: Action): void {
    if (!this.ws) throw new Error("WS not connected");
    this.ws.send(encodeWSAction(action));
  }

  close(): void {
    if (this.ws) {
      this.ws.close();
      this.ws = null;
    }
  }
}

// === 辅助 ===

export function parseWSMessage(raw: string): WSMessage {
  return JSON.parse(raw) as WSMessage;
}

export function encodeWSAction(action: Action): string {
  return JSON.stringify({ type: "action", action });
}

export function isActionLegal(action: Action, legalActions: number[], maxSkills: number = MAX_SKILLS_PER_SPRITE): boolean {
  const n = action.kind === "skill" ? action.index : maxSkills + action.index;
  return legalActions.includes(n);
}
