from agentnet.attacks import bad_work, fake_reviews, impersonation


def test_impersonation_is_blocked():
    (report,) = impersonation()
    assert report.blocked
    assert sum("REFUSED" in e for e in report.events) == 5
    assert report.after == report.before == 0.5


def test_new_fake_accounts_are_blocked():
    report = fake_reviews()[0]
    assert report.blocked
    assert report.after == 0.5


def test_patient_fake_account_is_a_known_hole():
    # If this starts failing because it is blocked, update DESIGN.md: good news.
    report = fake_reviews()[1]
    assert not report.blocked


def test_bad_work_is_blocked_and_costs_reputation():
    (report,) = bad_work()
    assert report.blocked
    assert report.after < report.before
