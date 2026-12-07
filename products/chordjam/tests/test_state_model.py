import pytest

from chordjam_state_model import ChordjamState, normalize_input_velocity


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
