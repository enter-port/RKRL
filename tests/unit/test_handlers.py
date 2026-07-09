import pytest
from rkrl.core.handlers import register, get_handler, HANDLERS
from rkrl.core.events import EventContext, Event


def setup_function():
    """每个测试前清空注册表。"""
    HANDLERS.clear()


def test_register_and_get():
    @register("ef_test")
    def my_handler(ctx: EventContext) -> None:
        ctx.payload["called"] = True

    assert get_handler("ef_test") is my_handler


def test_register_duplicate_raises():
    @register("ef_dup")
    def h1(ctx): pass

    with pytest.raises(ValueError, match="已注册"):
        @register("ef_dup")
        def h2(ctx): pass


def test_get_unknown_handler_raises():
    with pytest.raises(KeyError):
        get_handler("ef_does_not_exist")


def test_handler_callable():
    @register("ef_inc")
    def inc(ctx: EventContext) -> None:
        ctx.payload["n"] = ctx.payload.get("n", 0) + 1

    ctx = EventContext(event=Event.ON_TURN_START, engine=None, payload={})
    get_handler("ef_inc")(ctx)
    assert ctx.payload["n"] == 1
