import pytest
from rkrl.core.handlers import register, get_handler, HANDLERS
from rkrl.core.events import EventContext, Event


def test_register_and_get():
    # 用唯一名字避免污染其他测试
    name = "ef_test_register_and_get_unique"
    @register(name)
    def my_handler(ctx: EventContext) -> None:
        ctx.payload["called"] = True

    assert get_handler(name) is my_handler
    # 清理
    HANDLERS.pop(name, None)


def test_register_duplicate_raises():
    name = "ef_test_dup_unique"
    @register(name)
    def h1(ctx): pass

    with pytest.raises(ValueError, match="已注册"):
        @register(name)
        def h2(ctx): pass
    # 清理
    HANDLERS.pop(name, None)


def test_get_unknown_handler_raises():
    with pytest.raises(KeyError):
        get_handler("ef_does_not_exist_xyz_unique")


def test_handler_callable():
    name = "ef_test_inc_unique"
    @register(name)
    def inc(ctx: EventContext) -> None:
        ctx.payload["n"] = ctx.payload.get("n", 0) + 1

    ctx = EventContext(event=Event.ON_TURN_START, engine=None, payload={})
    get_handler(name)(ctx)
    assert ctx.payload["n"] == 1
    # 清理
    HANDLERS.pop(name, None)
