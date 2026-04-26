"""
Tests for risk_rules.py.

Scoring reference (each signal contributes independently):
  device_risk_score >= 70  → +25
  device_risk_score >= 40  → +10
  is_international == 1    → +15
  amount_usd >= 1000       → +25
  amount_usd >= 500        → +10
  velocity_24h >= 6        → +20
  velocity_24h >= 3        → +5
  failed_logins_24h >= 5   → +20
  failed_logins_24h >= 2   → +10
  prior_chargebacks >= 2   → +20
  prior_chargebacks == 1   → +5
  (all else)               → +0
  Maximum raw total: 125, clamped to 100.
"""
import pytest
from risk_rules import label_risk, score_transaction

# Baseline: every signal at its minimum — should contribute 0 points.
BASE_TX = {
    "device_risk_score": 10,
    "is_international": 0,
    "amount_usd": 100,
    "velocity_24h": 1,
    "failed_logins_24h": 0,
    "prior_chargebacks": 0,
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def tx(**overrides):
    return {**BASE_TX, **overrides}


# ---------------------------------------------------------------------------
# Exact per-signal contributions
# ---------------------------------------------------------------------------

class TestDeviceRiskScore:
    def test_low_device_risk_contributes_zero(self):
        assert score_transaction(tx(device_risk_score=10)) == 0

    def test_medium_device_risk_contributes_10(self):
        assert score_transaction(tx(device_risk_score=55)) == 10

    def test_high_device_risk_contributes_25(self):
        assert score_transaction(tx(device_risk_score=85)) == 25

    def test_boundary_below_medium_threshold(self):
        assert score_transaction(tx(device_risk_score=39)) == 0

    def test_boundary_at_medium_threshold(self):
        assert score_transaction(tx(device_risk_score=40)) == 10

    def test_boundary_just_below_high_threshold(self):
        assert score_transaction(tx(device_risk_score=69)) == 10

    def test_boundary_at_high_threshold(self):
        assert score_transaction(tx(device_risk_score=70)) == 25


class TestInternational:
    def test_domestic_contributes_zero(self):
        assert score_transaction(tx(is_international=0)) == 0

    def test_international_contributes_15(self):
        assert score_transaction(tx(is_international=1)) == 15


class TestAmountUsd:
    def test_small_amount_contributes_zero(self):
        assert score_transaction(tx(amount_usd=100)) == 0

    def test_medium_amount_contributes_10(self):
        assert score_transaction(tx(amount_usd=750)) == 10

    def test_large_amount_contributes_25(self):
        assert score_transaction(tx(amount_usd=1500)) == 25

    def test_boundary_below_medium_threshold(self):
        assert score_transaction(tx(amount_usd=499)) == 0

    def test_boundary_at_medium_threshold(self):
        assert score_transaction(tx(amount_usd=500)) == 10

    def test_boundary_just_below_large_threshold(self):
        assert score_transaction(tx(amount_usd=999)) == 10

    def test_boundary_at_large_threshold(self):
        assert score_transaction(tx(amount_usd=1000)) == 25


class TestVelocity:
    def test_low_velocity_contributes_zero(self):
        assert score_transaction(tx(velocity_24h=1)) == 0

    def test_medium_velocity_contributes_5(self):
        assert score_transaction(tx(velocity_24h=4)) == 5

    def test_high_velocity_contributes_20(self):
        assert score_transaction(tx(velocity_24h=8)) == 20

    def test_boundary_below_medium_threshold(self):
        assert score_transaction(tx(velocity_24h=2)) == 0

    def test_boundary_at_medium_threshold(self):
        assert score_transaction(tx(velocity_24h=3)) == 5

    def test_boundary_just_below_high_threshold(self):
        assert score_transaction(tx(velocity_24h=5)) == 5

    def test_boundary_at_high_threshold(self):
        assert score_transaction(tx(velocity_24h=6)) == 20


class TestFailedLogins:
    def test_no_failed_logins_contributes_zero(self):
        assert score_transaction(tx(failed_logins_24h=0)) == 0

    def test_single_failed_login_contributes_zero(self):
        assert score_transaction(tx(failed_logins_24h=1)) == 0

    def test_moderate_failed_logins_contributes_10(self):
        assert score_transaction(tx(failed_logins_24h=3)) == 10

    def test_many_failed_logins_contributes_20(self):
        assert score_transaction(tx(failed_logins_24h=6)) == 20

    def test_boundary_at_moderate_threshold(self):
        assert score_transaction(tx(failed_logins_24h=2)) == 10

    def test_boundary_just_below_high_threshold(self):
        assert score_transaction(tx(failed_logins_24h=4)) == 10

    def test_boundary_at_high_threshold(self):
        assert score_transaction(tx(failed_logins_24h=5)) == 20


class TestPriorChargebacks:
    def test_no_chargebacks_contributes_zero(self):
        assert score_transaction(tx(prior_chargebacks=0)) == 0

    def test_one_chargeback_contributes_5(self):
        assert score_transaction(tx(prior_chargebacks=1)) == 5

    def test_two_chargebacks_contributes_20(self):
        assert score_transaction(tx(prior_chargebacks=2)) == 20

    def test_many_chargebacks_contributes_20(self):
        assert score_transaction(tx(prior_chargebacks=5)) == 20


# ---------------------------------------------------------------------------
# Label boundaries
# ---------------------------------------------------------------------------

class TestLabelRisk:
    def test_score_29_is_low(self):
        assert label_risk(29) == "low"

    def test_score_30_is_medium(self):
        assert label_risk(30) == "medium"

    def test_score_59_is_medium(self):
        assert label_risk(59) == "medium"

    def test_score_60_is_high(self):
        assert label_risk(60) == "high"

    def test_score_0_is_low(self):
        assert label_risk(0) == "low"

    def test_score_100_is_high(self):
        assert label_risk(100) == "high"


# ---------------------------------------------------------------------------
# Score clamping
# ---------------------------------------------------------------------------

class TestScoreClamping:
    def test_max_risk_capped_at_100(self):
        # Raw total would be 25+15+25+20+20+20 = 125
        all_max = tx(
            device_risk_score=90,
            is_international=1,
            amount_usd=2000,
            velocity_24h=10,
            failed_logins_24h=6,
            prior_chargebacks=5,
        )
        assert score_transaction(all_max) == 100

    def test_clean_transaction_scores_zero(self):
        assert score_transaction(BASE_TX) == 0

    def test_score_never_negative(self):
        assert score_transaction(BASE_TX) >= 0


# ---------------------------------------------------------------------------
# Realistic fraud scenarios
# ---------------------------------------------------------------------------

class TestFraudScenarios:
    def test_account_takeover_scores_high(self):
        """High velocity + many failed logins + high-risk device = account takeover pattern."""
        # +25 (device) + 20 (velocity) + 20 (failed logins) = 65
        atc = tx(device_risk_score=80, velocity_24h=8, failed_logins_24h=5)
        assert score_transaction(atc) == 65
        assert label_risk(score_transaction(atc)) == "high"

    def test_international_card_fraud_scores_high(self):
        """High-risk device + international + large amount = card-not-present fraud pattern."""
        # +25 (device) + 15 (intl) + 25 (amount) = 65
        cnp = tx(device_risk_score=75, is_international=1, amount_usd=1500)
        assert score_transaction(cnp) == 65
        assert label_risk(score_transaction(cnp)) == "high"

    def test_repeat_fraudster_scores_elevated(self):
        """Repeat chargebacks + international lifts an otherwise quiet transaction."""
        # +15 (intl) + 20 (chargebacks) = 35
        repeat = tx(is_international=1, prior_chargebacks=2)
        assert score_transaction(repeat) == 35
        assert label_risk(score_transaction(repeat)) == "medium"

    def test_card_probe_scores_medium(self):
        """High velocity + medium device risk + international = low-value card-probing."""
        # +10 (device) + 15 (intl) + 20 (velocity) = 45
        probe = tx(device_risk_score=55, is_international=1, velocity_24h=7)
        assert score_transaction(probe) == 45
        assert label_risk(score_transaction(probe)) == "medium"

    def test_safe_domestic_low_value_scores_low(self):
        """Low device risk, domestic, small purchase, no history = genuinely low risk."""
        safe = tx(device_risk_score=20, amount_usd=30, velocity_24h=1)
        assert score_transaction(safe) == 0
        assert label_risk(score_transaction(safe)) == "low"

    def test_combined_all_signals_exact_score(self):
        """All mid-tier signals combine additively before clamping."""
        # +10 (device 40-69) + 15 (intl) + 10 (amount 500-999) + 5 (velocity 3-5)
        # + 10 (failed 2-4) + 5 (chargebacks 1) = 55
        combined = tx(
            device_risk_score=50,
            is_international=1,
            amount_usd=750,
            velocity_24h=4,
            failed_logins_24h=3,
            prior_chargebacks=1,
        )
        assert score_transaction(combined) == 55
        assert label_risk(score_transaction(combined)) == "medium"
