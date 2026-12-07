import pytest

from chordjam_state_model import ChordjamState, normalize_input_velocity, verified_chord_voicing


def test_verified_default_state_validates():
    ChordjamState().validate()


def test_verified_scale_domain_is_closed_at_41():
    ChordjamState(scale=41).validate()
    with pytest.raises(ValueError):
        ChordjamState(scale=42).validate()


def test_verified_absolute_velocity_scaling():
    assert normalize_input_velocity(40, 100) == 31
    assert normalize_input_velocity(100, 100) == 78
    assert normalize_input_velocity(127, 100) == 100
    assert normalize_input_velocity(40, 50) == 15


def test_verified_chord_voicing_domain():
    assert verified_chord_voicing(0) == (60, 64, 67)
    assert verified_chord_voicing(16) == (60, 64, 68, 71, 74)
    assert verified_chord_voicing(24) == (60, 64, 66, 70)
    assert verified_chord_voicing(31) == (60, 64, 67, 77)
    assert verified_chord_voicing(40) == (60, 64, 67, 71, 77)
    assert verified_chord_voicing(51) == (60, 65, 67, 71, 74)
    with pytest.raises(ValueError):
        verified_chord_voicing(52)
