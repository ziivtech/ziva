"""Which agent may use which tool. Anything not listed here is denied."""

AGENT_TOOLS: dict[str, frozenset[str]] = {
    "nyansa": frozenset({"web_search"}),
}


def is_allowed(agent: str, tool: str) -> bool:
    return tool in AGENT_TOOLS.get(agent, frozenset())
