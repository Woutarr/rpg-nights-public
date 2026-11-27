"""Reserved organisation URL slugs that cannot be used for organisations."""

RESERVED_ORGANIZATION_SLUGS = frozenset(
    {
        "admin",
        "auth",
        "nights",
        "my",
        "privacy",
        "api",
        "en",
        "nl",
        "register",
        "login",
        "settings",
        "exhibitions",
        "events",
        "public",
        "by-slug",
    }
)


def assert_slug_not_reserved(slug: str) -> None:
    if slug in RESERVED_ORGANIZATION_SLUGS:
        from fastapi import HTTPException, status

        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Slug '{slug}' is reserved and cannot be used",
        )