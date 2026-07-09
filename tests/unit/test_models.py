import pytest
from rkrl.core.models import BaseStats, Nature


def test_base_stats_creation():
    s = BaseStats(hp=100, atk=50, matk=40, df=60, mdf=60, spd=70)
    assert s.hp == 100
    assert s.spd == 70


def test_base_stats_immutable():
    s = BaseStats(hp=100, atk=50, matk=40, df=60, mdf=60, spd=70)
    with pytest.raises(Exception):
        s.hp = 200  # frozen


def test_nature_neutral():
    n = Nature(name="坦率", up=None, down=None)
    assert n.modifier("atk") == 0.0
    assert n.modifier("hp") == 0.0


def test_nature_up_only():
    n = Nature(name="孤独", up="atk", down="df")
    assert n.modifier("atk") == 0.2
    assert n.modifier("df") == -0.1
    assert n.modifier("hp") == 0.0
