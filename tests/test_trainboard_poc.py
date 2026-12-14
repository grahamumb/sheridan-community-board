import pytest

import trainboard_poc as tb


def eta(arrT, rt="Red", dest="Howard", isApp="0", isDly="0", isSch="0"):
    return {
        "staNm": "Sheridan",
        "rt": rt,
        "destNm": dest,
        "arrT": arrT,
        "isApp": isApp,
        "isDly": isDly,
        "isSch": isSch,
    }


def response(etas, tmst="2026-12-13T23:00:00", errCd="0", errNm=None):
    return {"ctatt": {"tmst": tmst, "errCd": errCd, "errNm": errNm, "eta": etas}}


def test_minutes_computed_from_cta_timestamp_and_sorted():
    rows = tb.parse_response(
        response(
            [
                eta("2026-12-13T23:12:30", dest="95th/Dan Ryan"),
                eta("2026-12-13T23:04:00"),
            ]
        )
    )
    assert [(r["dest"], r["mins"]) for r in rows] == [("Howard", 4), ("95th/Dan Ryan", 12)]


def test_approaching_or_within_a_minute_is_due():
    rows = tb.parse_response(
        response(
            [
                eta("2026-12-13T23:05:00", isApp="1"),
                eta("2026-12-13T23:00:50"),
            ]
        )
    )
    assert all(r["due"] for r in rows)


def test_past_arrival_clamps_to_zero():
    (row,) = tb.parse_response(response([eta("2026-12-13T22:59:00")]))
    assert row["mins"] == 0


def test_missing_eta_list_means_no_rows():
    data = response([])
    del data["ctatt"]["eta"]
    assert tb.parse_response(data) == []


def test_api_error_raises():
    with pytest.raises(RuntimeError, match="102"):
        tb.parse_response(response([], errCd="102", errNm="Invalid key"))


@pytest.mark.parametrize(
    "row,label,color",
    [
        ({"delayed": True, "due": True, "mins": 0}, "DLY", tb.RED),
        ({"delayed": False, "due": True, "mins": 1}, "DUE", tb.AMBER),
        ({"delayed": False, "due": False, "mins": 7}, "7m", tb.AMBER),
    ],
)
def test_time_label(row, label, color):
    assert tb.time_label(row) == (label, color)


def test_build_query_uses_stpids_when_set(monkeypatch):
    monkeypatch.setenv("CTA_API_KEY", "k")
    monkeypatch.setenv("CTA_STPID", "30016, 30017")
    q = tb.build_query()
    assert "stpid=30016" in q and "stpid=30017" in q and "mapid" not in q


def test_build_query_falls_back_to_mapid(monkeypatch):
    monkeypatch.setenv("CTA_API_KEY", "k")
    monkeypatch.delenv("CTA_STPID", raising=False)
    monkeypatch.setenv("CTA_MAPID", "40080")
    assert "mapid=40080" in tb.build_query()
