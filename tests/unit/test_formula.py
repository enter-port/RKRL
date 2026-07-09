import pytest
from rkrl.core.formula import compute_stat, compute_stat_stage_buff
from rkrl.core.models import BaseStats, Nature


def test_compute_hp_neutral_nature():
    base = BaseStats(hp=100, atk=50, matk=40, df=60, mdf=60, spd=70)
    n = Nature(name="坦率", up=None, down=None)
    iv = BaseStats(hp=10, atk=0, matk=0, df=0, mdf=0, spd=0)
    # 生命 = [1.7*100 + 0.85*10 + 70] * (1+0) + 100 = [170+8.5+70] + 100 = 248.5+100 = 348
    # 向下取整 → 348
    hp = compute_stat("hp", base.hp, iv.hp, n)
    assert hp == 348


def test_compute_atk_with_nature():
    base = BaseStats(hp=100, atk=50, matk=40, df=60, mdf=60, spd=70)
    n = Nature(name="孤独", up="atk", down="df")
    iv_atk = 10
    # 其他 = [1.1*50 + 0.55*10 + 10] * (1+0.2) + 50 = [55+5.5+10]*1.2 + 50 = 70.5*1.2 + 50 = 84.6 + 50 = 134.6 → 134
    atk = compute_stat("atk", base.atk, iv_atk, n)
    assert atk == 134


def test_compute_df_with_nature_down():
    base = BaseStats(hp=100, atk=50, matk=40, df=60, mdf=60, spd=70)
    n = Nature(name="孤独", up="atk", down="df")
    iv_df = 0
    # 其他 = [1.1*60 + 0.55*0 + 10] * (1-0.1) + 50 = [66+10]*0.9 + 50 = 76*0.9 + 50 = 68.4 + 50 = 118.4 → 118
    df = compute_stat("df", base.df, iv_df, n)
    assert df == 118


def test_compute_stat_invalid_name():
    n = Nature(name="x", up=None, down=None)
    with pytest.raises(ValueError):
        compute_stat("xxx", 100, 10, n)


def test_stat_stage_buff_neutral():
    assert compute_stat_stage_buff(atk_stage=0, df_stage=0) == 1.0


def test_stat_stage_buff_atk_up():
    # +5 攻击、0 防御 → (1+0.5) / 1 = 1.5
    assert compute_stat_stage_buff(atk_stage=5, df_stage=0) == 1.5


def test_stat_stage_buff_atk_down():
    assert compute_stat_stage_buff(atk_stage=-3, df_stage=0) == 1.0 / 1.3


def test_stat_stage_buff_df_down():
    # 防御方能力等级下降算 "df_stage" 负值 → 分子加 0.1*|负|
    assert compute_stat_stage_buff(atk_stage=0, df_stage=-2) == 1.2


def test_stat_stage_buff_df_up():
    assert compute_stat_stage_buff(atk_stage=0, df_stage=4) == 1.0 / 1.4


def test_stat_stage_buff_max():
    # ±99 上限
    result = compute_stat_stage_buff(atk_stage=99, df_stage=-99)
    assert result == (1 + 99 * 0.1 + 99 * 0.1) / 1.0
