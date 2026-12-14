"""Record keeping for open-model validation runs. Standard library only.

A record stores WHAT was run (model, server version, date, N runs, temperature, package versions) next to
the MEASURED tokens of every run. Nothing here invents a number: values come from the runs you pass in.
"""

from __future__ import annotations

import json
import platform
import subprocess
import statistics
import urllib.error
import urllib.request
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path
from urllib.parse import urlparse


def _pkg_version(name: str) -> str | None:
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return None


def server_version(base_url: str | None, timeout: float = 3.0) -> str | None:
    """Best-effort server version. Ollama answers /api/version, vLLM answers /version.
    Returns None when the server does not say; the record then says "unknown", never a guess."""
    if not base_url:
        return None
    u = urlparse(base_url)
    if u.scheme not in ("http", "https"):   # never open file:, ftp: or other schemes with urlopen
        return None
    root = f"{u.scheme}://{u.netloc}"
    for path, key in (("/api/version", "version"), ("/version", "version")):
        try:
            with urllib.request.urlopen(root + path, timeout=timeout) as r:
                return str(json.load(r).get(key)) or None
        except (urllib.error.URLError, OSError, ValueError):
            continue
    return None


def git_state() -> dict:
    """Commit SHA and whether the working tree had uncommitted changes when the record was made."""
    def run(*args):
        try:
            return subprocess.run(["git", *args], capture_output=True, text=True, timeout=5).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            return ""
    sha = run("rev-parse", "HEAD")
    return {"git_sha": sha or "unknown", "git_dirty": bool(run("status", "--porcelain")) if sha else None}


def environment_info(cfg: dict, runs: int) -> dict:
    """``cfg`` is the dict from ``token_lab.resolve_config()``. The API key is never copied."""
    base = cfg.get("base_url")
    return {
        "date_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "provider": cfg["provider"],
        "model": cfg["model"],
        "endpoint": base or "default",
        "server_version": server_version(base) or "unknown",
        "temperature": cfg["temperature"],
        "runs": runs,
        "python": platform.python_version(),
        "os": f"{platform.system()} {platform.machine()}",
        "strands_agents": _pkg_version("strands-agents"),
        "mcp": _pkg_version("mcp"),
        "openai": _pkg_version("openai"),
        **git_state(),
    }


def summarize(rows: list[dict]) -> dict:
    """Group per-run rows by ``variant`` and report mean, min, max of MEASURED totalTokens."""
    out: dict[str, dict] = {}
    for variant in dict.fromkeys(r["variant"] for r in rows):
        sel = [r for r in rows if r["variant"] == variant]
        tot = [r["totalTokens"] for r in sel]
        out[variant] = {
            "n": len(sel),
            "mean_total_tokens": statistics.mean(tot),
            "min_total_tokens": min(tot),
            "max_total_tokens": max(tot),
            "correct": sum(1 for r in sel if r.get("correct")),
            "usage_reported": all(t > 0 for t in tot),
        }
    return out


def to_markdown(record: dict) -> str:
    env, s = record["environment"], record["summary"]
    head = (
        f"Model `{env['model']}` via {env['provider']} ({env['server_version']}), {env['date_utc']}, "
        f"N={env['runs']}, temperature={env['temperature']}"
    )
    lines = [head, "", "| Variant | N | Mean total tokens | Min | Max | Correct | Usage reported |", "|---|--:|--:|--:|--:|--:|:-:|"]
    for v, x in s.items():
        lines.append(
            f"| {v} | {x['n']} | {x['mean_total_tokens']:,.0f} | {x['min_total_tokens']:,} | "
            f"{x['max_total_tokens']:,} | {x['correct']}/{x['n']} | {'yes' if x['usage_reported'] else 'NO'} |"
        )
    return "\n".join(lines)


def round_floats(obj, digits: int = 4):
    """Round every float in a record. Long float tails look like account ids to secret scanners and
    add no information: token counts are integers, rates and ratios need four decimals at most."""
    if isinstance(obj, float):
        return round(obj, digits)
    if isinstance(obj, dict):
        return {k: round_floats(v, digits) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [round_floats(v, digits) for v in obj]
    return obj


def write_record(record: dict, directory: str | Path) -> Path:
    d = Path(directory)
    d.mkdir(parents=True, exist_ok=True)
    stamp = record["environment"]["date_utc"].replace(":", "").replace("-", "")
    safe_model = "".join(c if c.isalnum() or c in "._-" else "_" for c in record["environment"]["model"])
    tag = f"_{record['file_tag']}" if record.get("file_tag") else ""  # optional, e.g. "eval" -> ..._<model>_eval_<ts>.json
    path = d / f"{record['scenario']}_{safe_model}{tag}_{stamp}.json"
    path.write_text(json.dumps(round_floats(record), indent=2) + "\n")
    return path


class IncrementalRecord:
    """Writes the record to disk after EVERY row, so a run that is stopped or times out keeps what it measured.

    ``record["complete"]`` is False until ``finish()`` is called; a partial file is never presented as a
    finished benchmark.
    """

    def __init__(self, scenario: str, environment: dict, directory: str | Path, file_tag: str | None = None):
        self.record = {"scenario": scenario, "environment": environment, "rows": [], "summary": {}, "complete": False}
        if file_tag:
            self.record["file_tag"] = file_tag
        self.directory = directory
        self.path = self._write()

    def _write(self) -> Path:
        if self.record["rows"]:
            self.record["summary"] = summarize(self.record["rows"])
        return write_record(self.record, self.directory)

    def add(self, row: dict) -> Path:
        self.record["rows"].append(row)
        return self._write()

    def finish(self) -> Path:
        self.record["complete"] = True
        return self._write()


def cost_usd(input_tokens: int, output_tokens: int, price_in_per_mtok: float, price_out_per_mtok: float) -> float:
    """Convert MEASURED token counts to dollars for a METERED API. Prices are USD per million tokens and
    must come from the provider's pricing page; nothing is hard-coded. A local open model has no per-token
    price, so for it this number is only a what-if for the same token counts."""
    return (input_tokens * price_in_per_mtok + output_tokens * price_out_per_mtok) / 1e6
