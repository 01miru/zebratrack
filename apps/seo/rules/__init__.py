"""Reguły audytu SEO: reguły stron (`PAGE_RULES`) i reguły całej witryny (`SITE_RULES`)."""

from .base import DuplicateRule, Finding, LengthRule, MissingRule, PageRule
from .duplicates import MetaDuplicate, TitleDuplicate
from .page import (
    CanonicalOther,
    FetchError,
    H1Missing,
    H1Multiple,
    HttpError,
    ImagesMissingAlt,
    MetaMissing,
    MetaTooLong,
    MetaTooShort,
    Noindex,
    Redirect,
    ThinContent,
    TitleMissing,
    TitleTooLong,
    TitleTooShort,
    UrlTooLong,
)

PAGE_RULES: tuple[PageRule, ...] = (
    FetchError(),
    HttpError(),
    Redirect(),
    Noindex(),
    TitleMissing(),
    TitleTooLong(),
    TitleTooShort(),
    MetaMissing(),
    MetaTooLong(),
    MetaTooShort(),
    H1Missing(),
    H1Multiple(),
    CanonicalOther(),
    ImagesMissingAlt(),
    ThinContent(),
    UrlTooLong(),
)
SITE_RULES: tuple[DuplicateRule, ...] = (TitleDuplicate(), MetaDuplicate())

__all__ = ["PAGE_RULES", "SITE_RULES", "DuplicateRule", "Finding", "LengthRule", "MissingRule", "PageRule"]
