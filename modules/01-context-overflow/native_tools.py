"""Tools for the NATIVE and SELECTIVE variants of module 01 (ported from stop-wasting-tokens-sample-for-aws).

  tools.py (manual pattern)   each tool calls agent.state.set()/get() by hand and passes a pointer around.
  native_tools.py (here)      ordinary functions. They know nothing about pointers or agent.state.
                              - fetch_application_logs: returns the full data. With Strands' ContextOffloader
                                plugin (deprecated) or its replacement, context_manager with Offload.truncate,
                                an oversized result is stored and the model sees a preview plus a reference.
                              - count_errors_by_service: SELECTIVE tool. Python counts, the model receives a
                                summary of a few lines. The data never needs to enter the context at all.

Both use the same seeded generator as every other variant (token_lab.m01_helpers), so the numbers are
comparable and the ground truth is known.
"""

import json

from strands import tool

from token_lab.m01_helpers import active_seed, generate_log_events


@tool
def fetch_application_logs(app_name: str, hours: int = 24, include_trace: bool = True) -> str:
    """Fetch application logs from the monitoring system as JSON.

    Returns the full log dataset. This tool does NOT manage context: it returns its data.

    Args:
        app_name: Application name to fetch logs for
        hours: Number of hours of logs to fetch (default 24)
        include_trace: Include full stack traces on ERROR events (default True)
    """
    return json.dumps(generate_log_events(app_name, hours, include_trace, seed=active_seed()))


@tool
def count_errors_by_service(app_name: str, hours: int = 24) -> str:
    """Count ERROR-level events grouped by service for an application.

    The count is computed in Python and only a small summary is returned.

    Args:
        app_name: Application name to analyze
        hours: Number of hours of logs to analyze (default 24)
    """
    logs = generate_log_events(app_name, hours, include_trace=True, seed=active_seed())
    errors = [e for e in logs if e["level"] == "ERROR"]
    by_service: dict[str, int] = {}
    for e in errors:
        by_service[e["service"]] = by_service.get(e["service"], 0) + 1
    return json.dumps({
        "app_name": app_name,
        "total_events": len(logs),
        "total_errors": len(errors),
        "error_rate_pct": round(len(errors) / len(logs) * 100, 2),
        "errors_by_service": by_service,
    }, indent=2)
