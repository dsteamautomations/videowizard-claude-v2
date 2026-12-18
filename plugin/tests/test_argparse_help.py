"""Plugin 0.126.2 hotfix (SK, 18 Dec 2026): every argparse parser and subparser formats its help cleanly with no bare `%`."""
import argparse

import vw


def _walk_parsers(parser, seen=None):
    if seen is None:
        seen = set()
    if id(parser) in seen:
        return
    seen.add(id(parser))
    yield parser
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            for sub in action.choices.values():
                yield from _walk_parsers(sub, seen)


def test_every_parser_and_subparser_formats_help_without_error():
    root = vw.build_parser()
    parsers = list(_walk_parsers(root))
    assert len(parsers) > 10
    for p in parsers:
        text = p.format_help()
        assert text
