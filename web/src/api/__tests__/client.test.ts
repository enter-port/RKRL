import { describe, it, expect } from "vitest";
import { parseWSMessage, encodeWSAction, isActionLegal } from "../client";

describe("parseWSMessage", () => {
  it("parses state message", () => {
    const msg = parseWSMessage(JSON.stringify({
      type: "state", state: { turn: 5 }, turn: 5, state_hash: "abc",
    }));
    expect(msg.type).toBe("state");
    if (msg.type === "state") {
      expect(msg.turn).toBe(5);
    }
  });

  it("parses action_request message", () => {
    const msg = parseWSMessage(JSON.stringify({
      type: "action_request", side: "p1", legal_actions: [0, 1, 2],
    }));
    expect(msg.type).toBe("action_request");
    if (msg.type === "action_request") {
      expect(msg.legal_actions).toEqual([0, 1, 2]);
    }
  });
});

describe("encodeWSAction", () => {
  it("encodes skill action", () => {
    const json = encodeWSAction({ kind: "skill", index: 2 });
    const parsed = JSON.parse(json);
    expect(parsed.type).toBe("action");
    expect(parsed.action.kind).toBe("skill");
  });

  it("encodes switch action", () => {
    const json = encodeWSAction({ kind: "switch", index: 3 });
    const parsed = JSON.parse(json);
    expect(parsed.action.index).toBe(3);
  });
});

describe("isActionLegal", () => {
  it("returns true when action in legal list", () => {
    expect(isActionLegal({ kind: "skill", index: 1 }, [0, 1, 2], 8)).toBe(true);
  });

  it("returns false when action not in legal list", () => {
    expect(isActionLegal({ kind: "skill", index: 5 }, [0, 1, 2], 8)).toBe(false);
  });

  it("handles switch index correctly (offset by MAX_SKILLS)", () => {
    expect(isActionLegal({ kind: "switch", index: 0 }, [8], 8)).toBe(true);
  });
});
