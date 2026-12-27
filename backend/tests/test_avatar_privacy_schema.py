import pytest
from pydantic import ValidationError

from app.schemas.social import SocialPrivacyPreferencesUpdate


def test_omitted_avatar_preference_remains_unchanged():
    payload = SocialPrivacyPreferencesUpdate(
        profile_visibility="connections"
    )

    assert payload.avatar_visibility is None
    assert "avatar_visibility" not in payload.model_dump(
        exclude_unset=True
    )


@pytest.mark.parametrize(
    "visibility",
    ["private", "connections", "institution", "public"],
)
def test_supported_avatar_preferences(visibility):
    payload = SocialPrivacyPreferencesUpdate(
        avatar_visibility=visibility
    )

    assert payload.avatar_visibility == visibility


@pytest.mark.parametrize(
    "visibility",
    ["everyone", "unknown", "", "PUBLIC"],
)
def test_invalid_avatar_preferences_rejected(visibility):
    with pytest.raises(ValidationError):
        SocialPrivacyPreferencesUpdate(
            avatar_visibility=visibility
        )


def test_avatar_preference_does_not_change_profile():
    payload = SocialPrivacyPreferencesUpdate(
        avatar_visibility="private"
    )

    assert payload.profile_visibility is None
    assert payload.default_post_visibility is None
