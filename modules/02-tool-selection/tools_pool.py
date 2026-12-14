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


# ---------------------------------------------------------------------------------------------------------
# HELD-OUT questions. FROZEN: the tool descriptions above were fixed before any of these were written, and
# neither the descriptions, the selector, top_k, the fallback threshold nor the hook was tuned on them.
# Do NOT edit a question, an expected tool or a description after seeing a result: that turns the question into
# a training question and the held-out number stops meaning anything (tests/test_m02_hook.py pins a hash).
#
# ``expected`` is one tool name, or a tuple of acceptable tools (multi-intent and ambiguous questions). A request
# is correct when the FIRST tool the agent called is one of the acceptable tools.
#
# HELD_OUT_V1 are the first 9 questions; they were run once in an earlier record (module02_..._20261213T231410Z)
# before the set was extended, so their results had been seen (descriptions were not changed afterwards).
# HELD_OUT_NEW were written afterwards and before any run of the extended evaluation.
# ---------------------------------------------------------------------------------------------------------
HELD_OUT_V1 = [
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

HELD_OUT_NEW = [
    # paraphrases: the question avoids the words of the tool name and description
    ("Are there any places to stay in Barcelona that guests rate 4.5 or better?", "search_hotels_by_rating"),
    ("I can spend at most 90 euros a night, where can I sleep in Prague?", "search_hotels_by_budget"),
    ("What do guests say about the Hotel Miramar?", "get_hotel_reviews"),
    ("Does the Grand Plaza still have a room on March 3rd?", "check_hotel_availability"),
    ("I need to move my reservation H-2210 two days later", "modify_booking"),
    ("Find me a plane from Lima to Madrid next Friday", "search_flights"),
    ("Which is the cheapest airline for Bogota to Miami?", "get_flight_prices"),
    ("Please buy a ticket for Maria Lopez on flight IB6500 tomorrow", "book_flight"),
    ("I can't travel anymore, drop my ticket for booking AB12CD", "cancel_flight"),
    ("Reserve a compact car in Rome from June 5 to June 9", "book_car_rental"),
    ("How do I get around Berlin without a car, is there a metro?", "get_public_transport"),
    ("About how much would a cab from the airport to downtown Chicago cost?", "estimate_taxi_fare"),
    ("Is it safe to visit Egypt right now according to the government?", "get_travel_advisory"),
    ("What should I see in Kyoto in two days?", "get_points_of_interest"),
    ("How do I say 'where is the bathroom' in Italian?", "translate_phrase"),
    ("Add up flights 800, hotel 600 and food 300 and tell me what the whole trip should cost", "estimate_trip_budget"),
    # wording far from the description (a hashing embedder shares few characters with it)
    ("Will my passport be enough to get into Thailand or do I need paperwork first?", "get_visa_requirements"),
    ("Who do I call if something goes wrong in Spain?", "get_emergency_numbers"),
    ("Is my flight AA100 on schedule?", "get_flight_status"),
    ("Can I bring a stroller and two suitcases on LATAM without paying extra?", "get_baggage_allowance"),
    ("What time can I check in at Hotel Aurora and what happens if I cancel?", "get_hotel_policies"),
    ("Is 25 percent too much to leave as a gratuity in Canada?", "get_tipping_customs"),
    ("What is the euro worth in Japanese yen at the moment?", "get_exchange_rate"),
    ("What aircraft is used on the Madrid to Lima route?", "get_flight_details"),
    # multi-intent: either tool is an acceptable first call
    ("Convert 300 dollars to pesos and tell me the current time in Mexico City", ("convert_currency", "get_timezone")),
    ("Do I need a visa for Brazil and which vaccines are required?", ("get_visa_requirements", "get_vaccination_requirements")),
    ("Find hotels in Rome under 120 euros and rent a car there", ("search_hotels_by_budget", "search_car_rentals")),
    ("Check if flight UA90 is delayed and tell me how many seats remain on it", ("get_flight_status", "check_flight_availability")),
    ("Cancel my reservation H-9001 and also cancel the flight ticket AB12CD", ("cancel_booking", "cancel_flight")),
    # ambiguous: more than one tool is a reasonable first call
    ("Where can I get the best price for a hotel in Paris?", ("compare_hotel_prices", "search_hotels_by_budget")),
    ("I'm worried about going to Kenya", ("get_travel_advisory", "get_vaccination_requirements")),
    ("Is Lisbon a good place for dinner and what is open late?", ("get_restaurant_recommendations", "get_points_of_interest")),
]

HELD_OUT_QUESTIONS = HELD_OUT_V1 + HELD_OUT_NEW
