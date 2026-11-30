"""Regression tests for the left-ticket page cookie bootstrap.

12306 started redirecting the legacy query endpoints to ``queryG`` and now
serves the redirect target only when the session carries cookies from
``/otn/leftTicket/init``.  Without those cookies requests follows the redirect
to an HTML error page, which used to surface as JSONDecodeError.
"""

from datetime import date, timedelta
from types import SimpleNamespace

import requests

from ticket_app.client import RailwayClient
from ticket_app.configuration import AppConfig

PAIR = ("VNP", "AOH")


def row():
    fields = [""] * 36
    fields[0:4] = ["secret", "预订", "G1-number", "G1"]
    fields[6:14] = [*PAIR, "08:00", "12:00", "04:00", "Y", "left", "20300102"]
    fields[30], fields[31], fields[35] = "有", "有", "OM"
    return "|".join(fields)


def payload():
    return {"status": True, "data": {"result": [row()], "map": {"VNP": "北京南", "AOH": "上海虹桥"}}}


class Session:
    def __init__(self, *, primed=False, init_fails=False):
        self.headers = {}
        self.primed = primed
        self.init_fails = init_fails
        self.calls = []

    def get(self, url, *, params=None, timeout):
        if url.endswith("/otn/leftTicket/init"):
            self.calls.append("init")
            if self.init_fails:
                raise requests.Timeout("init")
            self.primed = True
            return SimpleNamespace(status_code=200, json=lambda: {})
        self.calls.append(url.rsplit("/", 1)[-1])
        if not self.primed:
            def not_json():
                raise ValueError("redirected to the HTML error page")
            return SimpleNamespace(status_code=200, json=not_json)
        return SimpleNamespace(status_code=200, json=payload)


def client(session):
    cfg = AppConfig.from_mapping({
        "cart_items": [{"from_station": "北京南", "to_station": "上海虹桥",
                        "train_scope": "specific", "train_code": "G1", "seat_type": "二等座"}],
        "train_date": (date.today() + timedelta(days=1)).isoformat(),
        "passenger_names": ["测试旅客"], "persist_session": False, "perf_log": False,
    })
    return RailwayClient(cfg, session=session)


def test_query_loads_left_ticket_page_before_requesting_tickets():
    session = Session()
    result = client(session).query_tickets_result(*PAIR)
    assert result.success
    assert [ticket["station_train_code"] for ticket in result.tickets] == ["G1"]
    assert session.calls == ["init", "query"]


def test_page_is_loaded_only_once_per_client():
    session = Session()
    railway = client(session)
    assert railway.query_tickets_result(*PAIR).success
    assert railway.query_tickets_result(*PAIR).success
    assert session.calls == ["init", "query", "query"]


def test_warm_session_survives_page_load_failure():
    session = Session(primed=True, init_fails=True)
    result = client(session).query_tickets_result(*PAIR)
    assert result.success
    assert session.calls == ["init", "query"]


def test_cold_session_with_failed_page_load_reports_failure_without_crashing():
    session = Session(init_fails=True)
    result = client(session).query_tickets_result(*PAIR)
    assert not result.success and not result.tickets
    assert session.calls == ["init", "query", "queryA", "queryZ"]


def test_failed_page_load_is_not_retried_immediately():
    session = Session(primed=True, init_fails=True)
    railway = client(session)
    assert railway.query_tickets_result(*PAIR).success
    assert railway.query_tickets_result(*PAIR).success
    assert session.calls.count("init") == 1
