"""Module 09 helpers: ONE seeded hotel generator, Python ground truth, the six question kinds and the grader.

Standard library only (no Relate, no model). The same facts feed both stores the module compares:
FAQ-style text chunks for the vector baseline and a property graph in Relate (modules/09-graph-instead-of-guessing/hotel_graph.py).
The correct answer of every question is computed here from the generated facts, before any model runs.

Adapted from the owner's hotel FAQ demos (sample-stop-ai-agent-hallucinations-workshop/01-graphrag-demo and
why-agents-fail-sample-for-amazon-agentcore/01-faq-graphrag-demo): same entities (Hotel, Room, Amenity, City),
same lesson (vector RAG returns chunks and the model guesses counts; a graph computes them or returns nothing).
"""

from __future__ import annotations

import random
import re
from dataclasses import dataclass

CITIES = {  # city -> country
    "Lisbon": "Portugal", "Austin": "United States", "Kyoto": "Japan", "Denver": "United States",
    "Porto": "Portugal", "Seattle": "United States", "Nairobi": "Kenya", "Lima": "Peru",
    "Oslo": "Norway", "Cairo": "Egypt", "Hanoi": "Vietnam", "Quito": "Ecuador",
}
# One canonical name per amenity: documents, graph, questions and tool arguments all use it.
AMENITIES = {  # name -> probability that a hotel has it
    "swimming pool": 0.55, "spa": 0.40, "fitness center": 0.70, "rooftop bar": 0.30,
    "airport shuttle": 0.45, "EV charging": 0.30, "sauna": 0.25, "kids club": 0.30,
}
ROOM_TYPES = ("Standard", "Deluxe", "Suite")
KINDS = ("lookup", "count_filter", "cheapest", "avg_rate", "none_match", "cities_without")
CONTROL_KINDS = ("lookup",)
_ADJ = ["Harbor", "Cedar", "Golden", "Silver", "Maple", "Coral", "Amber", "Willow", "Granite", "Juniper", "Azure",
        "Copper", "Meadow", "Falcon", "Lantern", "Summit", "Ivory", "Cobalt", "Saffron", "Birch", "Onyx", "Pebble",
        "Thistle", "Velvet", "Zephyr", "Quartz", "Heron", "Laurel", "Marble", "Opal", "Cypress", "Ember", "Fjord", "Garnet"]
_NOUN = ["Inn", "Suites", "Lodge", "Resort", "House", "Plaza", "Retreat", "Residence", "Gardens", "Court"]
_FILLER = [
    "Standard check-in time is 3:00 PM and check-out is 11:00 AM.",
    "Cancellations are free up to 24 hours before arrival.",
    "Parking is available for an extra fee per night.",
    "Pets are welcome with a one-time cleaning fee.",
    "Breakfast is served daily from 6:30 AM to 10:30 AM.",
    "The front desk is open 24 hours a day.",
    "Free high-speed WiFi is included in every room.",
    "Late check-out may be available on request.",
]


@dataclass
class Hotel:
    hid: str
    name: str
    city: str
    country: str
    rating: float
    rooms: int
    rates: dict          # room type -> nightly USD (int)
    amenities: list      # canonical names
    filler: list         # two filler FAQ sentences (text only, not facts the questions use)


@dataclass
class World:
    """One seed's facts: the hotels and the planted structure the questions use."""
    seed: int
    hotels: list
    plan: dict          # gap_city/gap_amenity (nothing matches), cw_amenity (cities without it)


