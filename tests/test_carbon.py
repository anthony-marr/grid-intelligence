from grid_intelligence.carbon import weighted_carbon_intensity


def test_all_nuclear_is_zero():
    assert weighted_carbon_intensity({"nuclear": 100.0}) == 0.0


def test_all_coal_is_coal_factor():
    assert weighted_carbon_intensity({"coal": 100.0}) == 1025.0


def test_half_coal_half_nuclear():
    mix = {"coal": 50.0, "nuclear": 50.0}
    assert weighted_carbon_intensity(mix) == 512.5


def test_empty_mix_is_none():
    assert weighted_carbon_intensity({}) is None


def test_unrecognized_fuel_does_not_dilute_the_result():
    # The dbt mart inner-joins on the factor table, so unknown fuels drop out.
    assert weighted_carbon_intensity({"coal": 100.0, "bogus": 100.0}) == 1025.0


def test_none_values_are_treated_as_zero():
    mix = {"coal": None, "nuclear": 100.0}
    assert weighted_carbon_intensity(mix) == 0.0


def test_unknown_fuel_counts_in_total_with_zero_factor():
    # 'unknown' is a known key with factor 0: it lowers the intensity.
    mix = {"coal": 100.0, "unknown": 100.0}
    assert weighted_carbon_intensity(mix) == 512.5


def test_non_positive_total_is_none():
    assert weighted_carbon_intensity({"coal": 0.0}) is None
    assert weighted_carbon_intensity({"pumped_storage": -50.0}) is None
    assert weighted_carbon_intensity({"bogus": 100.0}) is None
