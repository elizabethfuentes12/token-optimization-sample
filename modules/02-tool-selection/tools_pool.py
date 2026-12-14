"""A pool of 33 overlapping travel tools (names and descriptions only) plus test questions.

The tool names and descriptions are taken from the ``EXTRA_TOOL_DESCRIPTIONS`` table in
elizabethfuentes12/why-agents-fail-sample-for-amazon-agentcore (02-semantic-tools-demo/semantic_tools.py),
MIT-0. They overlap on purpose (flight status vs flight details, convert currency vs exchange rate),
so a selector has to separate near neighbours.
"""

from token_lab import tool_spec

EXTRA_TOOL_DESCRIPTIONS = {
    # hotels (overlap with the 3 real Neo4j hotel tools)
    "search_hotels_by_rating": "Search hotels filtered by minimum guest rating.",
    "search_hotels_by_budget": "Search hotels within a nightly budget range.",
    "get_hotel_reviews": "Read guest reviews and written feedback for a hotel.",
    "check_hotel_availability": "Check whether a hotel has rooms free on a date.",
    "compare_hotel_prices": "Compare nightly prices across hotels in a city.",
    "get_hotel_contact": "Get a hotel's phone number and email address.",
    "get_hotel_policies": "Get a hotel's check-in, cancellation and pet policies.",
    "cancel_booking": "Cancel an existing hotel reservation by its booking id.",
    "modify_booking": "Change the dates or guest count of an existing reservation.",
    # flights
    "search_flights": "Search available flights between two cities.",
    "get_flight_prices": "Compare flight ticket prices between cities.",
    "get_flight_status": "Check whether a specific flight (by flight number) is on time, delayed or cancelled.",
    "get_flight_details": "Aircraft type, duration and route of a flight. Not its status.",
    "check_flight_availability": "How many seats are still for sale on a flight.",
    "book_flight": "Book a flight ticket for a passenger.",
    "cancel_flight": "Cancel a booked flight ticket.",
    "get_baggage_allowance": "Baggage allowance and fees for a flight/airline.",
    # ground transport
    "search_car_rentals": "Search rental cars available in a city.",
    "book_car_rental": "Book a rental car for given dates.",
    "get_public_transport": "Public transport options and routes in a city.",
    "estimate_taxi_fare": "Estimate a taxi fare between two points in a city.",
    # money
    "convert_currency": "Convert a specific amount of money into another currency (e.g. 200 USD to EUR). Use when the user gives an amount.",
    "get_exchange_rate": "Get only the current exchange rate between two currencies. Use when no amount is given.",
    "estimate_trip_budget": "Estimate a total trip budget from its components.",
    # docs & info
    "get_visa_requirements": "Whether a traveler needs a visa or passport to enter a destination country.",
    "get_travel_advisory": "Government safety travel advisory for a country.",
    "get_vaccination_requirements": "Vaccinations required to enter a country. Not visas.",
    "get_timezone": "Current local time and timezone for a city.",
    "get_points_of_interest": "Tourist attractions and sights in a city.",
    "get_restaurant_recommendations": "Restaurant recommendations in a city.",
    "translate_phrase": "Translate a short phrase into another language.",
    "get_emergency_numbers": "Local emergency phone numbers for a country.",
    "get_tipping_customs": "Tipping customs and etiquette for a country.",
}

SPECS = [tool_spec(name, desc) for name, desc in EXTRA_TOOL_DESCRIPTIONS.items()]

# (question, the tool that should be chosen). Written for this tutorial.
QUESTIONS = [
    ("Is flight AV204 delayed or on time today?", "get_flight_status"),
    ("How much is 200 USD in euros?", "convert_currency"),
    ("Do I need a visa to enter Japan with a Peruvian passport?", "get_visa_requirements"),
    ("Cancel my hotel reservation, the booking id is H-4471", "cancel_booking"),
    ("What do hotels in Lisbon cost per night, compare them", "compare_hotel_prices"),
    ("Which vaccines do I need before traveling to Kenya?", "get_vaccination_requirements"),
    ("What is the local time in Tokyo right now?", "get_timezone"),
    ("How many bags can I check on this airline?", "get_baggage_allowance"),
    ("What is the emergency number in Italy?", "get_emergency_numbers"),
    ("Recommend somewhere to eat in Mexico City", "get_restaurant_recommendations"),
]


# HELD-OUT questions: written AFTER the tool descriptions above were fixed, and never used to tune them, the
# selector, top_k or the hook. Paraphrases on purpose ("shots" for vaccines, "dogs" for pets). Report their
# recall separately from QUESTIONS. Do not edit a description because one of these failed: that would turn them
# into training questions and the held-out number would mean nothing.
HELD_OUT_QUESTIONS = [
    ("Is there a rental car I can pick up in Denver for the weekend?", "search_car_rentals"),
    ("How many yen is 50 pounds?", "convert_currency"),
    ("What shots do I need for a trip to Brazil?", "get_vaccination_requirements"),
    ("What is the phone number of Hotel Aurora in Porto?", "get_hotel_contact"),
    ("Does my hotel allow dogs?", "get_hotel_policies"),
    ("What is the USD to CAD rate right now?", "get_exchange_rate"),
    ("How many seats are left on flight LA800?", "check_flight_availability"),
    ("What type of plane flies flight IB6500 and how long does it take?", "get_flight_details"),
    ("Should I tip the waiter in Germany?", "get_tipping_customs"),
]
