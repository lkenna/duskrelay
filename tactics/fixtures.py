"""Fixture lifecycle and atomic league updates."""

from secrets import randbits

from .checkpoints import Bookmarks
from .company import settle
from .match import Match
from .terminal import choose, play


def persist_result(desk, bookmarks, league, game, previous):
    result = game.result()
    if result is None:
        raise ValueError("Match still in progress.")
    with desk.edit() as current:
        if league != current:
            raise ValueError("The league changed during play. Match left unscored.")
        bookmarks.clear(previous)
        desk.record(current["week"], game)
        settle(current, result)
    return result


def play_fixture(desk, rules):
    bookmarks = Bookmarks(desk)
    previous = None
    saved = bookmarks.read()
    if saved:
        selected = choose(
            f"Suspended fixture • week {saved.week}",
            ["Resume", "Discard suspended fixture", "Back"],
        )
        if selected == 2:
            return
        if selected == 1:
            with desk.edit():
                bookmarks.clear(saved.revision)
            return
        league, game, previous = bookmarks.resume()
    else:
        league = desk.read()
        game = Match(league, randbits(32), rules)
    state = play(game)
    if state == "suspend":
        bookmarks.keep(league, game, previous)
        print("Fixture suspended. Choose Play next fixture to resume.")
    if state == "complete":
        result = persist_result(desk, bookmarks, league, game, previous)
        name = "Draw" if result == -1 else league["clubs"][result]["title"]
        print("Final:", name)
