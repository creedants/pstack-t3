"""Check both tracked layers. New paths are included in the planner's scope."""

def check_diff(git, head):
    issues = []
    for layer, flags in (("staged", ("--cached", head)), ("unstaged", ())):
        try:
            git("diff", "--no-ext-diff", "--no-textconv", "--check", *flags, "--")
        except ValueError as error:
            issues.append(f"{layer} diff check failed. Inspect git diff --check for that layer. {error}")
    if git("rev-parse", "--verify", "HEAD").decode("ascii").strip() != head:
        issues.append("head moved during diff checks")
    return issues
