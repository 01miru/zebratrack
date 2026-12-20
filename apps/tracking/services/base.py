"""Generyczna klasa bazowa serwisów."""

from abc import ABC, abstractmethod
from typing import Any


class BaseService[T](ABC):
    """Bazowa klasa warstwy serwisów.

    Serwis przyjmuje dane wejściowe w konstruktorze, a całą logikę wykonuje w `execute`.
    Typ `T` to wynik zwracany przez serwis. Wygodny skrót: `Serwis.call(...)`.
    """

    @classmethod
    def call(cls, *args: Any, **kwargs: Any) -> T:
        """Tworzy serwis i od razu go wykonuje."""
        return cls(*args, **kwargs).execute()

    @abstractmethod
    def execute(self) -> T:
        """Wykonuje logikę serwisu i zwraca jej wynik."""
