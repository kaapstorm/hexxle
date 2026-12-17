import argparse
import random
import sys
from dataclasses import dataclass
from pathlib import Path

from hexxle.check import check_puzzle
from hexxle.config import CONFIG_PATH, load_config
from hexxle.core.board import PuzzleError
from hexxle.core.paths import find_words
from hexxle.core.puzzle import parse_board_only
from hexxle.dictionary import load_dictionary
from hexxle.errors import HexxleError
from hexxle.fill import fill_text
from hexxle.layout import (
    hexagon_cells,
    layout_hexagon,
    layout_min_tiles,
    lower_bound,
    normalise_words,
    render_puzzle,
)
from hexxle.publish import BatchRunner, PublishError, deploy, publish
from hexxle.sftp import run_sftp_batch
from hexxle.site import serve

# Errors in the user's input or setup: reported in one line, while any
# other exception is a bug and keeps its traceback.
USER_ERRORS = (HexxleError, OSError, PuzzleError, UnicodeDecodeError)


@dataclass(frozen=True)
class Context:
    """What the commands use besides their arguments."""

    config_path: Path
    run_batch: BatchRunner

    def config(self) -> dict:
        return load_config(self.config_path)


def main(
    argv: list[str] | None = None,
    run_batch: BatchRunner = run_sftp_batch,
    config_path: Path = CONFIG_PATH,
) -> int:
    args = build_parser().parse_args(argv)
    context = Context(config_path, run_batch)
    try:
        return args.handler(args, context)
    except PublishError as error:
        for message in error.errors:
            _print_error(message)
        return 1
    except USER_ERRORS as error:
        _print_error(error)
        return 1


def build_parser() -> argparse.ArgumentParser:
    dictionary_option = argparse.ArgumentParser(add_help=False)
    dictionary_option.add_argument(
        '-d', '--dictionary', type=Path, metavar='DICT',
        help='word list (default: from hexxle.toml)')
    search_options = argparse.ArgumentParser(add_help=False)
    search_options.add_argument(
        '--time', type=float, default=30, metavar='SECONDS',
        help='how long to search (default: 30)')
    search_options.add_argument(
        '--seed', type=int, metavar='N',
        help='seed for the random choices, to repeat a run')
    remote_option = argparse.ArgumentParser(add_help=False)
    remote_option.add_argument(
        '--remote', metavar='HOST:PATH',
        help='where to upload to (default: from hexxle.toml)')

    parser = argparse.ArgumentParser(prog='hexxle')
    commands = parser.add_subparsers(dest='command', required=True)

    serve_parser = commands.add_parser(
        'serve', help='build the site and serve it locally')
    serve_parser.add_argument(
        '--puzzles', type=Path, default=Path('puzzles'), metavar='DIR',
        help='directory of puzzle files (default: puzzles)')
    serve_parser.add_argument(
        '--host', default='127.0.0.1',
        help='address to listen on (default: 127.0.0.1)')
    serve_parser.add_argument(
        '--port', type=int, default=8000,
        help='port to listen on (default: 8000)')
    serve_parser.set_defaults(handler=run_serve)

    for name, text, handler in (
        ('solve', 'list every dictionary word on a board', run_solve),
        ('check', 'validate a finished puzzle file', run_check),
    ):
        sub = commands.add_parser(
            name, help=text, parents=[dictionary_option])
        sub.add_argument('puzzle', type=Path, metavar='PUZZLE')
        sub.set_defaults(handler=handler)

    layout_parser = commands.add_parser(
        'layout', help='print a puzzle file with the words laid out',
        parents=[dictionary_option, search_options])
    layout_parser.add_argument('words', nargs='+', metavar='WORD')
    shape = layout_parser.add_mutually_exclusive_group(required=True)
    shape.add_argument(
        '--side', type=int, metavar='N',
        help='a hexagon with sides of N tiles')
    shape.add_argument(
        '--min-tiles', action='store_true',
        help='any shape, on as few tiles as the search finds')
    layout_parser.add_argument(
        '--no-fill', action='store_true',
        help='leave spare tiles as _ instead of filling them')
    layout_parser.set_defaults(handler=run_layout)

    fill_parser = commands.add_parser(
        'fill', help='print a puzzle file with its _ tiles filled',
        parents=[dictionary_option, search_options])
    fill_parser.add_argument('puzzle', type=Path, metavar='PUZZLE')
    fill_parser.set_defaults(handler=run_fill)

    publish_parser = commands.add_parser(
        'publish', help='upload a puzzle and a regenerated index',
        parents=[dictionary_option, remote_option])
    publish_parser.add_argument('puzzle', type=Path, metavar='PUZZLE')
    publish_parser.add_argument(
        '--force', action='store_true',
        help='replace a puzzle that is already published')
    publish_parser.set_defaults(handler=run_publish)

    deploy_parser = commands.add_parser(
        'deploy', help='upload the game itself', parents=[remote_option])
    deploy_parser.set_defaults(handler=run_deploy)
    return parser


