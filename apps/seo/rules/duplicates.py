"""Reguły audytu obejmujące wszystkie strony witryny."""

from ..models import SeoIssue
from .base import DuplicateRule


class TitleDuplicate(DuplicateRule):
    """Ten sam tytuł na kilku stronach - wyszukiwarka nie wie, którą pokazać."""

    rule = SeoIssue.Rule.TITLE_DUPLICATE
    severity = SeoIssue.Severity.HIGH
    field_name = "title"


class MetaDuplicate(DuplicateRule):
    """Ten sam meta description na kilku stronach."""

    rule = SeoIssue.Rule.META_DUPLICATE
    severity = SeoIssue.Severity.MEDIUM
    field_name = "meta_description"
