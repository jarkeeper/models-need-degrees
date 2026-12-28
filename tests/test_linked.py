import pytest

from degrees.linked import numbers


@pytest.mark.parametrize("a, b", [
    ("NCT01234567", "ClinicalTrials.gov: NCT 01234567."), ("NCT01234567", "NCT: 01234567"),
    ("NTR1234", "NTR-1234"), ("ISRCTN12345678", "ISRCTN 12345678"),
    ("EudraCT 2011-123456-01", "EudraCT No. 2011-123456-01"),
    ("EudraCT number: 2011-123456", "EudraCT 2011-123456-01"),
    ("ISRCTN12345678", "RegistrationISRCTN12345678"), ("ACTRN12615000931572", "(ACTRN) 12615000931572"),
    ("ISRCTN12345678", "ISRCTN Registry (ID: 12345678)"), ("NTR1857", "(NTR) number 1857"),
    ("NCT01234567", "nct01234567"), ("NCT01234567", "NCT\n01234567"), ("NTR123", "NTR-123"),
    ("CTRI/2011/09/001234", "CTRI/2011/09/001234,"), ("UMIN000012345", "UMIN 000012345")])
def test_the_same_trial_written_two_ways_matches(a, b):
    assert numbers(a) == numbers(b) and len(numbers(a)) == 1


def test_two_trials_of_one_iranian_applicant_stay_apart():
    assert numbers("IRCT20190602123456N1") != numbers("IRCT20190602123456N2")


def test_other_numbers_are_not_trials():
    assert not numbers("The NTR gene, p = 0.0123, 12345678 people. NCT was not used in 2011.")
