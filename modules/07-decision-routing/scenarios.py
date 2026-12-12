"""Labeled routing set: 24 requests, 13 small and 11 large.

Requests are written from the scenarios already in this repository (flight search from module 05,
log analysis from module 01, tool pool from module 02, retry loops from module 03, slow MCP tools
from module 04). Labels were assigned by the tutorial's author-assistant using one written rule and have
NOT been reviewed by the repository owner yet. Review them before you quote any accuracy number.

Rule: "small" = one lookup or one tool call with arguments the user already gave.
      "large" = several dependent steps, comparison across sources, or open-ended analysis.
"""

QUESTION = "Does this request need a large model?"
CRITERIA = {
    "small": "one lookup or one tool call with arguments the user already gave",
    "large": "several dependent steps, comparison across sources, or open-ended analysis",
}

# (module the scenario comes from, request text, label)
LABELED = [
    ("05", "Find the cheapest flight from JFK to LHR on 2026-09-14.", "small"),
    ("05", "What is the status of flight AV204 today?", "small"),
    ("05", "List direct flights from MEX to SFO on 2026-10-02.", "small"),
    ("05", "Compare the three cheapest JFK to LHR offers by price, layovers and baggage rules, then recommend one and explain the trade-offs.", "large"),
    ("05", "Plan a two-city trip: find flights, check which dates keep the total under 900 USD and rank the options.", "large"),
    ("01", "Fetch the application logs for payment-service for the last 2 hours.", "small"),
    ("01", "How many ERROR lines are in the stored logs pointer logs-payment-service?", "small"),
    ("01", "Read the logs of payment-service and auth-service, correlate the error bursts, and tell me the most likely root cause.", "large"),
    ("01", "Analyze 600 log events across five services, group the failures, and draft an incident report with next steps.", "large"),
    ("02", "Convert 120 EUR to USD.", "small"),
    ("02", "What time is it in Tokyo?", "small"),
    ("02", "Look up the weather in Lima tomorrow.", "small"),
    ("02", "Check the weather in three cities, compare the forecasts, and tell me where an outdoor event is safest next week.", "large"),
    ("02", "Find the right tools for refunding an order, then check the refund policy, then draft the customer reply.", "large"),
    ("03", "Check the price of hotel Alba Real for 2026-09-14.", "small"),
    ("03", "Does the search tool support filtering by max price?", "small"),
    ("03", "The search tool keeps returning 'More results may be available'. Decide whether to retry, change the query, or stop, and justify it.", "large"),
    ("03", "Review this tool-call trace of 14 steps, find where the agent started looping, and propose a guard.", "large"),
    ("04", "Start the slow report job and give me the job id.", "small"),
    ("04", "Is job 7f3a finished?", "small"),
    ("04", "Run three slow analyses in parallel, poll them, merge the partial results and summarize the differences.", "large"),
    ("04", "Design a retry and timeout policy for MCP tools that take up to 20 seconds, and explain how it changes token cost.", "large"),
    ("05", "Return the offer id for the cheapest result.", "small"),
    ("05", "Write a short cost report for today's agent runs, explain why the naive variant cost more, and suggest two fixes.", "large"),
]
