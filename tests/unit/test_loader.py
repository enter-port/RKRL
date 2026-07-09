import json
import tempfile
from pathlib import Path
import pytest
from rkrl.loader.schemas import SpriteData, AbilityData, SkillData
from rkrl.loader.loader import load_sprite, load_ability, load_skill, load_all


def test_sprite_data_valid():
    data = SpriteData(
        id="spr_x", name="X", types=["fire"],
        base={"hp": 100, "atk": 50, "matk": 40, "df": 60, "mdf": 60, "spd": 70},
        learnable_skills=["sk_a"], selectable_abilities=["ab_x"],
        default_ability="ab_x",
        nature={"name": "坦率", "up": None, "down": None},
        iv_focus=["hp"],
    )
    assert data.id == "spr_x"


def test_sprite_data_invalid_iv_focus():
    with pytest.raises(Exception):
        SpriteData(
            id="x", name="x", types=["fire"],
            base={"hp": 100, "atk": 50, "matk": 40, "df": 60, "mdf": 60, "spd": 70},
            learnable_skills=[], selectable_abilities=[], default_ability="ab_x",
            nature={"name": "x", "up": None, "down": None},
            iv_focus=["a", "b", "c", "d"],  # 4 个，超上限
        )


def test_load_sprite_from_json(tmp_path):
    sprite_json = {
        "id": "spr_x", "name": "X", "types": ["fire"],
        "base": {"hp": 100, "atk": 50, "matk": 40, "df": 60, "mdf": 60, "spd": 70},
        "learnable_skills": [], "selectable_abilities": ["ab_x"],
        "default_ability": "ab_x",
        "nature": {"name": "坦率", "up": None, "down": None},
        "iv_focus": ["hp", "atk"],
    }
    p = tmp_path / "spr_x.json"
    p.write_text(json.dumps(sprite_json), encoding="utf-8")
    sprite = load_sprite(p)
    assert sprite.id == "spr_x"
    assert sprite.types == ("fire",)


def test_load_all_from_directory(tmp_path):
    # 写一个 typechart
    (tmp_path / "typechart.json").write_text(json.dumps({
        "matrix": {"fire": {"water": 0.5}}
    }), encoding="utf-8")
    # 写 sprite、ability、skill
    (tmp_path / "sprites").mkdir()
    (tmp_path / "sprites" / "spr_x.json").write_text(json.dumps({
        "id": "spr_x", "name": "X", "types": ["fire"],
        "base": {"hp": 100, "atk": 50, "matk": 40, "df": 60, "mdf": 60, "spd": 70},
        "learnable_skills": ["sk_a"], "selectable_abilities": ["ab_x"],
        "default_ability": "ab_x",
        "nature": {"name": "x", "up": None, "down": None},
        "iv_focus": ["hp"],
    }), encoding="utf-8")
    (tmp_path / "abilities").mkdir()
    (tmp_path / "abilities" / "ab_x.json").write_text(json.dumps({
        "id": "ab_x", "name": "X", "description": "", "hooks": [],
        "passive_modifiers": [],
    }), encoding="utf-8")
    (tmp_path / "skills").mkdir()
    (tmp_path / "skills" / "sk_a.json").write_text(json.dumps({
        "id": "sk_a", "name": "A", "skill_type": "fire",
        "damage_class": "physical", "tactic_class": "attack", "power": 40,
    }), encoding="utf-8")

    typechart, sprites, abilities, skills = load_all(tmp_path)
    assert "spr_x" in sprites
    assert "ab_x" in abilities
    assert "sk_a" in skills
