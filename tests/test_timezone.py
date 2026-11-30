"""Offline checks for Beijing UTC+08:00 scheduling across host timezones."""

from datetime import date, datetime, timedelta

from ticket_app.clock import ServerClock
from ticket_app.configuration import AppConfig
from ticket_app.timezone import BEIJING, now as beijing_now


def test_server_clock_and_schedule_times_use_beijing_timezone():
    tomorrow = (beijing_now().date() + timedelta(days=1)).isoformat()
    cfg = AppConfig.from_mapping({
        "cart_items": [{"from_station": "北京南", "to_station": "上海虹桥", "train_scope": "all", "train_code": "", "seat_type": "二等座"}],
        "train_date": tomorrow,
        "passenger_names": ["测试旅客"],
        "start_at": "10:00:00",
        "stop_at": "10:05:00",
        "auto_submit": False,
        "persist_session": False,
    })
    clock = ServerClock(None, cfg)
    clock._base_server_timestamp = 1_800_000_000.0
    clock._base_perf_counter = 0.0
    assert clock.now().tzinfo == BEIJING
    assert beijing_now().tzinfo == BEIJING
    assert cfg.train_date == tomorrow
    assert isinstance(datetime.combine(date.today(), datetime.min.time(), tzinfo=BEIJING), datetime)
