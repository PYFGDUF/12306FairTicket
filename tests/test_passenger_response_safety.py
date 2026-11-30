"""Passenger-management and booking-passenger safety tests.

Management rows and token-bearing booking rows are separate sources. Management
data (including allEncStr) must never feed booking strings.
"""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
import requests

from ticket_app.client import RailwayClient
from ticket_app.configuration import AppError, ConnectionConfig, ResponseFormatError
from ticket_app.runtime import RunCancelled


def response(payload, *, status=200, url="https://kyfw.12306.cn/otn/passengers/query",
             content_type="application/json"):
    def json():
        if isinstance(payload, Exception):
            raise payload
        return payload

    return SimpleNamespace(status_code=status, headers={"Content-Type": content_type},
                           url=url, content=b"PRIVATE_RESPONSE", json=json)


def client_for(*responses):
    client = RailwayClient(ConnectionConfig())
    client.session.post = Mock(side_effect=list(responses))
    return client


def row(name="甲", id_no="ID-1", type_code="1"):
    return {"passenger_name": name, "passenger_id_type_code": type_code,
            "passenger_id_no": id_no, "passenger_type": "1",
            "mobile_no": "13800000000", "allEncStr": "SENTINEL-ENC"}


def management(rows, page_total=1):
    return {"status": True, "data": {"datas": rows, "pageTotal": page_total}}


def booking(rows):
    return {"status": True, "data": {"normal_passengers": rows}}


def test_management_list_returns_copies_and_sends_official_page_params():
    original = row()
    client = client_for(response(management([original])))
    contacts = client.list_passengers()
    assert contacts == [original]
    assert contacts[0] is not original
    call = client.session.post.call_args
    assert call.args[0].endswith("/otn/passengers/query")
    assert call.kwargs["data"] == {"pageIndex": 1, "pageSize": 10}
    assert call.kwargs["headers"]["Referer"].endswith("/otn/view/passengers.html")
    assert call.kwargs["headers"]["X-Requested-With"] == "XMLHttpRequest"


def test_management_empty_list_is_valid():
    assert client_for(response(management([], page_total=1))).list_passengers() == []


def test_management_reads_every_page_from_page_total():
    page_one = [row("甲%d" % i, "ID-%d" % i) for i in range(10)]
    page_two = [row("乙", "ID-X")]
    client = client_for(response(management(page_one, 2)), response(management(page_two, 2)))
    contacts = client.list_passengers()
    assert len(contacts) == 11
    assert client.session.post.call_count == 2
    assert client.session.post.call_args_list[1].kwargs["data"] == {"pageIndex": 2, "pageSize": 10}


def test_management_accepts_numeric_page_total_string():
    client = client_for(response({"status": True, "data": {"datas": [row()], "pageTotal": "1"}}))
    assert len(client.list_passengers()) == 1


@pytest.mark.parametrize("payload", [
    {"status": True, "data": {"datas": [row()]}},
    {"status": True, "data": {"datas": [row()], "pageTotal": "not-a-number"}},
    {"status": True, "data": {"datas": [row()], "pageTotal": -1}},
])
def test_management_missing_or_invalid_page_total_is_incomplete(payload):
    client = client_for(response(payload))
    with pytest.raises(AppError, match="分页信息无效"):
        client.list_passengers()
    assert client.session.post.call_count == 1


def test_management_page_total_over_cap_fails_without_partial_list():
    client = client_for(response(management([row()], 21)))
    with pytest.raises(AppError, match="安全上限"):
        client.list_passengers()
    assert client.session.post.call_count == 1


def test_management_duplicate_rows_across_pages_are_incomplete():
    client = client_for(
        response(management([row("甲", "ID-1")], 2)),
        response(management([row("甲", "ID-1")], 2)),
    )
    with pytest.raises(AppError, match="重复"):
        client.list_passengers()


def test_management_empty_page_before_last_page_is_incomplete():
    client = client_for(response(management([], 2)))
    with pytest.raises(AppError, match="为空"):
        client.list_passengers()


def test_management_page_total_change_is_incomplete():
    client = client_for(
        response(management([row("甲", "ID-1")], 2)),
        response(management([row("乙", "ID-2")], 3)),
    )
    with pytest.raises(AppError, match="不一致"):
        client.list_passengers()


