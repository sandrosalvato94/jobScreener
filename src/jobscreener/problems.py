"""Problems to show also in other languages."""

from typing import Self


class Problem(str):
    """A problem described in English, with the key and the values to translate it.

    It is a text like any other. A value can be another problem.
    """

    def __new__(cls, key: str, text: str, /, **values: object) -> Self:
        problem = super().__new__(cls, text.format(**values))
        problem.key = key
        problem.values = values
        return problem
