import pytest

from app.domain.organization.slugify import slugify_organization_name


@pytest.mark.parametrize(
    "name,expected",
    [
        ("Leiden RPG Nights", "leiden-rpg-nights"),
        ("  Haagse Spelavond  ", "haagse-spelavond"),
        ("A---B", "a-b"),
        ("!!!", "org"),
    ],
)
def test_slugify_organization_name(name: str, expected: str) -> None:
    assert slugify_organization_name(name) == expected