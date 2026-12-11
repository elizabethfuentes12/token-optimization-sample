"""Synthetic support traffic for the semantic cache exercise.

Each tuple is (incoming question, intent label). Paraphrases of one intent should hit the cache; questions of
different intents should not. The data is invented for the tutorial, so measured hit rates describe this
dataset, not your production traffic.
"""

FAQ_ANSWERS = {
    "refund": "Refunds are issued within 24 hours of cancellation.",
    "baggage": "One carry-on and one checked bag are included.",
    "checkin": "Online check-in opens 24 hours before departure.",
    "password": "Use the reset link on the sign-in page.",
    "invoice": "Invoices are available under Account, then Billing.",
}

TRAFFIC = [
    ("What is the refund policy for cancelled flights?", "refund"),
    ("How do I get a refund after cancelling my flight", "refund"),
    ("whats your refund policy for a cancelled flight", "refund"),
    ("How many bags can I bring on the plane?", "baggage"),
    ("What is the baggage allowance for my flight", "baggage"),
    ("how many bags are included in my ticket", "baggage"),
    ("When does online check-in open?", "checkin"),
    ("what time does online check in open before departure", "checkin"),
    ("How do I reset my password?", "password"),
    ("I forgot my password, how can I reset it", "password"),
    ("Where can I download my invoice?", "invoice"),
    ("where do I find my invoices in the billing section", "invoice"),
    ("What is the refund policy for cancelled flights?", "refund"),
    ("Can I check in online yet?", "checkin"),
    ("Can I get a refund if I cancel my hotel?", "refund_hotel"),
]
