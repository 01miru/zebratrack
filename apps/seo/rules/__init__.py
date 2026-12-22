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
    JsonLdInvalid,
    MetaMissing,
    MetaTooLong,
    MetaTooShort,
    Noindex,
    ProductIncomplete,
    Redirect,
    StructuredDataMissing,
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
    StructuredDataMissing(),
    JsonLdInvalid(),
    ProductIncomplete(),
)
SITE_RULES: tuple[DuplicateRule, ...] = (TitleDuplicate(), MetaDuplicate())

__all__ = ["PAGE_RULES", "SITE_RULES", "DuplicateRule", "Finding", "LengthRule", "MissingRule", "PageRule"]
