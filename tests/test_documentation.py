"""The documents agree with each other and with the programs they describe.

Every link and every section it names exists, the options shown are ones
the programs have, the site carries every guide, and the front page stays
a front page. `hardware/case` checks its own guides against its model.
"""

from __future__ import annotations

import ast
import importlib
import io
import re
import subprocess
import tokenize
from pathlib import Path

import pytest

REPO = Path(__file__).parent.parent
README_MAX_LINES = 200
# The planning documents and the agents' skills are not the project's
# documentation: archived plans name files as they were at the time.
NOT_DOCUMENTATION = ("openspec/", ".agents/", ".claude/")

_LINK = re.compile(r"\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
_FENCE = re.compile(r"^\s*(```|~~~)")


def _files(*patterns: str) -> list[str]:
    """Files of the checkout, new ones included, ignored ones not."""
    listed = subprocess.run(
        ["git", "ls-files", "-co", "--exclude-standard", "--", *patterns],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.splitlines()
    return [name for name in listed if (REPO / name).is_file()]


DOCUMENTS = [f for f in _files("*.md") if not f.startswith(NOT_DOCUMENTATION)]


def _split(text: str) -> tuple[list[str], list[str]]:
    """The document's lines of prose, and its lines of code."""
    prose, code, fenced = [], [], False
    for line in text.splitlines():
        if _FENCE.match(line):
            fenced = not fenced
        elif fenced or line.startswith("    "):
            code.append(line.strip())
        else:
            prose.append(line)
    return prose, code


def _headings(text: str) -> list[str]:
    found = [re.match(r"#{1,6} (.+)", line) for line in _split(text)[0]]
    return [m.group(1).replace("`", "").strip() for m in found if m]


def _anchors(text: str) -> set[str]:
    """The sections a link can name, both on GitHub and on the site.

    The two make an anchor from a heading a little differently (GitHub
    keeps doubled hyphens and accents), so only one they agree on counts.
    """
    both = set()
    for heading in _headings(text):
        heading = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading).lower()
        github = re.sub(r"[^\w\- ]", "", heading).replace(" ", "-")
        ascii_only = heading.encode("ascii", "ignore").decode()
        site = re.sub(r"[-\s]+", "-", re.sub(r"[^\w\s-]", "", ascii_only).strip())
        if github == site:
            both.add(github)
    return both


def broken_links(document: str, text: str) -> list[str]:
    broken = []
    for target in _LINK.findall("\n".join(_split(text)[0])):
        if re.match(r"[a-z][a-z0-9+.-]*:", target):
            continue  # a URL
        path, _, anchor = target.partition("#")
        file = ((REPO / document).parent / path).resolve() if path else REPO / document
        if not file.exists():
            broken.append(target)
        elif anchor and file.suffix == ".md":
            there = file.read_text(encoding="utf-8") if path else text
            if anchor not in _anchors(there):
                broken.append(target)
    return broken


@pytest.mark.parametrize("document", DOCUMENTS)
def test_every_link_leads_somewhere(document: str) -> None:
    text = (REPO / document).read_text(encoding="utf-8")
    assert broken_links(document, text) == [], f"{document} has links to nowhere"


def test_a_link_to_nowhere_is_noticed() -> None:
    text = (
        "# A page\n\n[a](no-such.md) [b](#no-section) [c](#a-page) [d](../README.md)\n"
    )
    assert broken_links("docs/phone.md", text) == ["no-such.md", "#no-section"]


# --- Commands ---------------------------------------------------------------

PROGRAMS = {
    "boresight": "boresight.server",
    "boresight.server": "boresight.server",
    "boresight-overlay": "boresight.overlay.__main__",
    "boresight.overlay": "boresight.overlay.__main__",
    "boresight.overlay.vulkan_backend": "boresight.overlay.vulkan_backend",
    "boresight-gun": "boresight.gun.__main__",
    "boresight.gun": "boresight.gun.__main__",
    "boresight.pipeline": "boresight.pipeline",
}
_COMMAND = re.compile(
    r"(?:uv run (?:python -m )?|python -m |bin/)(boresight[\w.-]*)(?=\s|$)([^#|\n]*)"
)


def shown_options(text: str) -> list[tuple[str, str]]:
    """(program, option) for each option in a command the document shows."""
    code = "\n".join(_split(text)[1]).replace("\\\n", " ")
    found = []
    for program, rest in _COMMAND.findall(code):
        if program in PROGRAMS:
            own = re.split(r"\s-- ", rest)[0]
            found += [(program, o) for o in re.findall(r"(?<!\S)--[a-z][\w-]*", own)]
    return found


@pytest.fixture
def options_of(capsys):
    def options(program: str) -> set[str]:
        main = importlib.import_module(PROGRAMS[program]).main
        with pytest.raises(SystemExit):
            main(["--help"])
        return set(re.findall(r"--[a-z][\w-]*", capsys.readouterr().out))

    return options


def test_every_option_shown_is_one_the_program_has(options_of) -> None:
    shown = {
        (program, option, document)
        for document in DOCUMENTS
        for program, option in shown_options(
            (REPO / document).read_text(encoding="utf-8")
        )
    }
    assert len(shown) > 10  # the documents do show commands
    known = {program: options_of(program) for program in {p for p, _, _ in shown}}
    assert [s for s in sorted(shown) if s[1] not in known[s[0]]] == []


def test_an_option_that_does_not_exist_is_noticed(options_of) -> None:
    text = "    uv run boresight --host 0.0.0.0 --warp-speed\n"
    (_, real), (program, invented) = shown_options(text)
    assert real in options_of(program)
    assert invented == "--warp-speed" not in options_of(program)


# --- What the code says about the documents ---------------------------------

_MENTION = re.compile(r"((?:docs|hardware/case)/[\w-]+\.md)(?:,? \"([^\"]+)\")?")


def _said(name: str) -> str:
    """What a source file says: its strings and comments, each on one line."""
    text = (REPO / name).read_text(encoding="utf-8")
    if not name.endswith(".py"):
        lines = (
            re.sub(r"^\s*(//|#|\*|/\*)\s?", "", line) for line in text.splitlines()
        )
        return " ".join(" ".join(lines).split())
    # Tokens, not a syntax tree: the case and the experiments need a newer
    # Python than the one that may be running this.
    said, comments, string = [], [], ""
    for token in tokenize.generate_tokens(io.StringIO(text).readline):
        if token.type == tokenize.STRING:
            value = ast.literal_eval(token.string)
            string += value if isinstance(value, str) else ""
        elif token.type == tokenize.FSTRING_MIDDLE:
            string += token.string
        elif token.type == tokenize.COMMENT:
            comments.append(token.string.lstrip("# "))
        elif token.type not in (
            tokenize.NL,
            tokenize.FSTRING_START,
            tokenize.FSTRING_END,
        ):
            said.append(string)
            string = ""
    return "\n".join(" ".join(part.split()) for part in [*said, " ".join(comments)])


def missing_mentions(said: str) -> list[str]:
    missing = []
    for document, title in _MENTION.findall(said):
        file = REPO / document
        if not file.is_file():
            missing.append(document)
        elif title and title not in _headings(file.read_text(encoding="utf-8")):
            missing.append(f'{document}, "{title}"')
    return missing


def test_the_code_points_to_documents_that_exist() -> None:
    names = _files("*.py", "*.js", "*.c", "*.h", "*.toml", "*.html", "*.yml", "*.sh")
    own = Path(__file__).relative_to(REPO).as_posix()
    wrong = {
        name: missing
        for name in names
        if name != own and not name.startswith("openspec/")
        if (missing := missing_mentions(_said(name)))
    }
    assert wrong == {}


def test_a_mention_of_a_missing_section_is_noticed() -> None:
    said = 'See docs/pc-setup.md, "Access to uinput", docs/no.md, "X" and docs/x.md.'
    assert missing_mentions(said) == ["docs/no.md", "docs/x.md"]
    assert missing_mentions('docs/pc-setup.md, "No"') == ['docs/pc-setup.md, "No"']


def test_no_access_to_uinput_says_where_to_read(monkeypatch) -> None:
    inject = pytest.importorskip("boresight.inject")
    pytest.importorskip("evdev")

    def refuse(*args, **kwargs):
        raise PermissionError("no")

    monkeypatch.setattr("evdev.UInput", refuse)
    with pytest.raises(inject.CursorBackendUnavailable) as raised:
        inject.UinputCursorBackend()
    assert 'docs/pc-setup.md, "Access to uinput"' in str(raised.value)


# --- The front page and the site --------------------------------------------


def test_the_readme_stays_a_front_page() -> None:
    lines = len((REPO / "README.md").read_text(encoding="utf-8").splitlines())
    assert lines <= README_MAX_LINES, (
        f"README.md has {lines} lines: it is the way in, and guides belong in docs/"
    )


def test_the_readme_says_what_each_folder_holds() -> None:
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    folders = {f.split("/")[0] for f in _files() if "/" in f}
    for folder in sorted(f for f in folders if not f.startswith(".")):
        assert re.search(rf"^\| \[?`{folder}/", readme, re.M), folder


def test_every_guide_is_on_the_site() -> None:
    pages = (REPO / "website/hooks.py").read_text(encoding="utf-8")
    navigation = (REPO / "mkdocs.yml").read_text(encoding="utf-8")
    guides = [
        *_files("docs/*.md"),
        *_files("hardware/case/*-gun.md"),
        *_files("experiments/*/README.md"),
        "native/vulkan_overlay/README.md",
    ]
    assert guides
    for guide in guides:
        page = re.search(rf'"{re.escape(guide)}": "([\w-]+\.md)"', pages)
        assert page, f"{guide} is not in PAGES in website/hooks.py"
        assert f": {page.group(1)}\n" in navigation, f"{guide} is not in mkdocs.yml"


def test_the_readme_links_every_guide() -> None:
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    for guide in _files("docs/*.md"):
        assert f"]({guide})" in readme, guide


def test_the_source_map_names_every_module() -> None:
    told = (REPO / "docs/development.md").read_text(encoding="utf-8")
    for module in _files("src/boresight/*.py"):
        name = Path(module).name
        if not name.startswith("__"):
            assert f"`{name}`" in told, module


def test_the_protocol_lists_every_address() -> None:
    from fastapi.routing import APIRoute

    from boresight.inject import FakeCursorBackend
    from boresight.server import create_app

    told = (REPO / "docs/protocol.md").read_text(encoding="utf-8")
    app = create_app(backend_factory=FakeCursorBackend)
    for route in app.routes:
        if isinstance(route, APIRoute):
            for method in route.methods:
                assert f"| `{method} {route.path}` |" in told, (method, route.path)
