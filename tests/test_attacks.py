"""Each attack must have the right outcome and the exact score change."""
import pytest

from agentnet.attacks import bad_work, fake_reviews, impersonation


def test_impersonation_is_blocked():
    (report,) = impersonation()
    assert report.blocked
    assert sum("REFUSED" in e for e in report.events) == 5
    assert (report.before, report.after) == (0.5, 0.5)
    assert "The real writer's score: 0.67 -> 0.67" in report.events


def test_new_fake_accounts_are_blocked():
    report = fake_reviews()[0]
    assert report.blocked
    assert sum("0 of 10 counted" in e for e in report.events) == 2
    assert (report.before, report.after) == (0.5, 0.5)


def test_patient_fake_account_is_a_known_hole():
    # If this starts failing because it is blocked, update DESIGN.md: good news.
    report = fake_reviews()[1]
    assert not report.blocked
    assert "aaa-friend praised mallory 5 times: 0.50 -> 0.83" in report.events
    assert report.before == 0.5
    assert report.after == pytest.approx(5 / 7)


def test_bad_work_is_blocked_and_costs_reputation():
    (report,) = bad_work()
    assert report.blocked
    assert report.before == 0.5
    assert report.after == pytest.approx(1 / 3)
    assert "The next task went to: writer" in report.events
