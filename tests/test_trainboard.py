import pytest

import trainboard as tb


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


# --- Red Line timers -------------------------------------------------------


def directional(stpid, trdr, arrT, **kw):
    e = eta(arrT, **kw)
    e.update(stpId=stpid, trDr=trdr)
    return e


def test_parse_keeps_stop_direction_and_seconds_until_arrival():
    (row,) = tb.parse_response(response([directional("30017", "5", "2026-12-13T23:04:30")]))
    assert row["stpid"] == "30017" and row["trdr"] == "5" and row["eta_s"] == 270


def test_next_by_direction_picks_soonest_train_each_way():
    rows = tb.parse_response(
        response(
            [
                directional("30016", "1", "2026-12-13T23:20:00"),
                directional("30017", "5", "2026-12-13T23:09:00", dest="95th/Dan Ryan"),
                directional("30016", "1", "2026-12-13T23:03:00"),
            ]
        )
    )
    nxt = tb.next_by_direction(rows)
    assert list(nxt) == ["HOWARD", "95TH"]
    assert nxt["HOWARD"]["eta_s"] == 180 and nxt["95TH"]["eta_s"] == 540


def test_next_by_direction_none_when_no_train_that_way():
    rows = tb.parse_response(response([directional("30016", "1", "2026-12-13T23:03:00")]))
    assert tb.next_by_direction(rows)["95TH"] is None


@pytest.mark.parametrize(
    "row,elapsed,blink,label",
    [
        (None, 0, True, "--"),
        ({"delayed": True, "approaching": False, "eta_s": 600}, 0, True, "DLY"),
        ({"delayed": False, "approaching": True, "eta_s": 200}, 0, True, "DUE"),
        ({"delayed": False, "approaching": True, "eta_s": 200}, 0, False, ""),
        ({"delayed": False, "approaching": False, "eta_s": 90}, 40, True, "DUE"),
        ({"delayed": False, "approaching": False, "eta_s": 725}, 0, True, "12m"),
        # counts down live between polls
        ({"delayed": False, "approaching": False, "eta_s": 725}, 130, True, "9m"),
    ],
)
def test_minutes_label(row, elapsed, blink, label):
    assert tb.minutes_label(row, elapsed, blink) == label


# --- Scheduler: timers half the time, animations the other half -----------


def test_schedule_alternates_timers_and_rotating_animations():
    T, A = tb.TIMER_SECONDS, tb.ANIM_SECONDS
    assert tb.schedule(0, 4) == ("timers", None, 0)
    assert tb.schedule(T + 1, 4) == ("anim", 0, 1)
    cycle = T + A
    assert tb.schedule(cycle + 2, 4) == ("timers", None, 2)
    assert tb.schedule(cycle + T + 3, 4)[:2] == ("anim", 1)
    assert tb.schedule(4 * cycle + T, 4)[:2] == ("anim", 0)  # wraps around


def test_timers_and_animations_split_time_evenly():
    assert tb.TIMER_SECONDS == tb.ANIM_SECONDS