@pytest.mark.parametrize("payload", [
    {"data": {"datas": [row()], "pageTotal": 1}},
    {"status": False, "data": {"datas": [row()], "pageTotal": 1}},
    {"status": True, "data": {"datas": "bad", "pageTotal": 1}},
    {"status": True, "data": {"datas": [None], "pageTotal": 1}},
    {"status": True, "data": {"datas": [{"passenger_name": " ", "passenger_id_no": "PRIVATE_PERSON_ID"}], "pageTotal": 1}},
])
def test_management_invalid_payload_is_friendly_and_does_not_expose_identity(payload, caplog):
    client = client_for(response(payload))
    with pytest.raises(AppError, match="乘车人") as error:
        client.list_passengers()
    assert "PRIVATE_PERSON_ID" not in str(error.value)
    assert "PRIVATE_PERSON_ID" not in caplog.text


@pytest.mark.parametrize("failure", ["http", "json", "network"])
def test_management_transport_failures_are_friendly(failure, caplog):
    if failure == "http":
        client = client_for(response(management([row()]), status=403))
    elif failure == "json":
        client = client_for(response(ValueError("PRIVATE_PERSON_ID")))
    else:
        client = client_for(requests.Timeout("PRIVATE_PERSON_ID"))
    with pytest.raises(AppError, match="检查登录") as error:
        client.list_passengers()
    assert "PRIVATE_PERSON_ID" not in str(error.value)
    assert "PRIVATE_PERSON_ID" not in caplog.text


def test_management_cancellation_after_response_returns_nothing():
    client = RailwayClient(ConnectionConfig())

    def finish_after_cancel(*_args, **_kwargs):
        client.cancel_token.cancel()
        return response(management([row()]))

    client.session.post = Mock(side_effect=finish_after_cancel)
    with pytest.raises(RunCancelled):
        client.list_passengers()


def test_booking_passengers_require_token_before_any_request():
    client = client_for()
    with pytest.raises(AppError, match="令牌"):
        client.get_booking_passengers("")
    client.session.post.assert_not_called()


def test_booking_passengers_send_token_and_return_copies():
    original = {**row("测试旅客", "BOOKING-ID"), "allEncStr": "BOOKING-ENC"}
    client = client_for(response(booking([original]),
                                url="https://kyfw.12306.cn/otn/confirmPassenger/getPassengerDTOs"))
    contacts = client.get_booking_passengers("SECRET-TOKEN")
    assert contacts == [original]
    assert contacts[0] is not original
    call = client.session.post.call_args
    assert call.args[0].endswith("/otn/confirmPassenger/getPassengerDTOs")
    assert call.kwargs["data"] == {"_json_att": "", "REPEAT_SUBMIT_TOKEN": "SECRET-TOKEN"}


@pytest.mark.parametrize("payload", [None, [], {"data": None}, {"data": {}}, {"status": True, "data": {}}])
def test_booking_malformed_payload_raises_format_error(payload):
    client = client_for(response(payload, url="https://kyfw.12306.cn/otn/confirmPassenger/getPassengerDTOs"))
    with pytest.raises(ResponseFormatError, match="购票乘车人"):
        client.get_booking_passengers("SECRET-TOKEN")


def test_booking_transport_failure_does_not_expose_token_or_body(caplog):
    client = client_for(response(booking([row()]), status=403,
                                url="https://kyfw.12306.cn/otn/confirmPassenger/getPassengerDTOs"))
    with pytest.raises(ResponseFormatError, match="购票乘车人"):
        client.get_booking_passengers("SECRET-TOKEN")
    assert "SECRET-TOKEN" not in caplog.text
    assert "PRIVATE_RESPONSE" not in caplog.text


def test_management_and_booking_use_separate_endpoints_and_data():
    management_row = row("甲", "MANAGEMENT-ID")
    booking_row = row("甲", "BOOKING-ID")
    client = client_for(
        response(management([management_row])),
        response(booking([booking_row]),
                 url="https://kyfw.12306.cn/otn/confirmPassenger/getPassengerDTOs"),
    )
    listed = client.list_passengers()
    booked = client.get_booking_passengers("SECRET-TOKEN")
    assert listed[0]["passenger_id_no"] == "MANAGEMENT-ID"
    assert booked[0]["passenger_id_no"] == "BOOKING-ID"
    urls = [call.args[0] for call in client.session.post.call_args_list]
    assert urls[0].endswith("/otn/passengers/query")
    assert urls[1].endswith("/otn/confirmPassenger/getPassengerDTOs")


@pytest.mark.parametrize("missing", ["passenger_id_type_code", "passenger_id_no"])
def test_booking_missing_required_identity_field_is_rejected(missing):
    incomplete = row("测试旅客", "BOOKING-ID")
    del incomplete[missing]
    client = client_for(response(booking([incomplete]),
                                url="https://kyfw.12306.cn/otn/confirmPassenger/getPassengerDTOs"))
    with pytest.raises(AppError, match="必要身份字段"):
        client.get_booking_passengers("SECRET-TOKEN")