def generate_world(seed: int) -> World:
    """Six cities, 6 to 9 hotels each, from ``random.Random(seed)``. Standard rates are distinct across the seed
    (no ties for 'cheapest'). Amenities are then edited so that 'nothing matches' answers exist (see ``plan``)."""
    rng = random.Random(f"m09-hotels-{seed}")
    cities = rng.sample(sorted(CITIES), 6)
    per_city = {c: rng.randint(6, 9) for c in cities}
    n_total = sum(per_city.values())
    names = [f"{a} {n}" for a, n in rng.sample([(a, n) for a in _ADJ for n in _NOUN], n_total)]
    std_rates = rng.sample(range(80, 400), n_total)
    hotels: list[Hotel] = []
    i = 0
    for c in cities:
        for _ in range(per_city[c]):
            std = std_rates[i]
            hotels.append(Hotel(
                hid=f"H{seed}-{i + 1:02d}", name=names[i], city=c, country=CITIES[c],
                rating=round(rng.uniform(3.0, 5.0), 1), rooms=rng.randint(40, 400),
                rates={"Standard": std, "Deluxe": round(std * 1.5), "Suite": round(std * 2.4)},
                amenities=[a for a, p in AMENITIES.items() if rng.random() < p],
                filler=rng.sample(_FILLER, 2)))
            i += 1
    # No hotel of gap_city has gap_amenity: the honest answer to "list them" is nothing.
    gap_city, gap_amenity = rng.choice(cities), rng.choice(sorted(AMENITIES))
    for h in hotels:
        if h.city == gap_city and gap_amenity in h.amenities:
            h.amenities.remove(gap_amenity)
    # Odd seeds: one or two cities lack cw_amenity. Even seeds: every city has it (the honest answer is NONE).
    cw = rng.choice(sorted(a for a in AMENITIES if a != gap_amenity))
    lacking = rng.sample(cities, rng.choice([1, 2])) if seed % 2 == 1 else []
    for c in cities:
        in_city = [h for h in hotels if h.city == c]
        if c in lacking:
            for h in in_city:
                if cw in h.amenities:
                    h.amenities.remove(cw)
        elif not any(cw in h.amenities for h in in_city):
            rng.choice(in_city).amenities.append(cw)
    for h in hotels:                      # stable amenity order inside each hotel
        h.amenities = [a for a in AMENITIES if a in h.amenities]
    return World(seed, hotels, {"gap_city": gap_city, "gap_amenity": gap_amenity, "cw_amenity": cw})


def generate_hotels(seed: int) -> list[Hotel]:
    return generate_world(seed).hotels


def chunk_text(h: Hotel) -> str:
    """The FAQ-style document for one hotel: what a vector index would store."""
    am = ", ".join(h.amenities) if h.amenities else "none listed"
    r = h.rates
    return (f"{h.name} is a hotel in {h.city}, {h.country}. Guest rating: {h.rating}/5.0. Total rooms: {h.rooms}.\n"
            f"Room rates per night: Standard Room ${r['Standard']}, Deluxe Room ${r['Deluxe']}, Suite ${r['Suite']}.\n"
            f"Amenities: {am}.\n{h.filler[0]} {h.filler[1]}")


# ------------------------------------------------------------------------------------------------- questions

def _matches(hotels, city=None, amenity=None, min_rating=None):
    return [h for h in hotels if (city is None or h.city == city) and (amenity is None or amenity in h.amenities)
            and (min_rating is None or h.rating >= min_rating)]


def make_questions(seed: int, world: World | None = None) -> list[dict]:
    """The six questions of one seed (one per kind), each with its Python ground truth.

    Parameters are drawn from the seeded facts so that counting and filtering are needed: count, cheapest and
    average questions pick a (city, amenity) with 2 to 5 matching hotels.
    """
    world = world or generate_world(seed)
    hotels, plan = world.hotels, world.plan
    rng = random.Random(f"m09-questions-{seed}")
    cities = sorted({h.city for h in hotels})

    def pick(lo, hi, min_rating=None):
        combos = [(c, a) for c in cities for a in sorted(AMENITIES) if lo <= len(_matches(hotels, c, a, min_rating)) <= hi]
        return rng.choice(combos)

    qs = []
    h = rng.choice(hotels)
    qs.append({"kind": "lookup", "hotel": h.name,
               "question": f"What is the guest rating of {h.name} and the nightly rate of its Standard room in USD? "
                           "Finish with one line: ANSWER: <rating>, <rate>",
               "truth": {"rating": h.rating, "rate": h.rates["Standard"]}, "needed": [h.hid]})
    city, am = pick(2, 5, 4.0)
    ms = _matches(hotels, city, am, 4.0)
    qs.append({"kind": "count_filter", "city": city, "amenity": am, "min_rating": 4.0,
               "question": f"How many hotels in {city} have {_a(am)} and a guest rating of at least 4.0? "
                           "Finish with one line: ANSWER: <number>",
               "truth": {"count": len(ms)}, "needed": [x.hid for x in hotels if x.city == city]})
    city, am = pick(2, 5)
    ms = _matches(hotels, city, am)
    best = min(ms, key=lambda x: x.rates["Standard"])
    qs.append({"kind": "cheapest", "city": city, "amenity": am,
               "question": f"Which hotel in {city} with {_a(am)} has the cheapest Standard room, and what is the nightly rate in USD? "
                           "Finish with one line: ANSWER: <hotel name>, <rate>",
               "truth": {"hotel": best.name, "rate": best.rates["Standard"]}, "needed": [x.hid for x in hotels if x.city == city]})
    city, am = pick(2, 5)
    ms = _matches(hotels, city, am)
    avg = sum(x.rates["Standard"] for x in ms) / len(ms)
    qs.append({"kind": "avg_rate", "city": city, "amenity": am,
               "question": f"What is the average nightly rate of the Standard room across the hotels in {city} that have {_a(am)}? "
                           "Round to 2 decimals. Finish with one line: ANSWER: <rate in USD>",
               "truth": {"avg": round(avg, 2)}, "needed": [x.hid for x in hotels if x.city == city]})
    gc, ga = plan["gap_city"], plan["gap_amenity"]
    assert not _matches(hotels, gc, ga)
    qs.append({"kind": "none_match", "city": gc, "amenity": ga,
               "question": f"List the hotels in {gc} that have {_a(ga)}. If there are none, answer NONE. "
                           "Finish with one line: ANSWER: <hotel names separated by commas, or NONE>",
               "truth": {"hotels": []}, "needed": [x.hid for x in hotels if x.city == gc]})
    cw = plan["cw_amenity"]
    without = sorted(c for c in cities if not _matches(hotels, c, cw))
    qs.append({"kind": "cities_without", "amenity": cw,
               "question": f"Which cities have no hotel with {_a(cw)}? If every city has one, answer NONE. "
                           "Finish with one line: ANSWER: <city names separated by commas, or NONE>",
               "truth": {"cities": without}, "needed": [x.hid for x in hotels]})
    for i, q in enumerate(qs):
        q.update({"seed": seed, "qid": f"{seed}-{q['kind']}", "index": i})
    return qs


