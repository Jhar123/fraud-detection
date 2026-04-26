from risk_rules import label_risk, score_transaction

BASE_TX = {
    "device_risk_score": 10,
    "is_international": 0,
    "amount_usd": 100,
    "velocity_24h": 1,
    "failed_logins_24h": 0,
    "prior_chargebacks": 0,
}


def test_label_risk_thresholds():
    assert label_risk(10) == "low"
    assert label_risk(35) == "medium"
    assert label_risk(75) == "high"


def test_large_amount_adds_risk():
    tx = {**BASE_TX, "amount_usd": 1200}
    assert score_transaction(tx) >= 25


def test_high_device_risk_raises_score():
    low = score_transaction({**BASE_TX, "device_risk_score": 10})
    high = score_transaction({**BASE_TX, "device_risk_score": 80})
    assert high > low


def test_medium_device_risk_raises_score():
    low = score_transaction({**BASE_TX, "device_risk_score": 10})
    mid = score_transaction({**BASE_TX, "device_risk_score": 50})
    assert mid > low


def test_international_raises_score():
    domestic = score_transaction({**BASE_TX, "is_international": 0})
    intl = score_transaction({**BASE_TX, "is_international": 1})
    assert intl > domestic


def test_high_velocity_raises_score():
    low_v = score_transaction({**BASE_TX, "velocity_24h": 1})
    high_v = score_transaction({**BASE_TX, "velocity_24h": 6})
    assert high_v > low_v


def test_medium_velocity_raises_score():
    low_v = score_transaction({**BASE_TX, "velocity_24h": 1})
    mid_v = score_transaction({**BASE_TX, "velocity_24h": 3})
    assert mid_v > low_v


def test_prior_chargebacks_raises_score():
    none = score_transaction({**BASE_TX, "prior_chargebacks": 0})
    one = score_transaction({**BASE_TX, "prior_chargebacks": 1})
    two = score_transaction({**BASE_TX, "prior_chargebacks": 2})
    assert one > none
    assert two > one


def test_failed_logins_raises_score():
    none = score_transaction({**BASE_TX, "failed_logins_24h": 0})
    some = score_transaction({**BASE_TX, "failed_logins_24h": 2})
    many = score_transaction({**BASE_TX, "failed_logins_24h": 5})
    assert some > none
    assert many > some


def test_score_clamped_between_0_and_100():
    # All risk factors maximised — should not exceed 100
    risky = {
        "device_risk_score": 90,
        "is_international": 1,
        "amount_usd": 2000,
        "velocity_24h": 10,
        "failed_logins_24h": 6,
        "prior_chargebacks": 3,
    }
    assert 0 <= score_transaction(risky) <= 100
    assert 0 <= score_transaction(BASE_TX) <= 100
