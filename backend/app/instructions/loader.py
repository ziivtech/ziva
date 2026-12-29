"""Read an agent's instruction file, check it, and fingerprint the exact text.

Files are read on every run, so an edit takes effect on the next run. The recorded version
is the file's `version` plus a fingerprint of the text the model actually received, so an
edit made without raising the version still shows up in the activity log.
"""

import hashlib
from dataclasses import dataclass
from pathlib import Path

# The agents that may run. OTOMFO (developer) and HWEMUDUA (tester) join in a later milestone.
ACTIVE_AGENTS = ("ziva", "nyansa", "ananse", "sika", "dawuro", "okyeame")
RULES_FILE = "_rules.md"
MAX_FILE_CHARS = 20_000
FINGERPRINT_CHARS = 12
REQUIRED_FIELDS = ("name", "version", "title")


class InstructionsError(Exception):
    """An instruction file is missing or broken, so the agent must not run."""


@dataclass(frozen=True)
class InstructionFile:
    name: str
    version: int
    title: str
    body: str


@dataclass(frozen=True)
class AgentInstructions:
    agent: str
    title: str
    text: str
    version: str


def load_agent(agents_dir: Path, agent: str) -> AgentInstructions:
    """The shared rules followed by the agent's own instructions, ready to send to the model."""
    if agent not in ACTIVE_AGENTS:
        raise InstructionsError(f"{agent!r} is not an active agent.")
    rules = read_file(agents_dir / RULES_FILE, expected_name="rules")
    own = read_file(agents_dir / f"{agent}.md", expected_name=agent)
    text = f"{rules.body}\n\n{own.body}"
    fingerprint = hashlib.sha256(text.encode()).hexdigest()[:FINGERPRINT_CHARS]
    return AgentInstructions(
        agent=agent,
        title=own.title,
        text=text,
        version=f"{own.version}+rules{rules.version}@{fingerprint}",
    )


def read_file(path: Path, *, expected_name: str) -> InstructionFile:
    try:
        content = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise InstructionsError(f"{path.name} is missing.") from None
    except (OSError, UnicodeDecodeError) as error:
        raise InstructionsError(f"{path.name} cannot be read: {error}") from None
    if len(content) > MAX_FILE_CHARS:
        raise InstructionsError(f"{path.name} is longer than {MAX_FILE_CHARS} characters.")
    fields, body = _split_header(content, path.name)
    return _checked(fields, body, path.name, expected_name)


def _split_header(content: str, file_name: str) -> tuple[dict[str, str], str]:
    lines = content.replace("\r\n", "\n").split("\n")
    if not lines or lines[0].strip() != "---":
        raise InstructionsError(f"{file_name} must start with a --- header.")
    try:
        end = next(i for i, line in enumerate(lines[1:], start=1) if line.strip() == "---")
    except StopIteration:
        raise InstructionsError(f"{file_name} has no closing --- after its header.") from None
    fields: dict[str, str] = {}
    for line in lines[1:end]:
        key, separator, value = line.partition(":")
        if not separator:
            raise InstructionsError(f"{file_name}: header line {line!r} is not 'key: value'.")
        fields[key.strip()] = value.strip()
    return fields, "\n".join(lines[end + 1 :]).strip()


def _checked(fields: dict[str, str], body: str, file_name: str, expected: str) -> InstructionFile:
    missing = [field for field in REQUIRED_FIELDS if not fields.get(field)]
    if missing:
        raise InstructionsError(f"{file_name} header is missing: {', '.join(missing)}.")
    if fields["name"] != expected:
        raise InstructionsError(
            f"{file_name} says its name is {fields['name']!r}, not {expected!r}."
        )
    if not fields["version"].isdigit() or int(fields["version"]) < 1:
        raise InstructionsError(f"{file_name} version must be a whole number from 1 up.")
    if not body:
        raise InstructionsError(f"{file_name} has no instructions below its header.")
    return InstructionFile(
        name=fields["name"], version=int(fields["version"]), title=fields["title"], body=body
    )
