"""Advisory execution budgets. The host owns capabilities and authorizations."""

import json
from pathlib import Path
import subprocess
import sys


def strategy(plan):
    pending = plan.get("recovery", {}).get("pending", plan["checks"])
    required = [name for name in ("review", "specialist") if name in pending]
    complex_work = "rollback" in plan["checks"] or plan["scope"] != "bounded"
    effort = "high" if complex_work else "medium"
    if plan["route"] == "direct" and (plan["changes"] or {}).get("files", 0) <= 3:
        effort = "low"
    roles = {}
    if "review" in required:
        roles["review"] = "verifiers"
    if "specialist" in required:
        roles["specialist"] = "hardest tasks" if complex_work else "how explorer"
    return {"suggestedEffort": effort, "roles": roles}


def resolve_roles(roles, catalog, parent, runtime_mode):
    """Use the shipped resolver once. Preserve its budgets, exclusions and diagnostics."""
    script = Path(__file__).resolve().parents[2] / "pstack-runtime/scripts/roles.py"
    cmd = [sys.executable, str(script), "show", "--catalog", str(catalog), "--parent", parent]
    if runtime_mode:
        cmd.extend(["--runtime-mode", runtime_mode])
    for name in roles.values():
        cmd.extend(["--role", name])
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    except subprocess.TimeoutExpired as error:
        raise ValueError("role resolution timed out") from error
    if result.returncode:
        raise ValueError(result.stderr.strip() or "role resolution failed")
    return json.loads(result.stdout)