def run_serve(args: argparse.Namespace, context: Context) -> int:
    serve(args.puzzles, args.host, args.port)
    return 0


def run_solve(args: argparse.Namespace, context: Context) -> int:
    dictionary = _dictionary(args, context)
    board = parse_board_only(args.puzzle.read_text(encoding='utf-8'))
    words = find_words(board, dictionary)
    print(board.render())
    print()
    print('---')
    groups = {}
    for word in words:
        groups.setdefault(len(word), []).append(word)
    print('\n\n'.join('\n'.join(sorted(groups[length]))
                      for length in sorted(groups)))
    return 0


def run_check(args: argparse.Namespace, context: Context) -> int:
    errors, warnings = check_puzzle(args.puzzle, _dictionary(args, context))
    for message in errors:
        _print_error(message)
    _print_warnings(warnings)
    return 1 if errors else 0


def run_layout(args: argparse.Namespace, context: Context) -> int:
    words = normalise_words(args.words)
    rng = random.Random(args.seed)
    if args.min_tiles:
        tiles = layout_min_tiles(words, rng, args.time)
        spare = set()
    else:
        tiles = layout_hexagon(words, args.side, rng, args.time)
        if tiles is None:
            raise HexxleError(
                'no layout found in %g seconds (one may still exist)'
                % args.time)
        spare = set(hexagon_cells(args.side)) - set(tiles)
    text = render_puzzle(tiles, spare, words)
    if spare and not args.no_fill:
        text = fill_text(text, _dictionary(args, context), rng, args.time)
    print(text, end='')
    print('%d tiles used; letter count needs at least %d'
          % (len(tiles), lower_bound(words)), file=sys.stderr)
    if args.min_tiles:
        print('best found in %g seconds, not proven minimal' % args.time,
              file=sys.stderr)
    return 0


def run_fill(args: argparse.Namespace, context: Context) -> int:
    text = args.puzzle.read_text(encoding='utf-8')
    dictionary = _dictionary(args, context)
    print(fill_text(text, dictionary, random.Random(args.seed), args.time),
          end='')
    return 0


def run_publish(args: argparse.Namespace, context: Context) -> int:
    remote = _remote(args, context)
    dictionary = _dictionary(args, context)
    warnings = publish(args.puzzle, remote, dictionary, force=args.force,
                       run_batch=context.run_batch)
    _print_warnings(warnings)
    print('published %s' % args.puzzle.stem)
    return 0


def run_deploy(args: argparse.Namespace, context: Context) -> int:
    remote = _remote(args, context)
    deploy(remote, run_batch=context.run_batch)
    print('deployed to %s' % remote)
    return 0


def _dictionary(args: argparse.Namespace, context: Context) -> set[str]:
    """The ``-d`` word list, or else the one in the settings file.

    A relative path in the settings file is relative to that file.
    """
    path = args.dictionary
    if path is None:
        path = context.config_path.parent / context.config()['dictionary']
    return load_dictionary(path)


def _remote(args: argparse.Namespace, context: Context) -> str:
    """The ``--remote`` value, or else the one in the settings file."""
    remote = args.remote or context.config()['remote']
    if not remote:
        raise HexxleError('no remote configured')
    return remote


def _print_error(message: object) -> None:
    print('error: %s' % message, file=sys.stderr)


def _print_warnings(warnings: list[str]) -> None:
    for message in warnings:
        print('warning: %s' % message, file=sys.stderr)
