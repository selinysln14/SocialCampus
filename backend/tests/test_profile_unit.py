from datetime import date

import pytest
from pydantic import ValidationError

from app.schemas.profile import ProfileUpdate


def test_valid_profile():
    profile = ProfileUpdate(
        department="Software Development",
        year_of_study=3,
        birth_date="2005-05-15",
        bio="I love programming!",
        interests=["Programming", "Gaming"],
        is_profile_public=True
    )

    assert profile.year_of_study == 3
    assert profile.birth_date == date(2005, 5, 15)
    assert profile.is_profile_public is True


def test_partial_profile_update():
    profile = ProfileUpdate(bio="New bio")

    assert profile.model_dump(exclude_unset=True) == {
        "bio": "New bio"
    }


def test_invalid_year_of_study():
    with pytest.raises(ValidationError):
        ProfileUpdate(year_of_study=10)


def test_future_birth_date():
    with pytest.raises(ValidationError):
        ProfileUpdate(birth_date="2050-01-01")


def test_invalid_bio_length():
    with pytest.raises(ValidationError):
        ProfileUpdate(bio="a" * 501)


def test_too_many_interests():
    with pytest.raises(ValidationError):
        ProfileUpdate(interests=["Gaming"] * 21)


@pytest.mark.parametrize("field", [
    "first_name",
    "last_name",
    "interests",
    "is_profile_public"
])
def test_non_nullable_fields(field):
    with pytest.raises(ValidationError):
        ProfileUpdate(**{field: None})


def test_clear_optional_field():
    profile = ProfileUpdate(bio=None)

    assert profile.model_dump(exclude_unset=True) == {
        "bio": None
    }