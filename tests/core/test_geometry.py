import math

from testsweet import test

from hexxle.core.geometry import (
    MIRRORED,
    TURNED_BACK,
    TURNED_FORWARD,
    board_box,
    hex_corners,
    mirrored,
    oriented,
    starting_shift,
    tile_at,
    tile_centre,
    turned,
)
from hexxle.core.puzzle import parse_puzzle
from tests.core.examples import EXAMPLE

BOARD = parse_puzzle(EXAMPLE).board
# Neighbours in the top row: A is to the right of T.
T, A = (1, 0), (3, 0)


def close(a, b):
    return abs(a - b) < 1e-9


def on_screen(frame, point):
    (left, top), scale = frame
    return (left + scale * point[0], top + scale * point[1])


def moved(shift, pivot, back, point):
    """``point`` under the transform ``starting_shift`` describes."""
    shift_x, shift_y, ratio = shift
    a, b, c, d = back
    x = point[0] - pivot[0]
    y = point[1] - pivot[1]
    return (pivot[0] + shift_x + ratio * (a * x + b * y),
            pivot[1] + shift_y + ratio * (c * x + d * y))


def step_from_t_to_a(turns, flipped):
    _, origin = oriented(BOARD, turns, flipped)
    place = {pos: shown for shown, pos in origin.items()}
    return (place[A][0] - place[T][0], place[A][1] - place[T][1])


@test
def every_neighbour_is_the_same_distance_away():
    size = 2
    expected = size * math.sqrt(3)
    for pos in BOARD.positions():
        x, y = tile_centre(pos, size)
        for other in BOARD.neighbours(pos):
            ox, oy = tile_centre(other, size)
            distance = math.sqrt((x - ox) ** 2 + (y - oy) ** 2)
            assert close(distance, expected)


@test
def hexagon_has_six_corners_starting_at_the_top():
    corners = hex_corners(10, 10, 2)
    count = len(corners)
    top_x, top_y = corners[0]
    assert count == 6
    assert close(top_x, 10) and close(top_y, 8)


@test
def box_encloses_all_hexagons():
    size = 2
    half_width = size * math.sqrt(3) / 2
    min_x, min_y, width, height = board_box(BOARD, size)
    assert close(min_x, -half_width)
    assert close(min_y, -size)
    assert close(width, 6 * half_width + 2 * half_width)
    assert close(height, 3 * 1.5 * size + 2 * size)


@test
def point_at_a_centre_hits_that_tile():
    x, y = tile_centre((4, 1), 2)
    hit = tile_at(BOARD, x, y, 2)
    assert hit == (4, 1)


@test
def point_between_two_tiles_hits_neither():
    ax, ay = tile_centre((2, 1), 2)
    bx, by = tile_centre((4, 1), 2)
    hit = tile_at(BOARD, (ax + bx) / 2, (ay + by) / 2, 2)
    assert hit is None


@test
def turning_takes_east_to_south_east():
    assert turned((2, 0)) == (1, 1)
    assert turned((1, 1)) == (-1, 1)


@test
def six_turns_come_back():
    pos = (4, 2)
    for _ in range(6):
        pos = turned(pos)
    assert pos == (4, 2)


@test
def mirroring_swaps_east_and_west():
    assert mirrored((3, 1)) == (-3, 1)


@test
def the_board_is_mirrored_after_it_is_turned():
    assert step_from_t_to_a(0, False) == (2, 0)
    assert step_from_t_to_a(1, False) == (1, 1)
    assert step_from_t_to_a(0, True) == (-2, 0)
    assert step_from_t_to_a(1, True) == (-1, 1)


@test
def every_orientation_keeps_letters_and_neighbours():
    for turns in range(6):
        for flipped in (False, True):
            shown, origin = oriented(BOARD, turns, flipped)
            assert len(shown.positions()) == len(BOARD.positions())
            for pos in shown.positions():
                assert shown.letter(pos) == BOARD.letter(origin[pos])
                assert sorted(
                    origin[other] for other in shown.neighbours(pos)
                ) == BOARD.neighbours(origin[pos])


@test
def the_first_tile_is_always_shown_at_the_origin():
    first = BOARD.positions()[0]
    for turns in range(6):
        for flipped in (False, True):
            _, origin = oriented(BOARD, turns, flipped)
            assert origin[(0, 0)] == first


@test
def a_turn_back_takes_south_east_to_east():
    a, b, c, d = TURNED_BACK
    x, y = tile_centre((1, 1), 2)
    east_x, east_y = tile_centre((2, 0), 2)
    assert close(a * x + b * y, east_x)
    assert close(c * x + d * y, east_y)


@test
def a_turn_forward_undoes_a_turn_back():
    a, b, c, d = TURNED_BACK
    e, f, g, h = TURNED_FORWARD
    assert close(a * e + b * g, 1) and close(a * f + b * h, 0)
    assert close(c * e + d * g, 0) and close(c * f + d * h, 1)


@test
def a_move_starts_where_the_board_was():
    before = ((40.0, 100.0), 1.5)
    after = ((90.0, 100.0), 0.75)
    pivot = (120.0, 80.0)
    for back in (TURNED_BACK, TURNED_FORWARD, MIRRORED):
        shift = starting_shift(before, after, pivot, back)
        a, b, c, d = back
        for now in ((0.0, 0.0), (86.6, 150.0), (-173.2, 75.0)):
            was = (a * now[0] + b * now[1], c * now[0] + d * now[1])
            want = on_screen(before, was)
            got = on_screen(after, moved(shift, pivot, back, now))
            assert close(got[0], want[0]) and close(got[1], want[1])


@test
def a_board_that_keeps_its_place_and_size_is_not_shifted():
    frame = ((40.0, 100.0), 1.5)
    shift_x, shift_y, ratio = starting_shift(
        frame, frame, (0.0, 0.0), MIRRORED)
    assert close(shift_x, 0) and close(shift_y, 0) and close(ratio, 1)
