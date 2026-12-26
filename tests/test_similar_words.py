import pytest

from jobscreener.similar_words import PostingWords, WordCheck

WORDS = PostingWords(
    [
        "Cerchiamo un infermiere",
        "Cerchiamo infermieri, due infermieri",
        "INFERMIERI e corso di laurea infermieristica",
        "Firmwareentwickler in der Klinik",
        "An excellent nurse",
        "Nurses for our clinic, home care",
        "care at home",
    ]
)


def test_the_variants_that_find_other_postings():
    assert len(WORDS) == 7
    assert WORDS.check_skill(["infermiere"]) == [
        WordCheck("infermiere", 1, (("infermieri", 2), ("infermieristica", 1)))
    ]


def test_nothing_is_suggested_twice_or_without_new_postings():
    # "infermieristica" is only where "infermieri" already is.
    assert WORDS.check_skill(["infermiere", "infermieri"]) == [
        WordCheck("infermiere", 1),
        WordCheck("infermieri", 2),
    ]
    first, second = WORDS.check_skill(["infermiere", "infermiera"])
    assert first.suggestions
    assert second == WordCheck("infermiera", 0)


@pytest.mark.parametrize(
    ("word", "suggestions"),
    [
        ("Firmware", (("firmwareentwickler", 1),)),
        ("nurse", (("nurses", 1),)),
        ("excel", ()),
        ("infermire", (("infermiere", 1), ("infermieri", 2))),
        ("clinik", (("clinic", 1),)),
        ("xyzzyx", ()),
        ("C++", ()),
    ],
)
def test_suggestions(word, suggestions):
    (check,) = WORDS.check_skill([word])
    assert set(check.suggestions) == set(suggestions)


def test_phrases():
    assert WORDS.check_skill(["home care"]) == [WordCheck("home care", 1)]
    assert WORDS.check_positions(["home care"]) == [WordCheck("home care", 2)]


def test_words_without_letters_and_empty_groups():
    assert WORDS.check_skill(["++"]) == []
    assert WORDS.check_positions([]) == []
    assert PostingWords([]).check_skill(["nurse"]) == [WordCheck("nurse", 0)]
