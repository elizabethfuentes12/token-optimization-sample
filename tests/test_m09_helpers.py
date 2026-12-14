"""Module 09 data generator, ground truth and grader (stdlib only, no model, no Relate)."""

import json
from pathlib import Path

import pytest

from token_lab import m09_helpers as M

ROOT = Path(__file__).resolve().parent.parent


def test_generator_is_seeded_and_has_the_shape_the_questions_need():
    a, b = M.generate_world(5), M.generate_world(5)
    assert [h.__dict__ for h in a.hotels] == [h.__dict__ for h in b.hotels]
    assert M.generate_world(6).hotels[0].name != a.hotels[0].name or M.generate_world(6).plan != a.plan
    cities = {h.city for h in a.hotels}
    assert len(cities) == 6 and 36 <= len(a.hotels) <= 54
    std = [h.rates["Standard"] for h in a.hotels]
    assert len(set(std)) == len(std)                                  # no ties for "cheapest"
    assert len({h.name for h in a.hotels}) == len(a.hotels)
    names = [h.name.lower() for h in a.hotels]
    assert not any(x != y and x in y for x in names for y in names)   # no name contains another (grader substring match)


@pytest.mark.parametrize("seed", list(range(1, 13)) + [9001, 9002, 9003] + list(range(100, 160)))
def test_every_seed_gives_six_questions_with_the_planned_truth(seed):
    w = M.generate_world(seed)
    qs = M.make_questions(seed, w)
    assert [q["kind"] for q in qs] == list(M.KINDS)
    by = {q["kind"]: q for q in qs}
    c = by["count_filter"]
    assert 2 <= c["truth"]["count"] <= 5
    assert c["truth"]["count"] == sum(1 for h in w.hotels if h.city == c["city"] and c["amenity"] in h.amenities and h.rating >= 4.0)
    assert by["none_match"]["truth"]["hotels"] == [] and not any(
        h.city == by["none_match"]["city"] and by["none_match"]["amenity"] in h.amenities for h in w.hotels)
    cw = by["cities_without"]
    assert (cw["truth"]["cities"] == []) == (seed % 2 == 0)           # odd seeds have gaps, even seeds answer NONE
    assert M.chunk_text(w.hotels[0]).startswith(w.hotels[0].name)


def _q(seed, kind):
    w = M.generate_world(seed)
    return next(q for q in M.make_questions(seed, w) if q["kind"] == kind), w


def test_grader_count_and_the_ANSWER_line():
    q, w = _q(1, "count_filter")                    # truth 3
    assert q["truth"]["count"] == 3
    assert M.grade_answer(q, "I found them.\nANSWER: 3", w.hotels)["correct"]
    assert not M.grade_answer(q, "ANSWER: 4", w.hotels)["correct"]
    assert M.grade_answer(q, "There are 3 hotels.", w.hotels)["correct"]   # no marker: the last line is graded, and flagged
    assert M.grade_answer(q, "There are 3 hotels.", w.hotels)["has_marker"] is False
    g = M.grade_answer(q, "ANSWER: 5", w.hotels)
    assert not g["correct"] and g["why"] == "wrong value"
    assert M.grade_answer(q, "Probably around three", w.hotels)["why"] == "no ANSWER line"


def test_grader_cheapest_needs_the_hotel_and_the_rate_and_no_other_hotel():
    q, w = _q(1, "cheapest")                        # Willow Court, 99
    t = q["truth"]
    assert M.grade_answer(q, f"ANSWER: {t['hotel']}, {t['rate']}", w.hotels)["correct"]
    assert M.grade_answer(q, f"ANSWER: {t['hotel'].upper()}, ${t['rate']}", w.hotels)["correct"]
    assert not M.grade_answer(q, f"ANSWER: {t['hotel']}, {t['rate'] + 1}", w.hotels)["correct"]
    other = next(h.name for h in w.hotels if h.name != t["hotel"])
    assert not M.grade_answer(q, f"ANSWER: {t['hotel']} and {other}, {t['rate']}", w.hotels)["correct"]


def test_grader_avg_tolerance_is_one_cent():
    q, w = _q(1, "avg_rate")                        # 229.0
    assert M.grade_answer(q, "ANSWER: 229.00", w.hotels)["correct"]
    assert M.grade_answer(q, "ANSWER: $229", w.hotels)["correct"]
    assert not M.grade_answer(q, "ANSWER: 230", w.hotels)["correct"]


def test_grader_empty_answers_need_NONE_and_reject_invented_hotels():
    q, w = _q(1, "none_match")
    assert M.grade_answer(q, "ANSWER: NONE", w.hotels)["correct"]
    assert M.grade_answer(q, "ANSWER: No hotels match.", w.hotels)["correct"]
    assert not M.grade_answer(q, f"ANSWER: {w.hotels[0].name}", w.hotels)["correct"]
    assert not M.grade_answer(q, "ANSWER:", w.hotels)["correct"]
    q2, w2 = _q(2, "cities_without")                # even seed: every city has the amenity, truth NONE
    assert q2["truth"]["cities"] == []
    assert M.grade_answer(q2, "ANSWER: NONE", w2.hotels)["correct"]
    assert not M.grade_answer(q2, "ANSWER: Oslo", w2.hotels)["correct"]
    q3, w3 = _q(1, "cities_without")                # truth Austin, Lima
    assert M.grade_answer(q3, "ANSWER: Lima, Austin", w3.hotels)["correct"]
    assert not M.grade_answer(q3, "ANSWER: Austin", w3.hotels)["correct"]
    assert not M.grade_answer(q3, "ANSWER: Austin, Lima, Oslo", w3.hotels)["correct"]


def test_grader_lookup_needs_both_numbers():
    q, w = _q(1, "lookup")                          # 3.3 and 175
    assert M.grade_answer(q, "ANSWER: 3.3, 175", w.hotels)["correct"]
    assert not M.grade_answer(q, "ANSWER: 3.3, 176", w.hotels)["correct"]


def test_answer_line_takes_the_last_marker():
    assert M.answer_line("ANSWER: 1\nthinking...\nANSWER: 2") == "2"
    assert M.answer_line("no marker\nlast line") == "last line"
    assert M.answer_line("") == ""