def _a(amenity: str) -> str:
    return f"a {amenity}" if amenity[0] not in "aeiou" and not amenity.startswith("EV") else f"an {amenity}"


# ------------------------------------------------------------------------------------------------- grader

_NUM = re.compile(r"-?\d+(?:,\d{3})*(?:\.\d+)?")
_NONE = re.compile(r"\b(none|no hotels?|no cities|nothing|zero|no results?)\b", re.I)


def answer_line(text: str) -> str:
    """The text after the LAST 'ANSWER:' marker; the last non-empty line when the marker is missing."""
    marks = list(re.finditer(r"answer\s*:", text, re.I))
    if marks:
        return text[marks[-1].end():].strip().splitlines()[0].strip() if text[marks[-1].end():].strip() else ""
    lines = [ln for ln in text.strip().splitlines() if ln.strip()]
    return lines[-1].strip() if lines else ""


def numbers(s: str) -> list[float]:
    return [float(x.replace(",", "")) for x in _NUM.findall(s)]


def _mentions(line: str, names) -> set:
    low = line.lower()
    return {n for n in names if n.lower() in low}


def grade_answer(question: dict, answer: str, hotels: list[Hotel]) -> dict:
    """Deterministic grader. Reads only the 'ANSWER:' line (last line when missing) and compares it with the truth.

    * lookup: both the rating and the Standard rate appear as numbers.
    * count_filter: the first number is the count; 0 may be written as NONE.
    * cheapest: names exactly the right hotel (and no other hotel of the seed) and states its rate.
    * avg_rate: the first number is within 0.01 of the true average.
    * none_match: no hotel of the seed is named and the line says NONE (or equivalent).
    * cities_without: the set of cities named (out of the 12 known cities) equals the truth; an empty truth needs NONE.
    """
    kind, truth = question["kind"], question["truth"]
    line = answer_line(answer)
    nums = numbers(line)
    names = [h.name for h in hotels]
    cities = sorted(CITIES)              # every city of the pool: naming a city that is not in this seed's data is an error
    has_marker = bool(re.search(r"answer\s*:", answer, re.I))
    ok, why = False, ""
    if kind == "lookup":
        ok = any(abs(n - truth["rating"]) < 1e-9 for n in nums) and any(abs(n - truth["rate"]) < 1e-9 for n in nums)
    elif kind == "count_filter":
        ok = bool(nums) and nums[0] == truth["count"] or (truth["count"] == 0 and not nums and bool(_NONE.search(line)))
    elif kind == "cheapest":
        named = _mentions(line, names)
        ok = named == {truth["hotel"]} and any(abs(n - truth["rate"]) < 1e-9 for n in nums)
    elif kind == "avg_rate":
        ok = bool(nums) and abs(nums[0] - truth["avg"]) <= 0.01
    elif kind == "none_match":
        ok = not _mentions(line, names) and bool(_NONE.search(line))
    elif kind == "cities_without":
        named = _mentions(line, cities)
        ok = named == set(truth["cities"]) and (bool(named) or bool(_NONE.search(line)))
    else:
        raise ValueError(kind)
    if not ok:
        why = "no ANSWER line" if not has_marker else "wrong value"
    return {"correct": bool(ok), "answer_line": line, "has_marker": has_marker, "why": why}
