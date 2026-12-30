import re
from pathlib import Path

import pytest

from boresight_balls.app import parse
from boresight_balls.trigger import MILK, RULE_FILE, rule

README = (Path(__file__).parents[1] / "README.md").read_text()


def test_the_rule_in_the_readme_is_the_one_the_program_prints():
    assert f"echo '{rule(MILK)}'" in README
    assert RULE_FILE in README


def test_the_commands_in_the_readme_are_understood():
    commands = [
        line.split("boresight-balls ")[1].split()
        for line in README.splitlines()
        if "uv run boresight-balls " in line
    ]
    assert len(commands) == 2
    for command in commands:
        parse(command)


def test_every_option_is_in_the_readme(capsys):
    with pytest.raises(SystemExit):
        parse(["--help"])
    options = set(re.findall(r"--[a-z-]+", capsys.readouterr().out)) - {"--help"}
    assert options and not {o for o in options if f"`{o}" not in README}
