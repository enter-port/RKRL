"""运行时状态：精灵/方/对战的 mutable 状态。"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any

from rkrl import config
from rkrl.core.models import BaseStats, Sprite


@dataclass
class SpriteRuntime:
    """一只精灵在一场战斗中的可变状态。"""
    sprite: Sprite
    level: int = 100
    iv: BaseStats = None  # type: ignore[assignment]  # 由 sprite.iv_focus 推导；__post_init__ 设置
    stats: BaseStats = None  # type: ignore[assignment]  # 由公式计算；战斗初始化时填
    hp: int = 0
    energy: int = config.DEFAULT_ENERGY_INIT
    stat_stages: dict[str, int] = field(default_factory=dict)
    active_buffs: dict[str, Any] = field(default_factory=dict)
    seen_skills: set[str] = field(default_factory=set)
    fainted: bool = False
    ability_id: str = ""  # 当前选择的特性
    # === 复杂条件效果追踪字段 ===
    skills_used_count: int = 0  # 本场上场后使用技能次数
    times_attacked: int = 0  # 被攻击次数
    times_defeated_foe: int = 0  # 这只精灵累计击败对手次数
    # per-skill 永久累积状态（key = skill_id）：
    # {
    #   "sk_xxx": {
    #     "power_bonus": 30,        # 永久威力加成（+/-）
    #     "energy_cost_bonus": -1,  # 永久能耗加成（+/-）
    #     "combo_bonus": 1,         # 永久连击数加成
    #     "use_count": 2,           # 本技能使用次数
    #     "_custom": {...},         # 任意自定义状态
    #   }
    # }
    skill_state: dict[str, dict] = field(default_factory=dict)

    def get_skill_state(self, skill_id: str) -> dict:
        """获取（或初始化）该技能的永久状态。"""
        if skill_id not in self.skill_state:
            self.skill_state[skill_id] = {
                "power_bonus": 0,
                "energy_cost_bonus": 0,
                "combo_bonus": 0,
                "use_count": 0,
                "_custom": {},
            }
        return self.skill_state[skill_id]

    def __post_init__(self):
        # 推导 IV：iv_focus 维 = 10，其余 = 0
        if self.iv is None:
            focus = set(self.sprite.iv_focus)
            self.iv = BaseStats(
                hp=10 if "hp" in focus else 0,
                atk=10 if "atk" in focus else 0,
                matk=10 if "matk" in focus else 0,
                df=10 if "df" in focus else 0,
                mdf=10 if "mdf" in focus else 0,
                spd=10 if "spd" in focus else 0,
            )
        # 初始化能力等级（仅 5 维，无 hp）
        if not self.stat_stages:
            self.stat_stages = {k: 0 for k in ("atk", "matk", "df", "mdf", "spd")}
        # 默认特性
        if not self.ability_id:
            self.ability_id = self.sprite.default_ability

    def take_damage(self, amount: int) -> None:
        self.hp = max(0, self.hp - amount)
        if self.hp == 0:
            self.fainted = True

    def heal(self, amount: int) -> None:
        if self.stats:
            self.hp = min(self.stats.hp, self.hp + amount)

    def spend_energy(self, amount: int) -> bool:
        if self.energy >= amount:
            self.energy -= amount
            return True
        return False

    def gain_energy(self, amount: int, max_energy: int = config.DEFAULT_ENERGY_MAX) -> None:
        self.energy = min(max_energy, self.energy + amount)


@dataclass
class MarkInstance:
    """印记实例（数据驱动，引擎只存。具体效果由 hook 实现）。"""
    mark_id: str
    polarity: str  # "positive" / "negative"
    applied_turn: int
    expires_in: int | None = None  # None = 永久
    params: dict[str, Any] = field(default_factory=dict)


@dataclass
class SideState:
    """一方（玩家）的运行时状态。"""
    bag: list[SpriteRuntime]
    active_index: int
    magic_points: int = config.DEFAULT_MAGIC_POINTS
    is_ai: bool = False
    positive_mark: MarkInstance | None = None
    negative_mark: MarkInstance | None = None

    @property
    def active(self) -> SpriteRuntime:
        return self.bag[self.active_index]

    def has_alive_sprite(self) -> bool:
        return any(not s.fainted for s in self.bag)


@dataclass
class BattleState:
    """整场战斗的状态。"""
    sides: tuple[SideState, SideState]
    turn: int = 0
    seed: int | None = None
    rng: random.Random = field(default_factory=random.Random)
    weather: str | None = None
    weather_turns: int = 0
    event_log: list[dict] = field(default_factory=list)
    ended: bool = False
    winner: int | None = None  # 0/1/None（None=平局或未结束）
    # === 复杂条件效果追踪字段 ===
    # 通用 flags：记录各种事件状态（per-turn / per-battle）
    # 命名约定：side_{idx}_<event>_this_turn / _last_turn / _total
    flags: dict[str, Any] = field(default_factory=dict)
    # 全局计数器（per-battle）
    counters: dict[str, int] = field(default_factory=dict)

    def __post_init__(self):
        if self.seed is not None:
            self.rng = random.Random(self.seed)

    def log(self, event: dict) -> None:
        self.event_log.append(event)

    def reset_turn_flags(self) -> None:
        """回合开始时清空 *_this_turn 标记。"""
        keys_to_clear = [k for k in self.flags if k.endswith("_this_turn")]
        for k in keys_to_clear:
            # 把当前值挪到 _last_turn（用于"上回合"检查）
            last_key = k.replace("_this_turn", "_last_turn")
            self.flags[last_key] = self.flags[k]
            self.flags[k] = False
