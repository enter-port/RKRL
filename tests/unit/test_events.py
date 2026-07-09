from rkrl.core.events import Event, EventContext, EventBus


def test_event_enum_values():
    assert Event.ON_BATTLE_START == "on_battle_start"
    assert Event.ON_DAMAGE_CALC == "on_damage_calc"
    assert Event.ON_AFTER_DAMAGE == "on_after_damage"
    assert Event.ON_FAINT == "on_faint"


def test_event_context_basic():
    ctx = EventContext(
        event=Event.ON_TURN_START,
        engine=None,  # 测试中可为 None
        payload={"turn": 1},
    )
    assert ctx.event == Event.ON_TURN_START
    assert ctx.payload["turn"] == 1
    assert ctx.modified is False
    ctx.mark_modified()
    assert ctx.modified is True


def test_event_bus_register_and_fire():
    bus = EventBus()
    called = []

    def handler(ctx):
        called.append(ctx.payload.get("n"))

    bus.register(Event.ON_TURN_START, handler, priority=0)
    ctx = EventContext(event=Event.ON_TURN_START, engine=None, payload={"n": 1})
    bus.fire(Event.ON_TURN_START, ctx)
    assert called == [1]


def test_event_bus_priority_order():
    bus = EventBus()
    order = []

    def h_a(ctx): order.append("a")
    def h_b(ctx): order.append("b")
    def h_c(ctx): order.append("c")

    bus.register(Event.ON_AFTER_DAMAGE, h_a, priority=10)
    bus.register(Event.ON_AFTER_DAMAGE, h_b, priority=0)
    bus.register(Event.ON_AFTER_DAMAGE, h_c, priority=5)

    ctx = EventContext(event=Event.ON_AFTER_DAMAGE, engine=None)
    bus.fire(Event.ON_AFTER_DAMAGE, ctx)
    # priority 降序：a(10) → c(5) → b(0)
    assert order == ["a", "c", "b"]


def test_event_bus_unsubscribed_event_does_nothing():
    bus = EventBus()
    ctx = EventContext(event=Event.ON_FAINT, engine=None)
    bus.fire(Event.ON_FAINT, ctx)  # 不应该报错


def test_event_bus_unregister():
    bus = EventBus()
    called = []

    def h(ctx): called.append(1)
    handle = bus.register(Event.ON_TURN_END, h)
    bus.unregister(handle)
    ctx = EventContext(event=Event.ON_TURN_END, engine=None)
    bus.fire(Event.ON_TURN_END, ctx)
    assert called == []
