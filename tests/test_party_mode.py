#!/usr/bin/python
# -*- coding: utf-8 -*-
"""
Party mode (config PARTY_MODE, Silvester): the time window (wraps the year),
the party home screen (AFM-Test button, games list, "Bus & Wetter" to the
normal desktop, Start -> Party! back), scrolling and starting a game from its
list (most played first, sometimes shuffled), the 1-in-NORMAL_ONE_IN roll on wake
(PIR surprise yes, emotion prompt no), {year} = the current calendar year.
Clock faked via datetime.datetime; texts are test strings (the real ones
are only in config.json).

SDL_VIDEODRIVER=dummy .venv/bin/python tests/test_party_mode.py
"""

import datetime
import os
import shutil
import sys
import tempfile

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

import PiDashboard as P  # noqa: E402
from games import party_games  # noqa: E402

os.system = lambda cmd: 0  # no xset
scores = tempfile.mkdtemp(prefix="party_scores_")
if os.path.exists(os.path.join(P.LOG_PATH, "game_highscores.json")):
    shutil.copy(os.path.join(P.LOG_PATH, "game_highscores.json"), scores)
party_games.configure(scores)
P.GAMES_ENABLED = True
P.QUIZ_ENABLED = True
P.EMOTION_ENABLED = True
P.EMOTION_COOLDOWN_SECONDS = 0
P.PARTY_ENABLED = True
P.PARTY_FROM, P.PARTY_TO = "12-31 14:00", "01-01 14:00"
P.PARTY_HEADLINES = (["vorher eins", "vorher zwei mit einem sehr langen satz der umbrechen muss, ganz lang"], ["nachher", "nachher zwei"])
P.PARTY_AFTER_FIRST_ONLY_UNTIL = "02:00"
P.PARTY_AFM_TEXT = ("vorher {year}", "nachher {year}")

REAL = datetime.datetime
NOW = [REAL(2026, 12, 31, 21, 0)]


class FakeDatetime(REAL):
    @classmethod
    def now(cls, tz=None):
        return NOW[0]


datetime.datetime = FakeDatetime


def frame():
    P.update_kiez_timeouts()
    P.update_party()
    P.draw_home()
    P.draw_dashboard_overlays()


def tap(pos):
    if not P.handle_tap(*pos):
        raise AssertionError(f"tap at {pos} not handled")
    P.handle_games_menu_release()
    frame()


# --- window
for t, want in [((2026, 12, 31, 13, 59), False), ((2026, 12, 31, 14, 0), True), ((2026, 12, 31, 23, 59), True),
                ((2027, 1, 1, 3, 0), True), ((2027, 1, 1, 14, 0), False), ((2027, 6, 1, 12, 0), False)]:
    assert P.party_active(REAL(*t)) == want, (t, want)
P.PARTY_ENABLED = False
assert not P.party_active(REAL(2026, 12, 31, 21, 0))
P.PARTY_ENABLED = True
print("ok   window (wraps the year, ENABLED gate)", flush=True)

# --- the window starting turns the party screen on
P.DISPLAY_BLANK = False
frame()
assert P.PARTY_SCREEN and P.party_screen_shown()
assert {"afm", "normal"} <= set(P.PARTY_RECTS) and P.GAMES_MENU_LIST_RECT is not None and P.GAMES_MENU_RECTS
print("ok   party screen drawn (AFM, games list, Bus & Wetter)", flush=True)

# every headline length fits above the AFM button; after midnight, too
for i in range(2):
    P.PARTY_HEADLINE_SECONDS = 1e12 if i == 0 else 1e-9  # first one / some other one
    frame()
NOW[0] = REAL(2026, 12, 31, 23, 59, 50)
frame()
assert P.PARTY_AFM_TEXT[0].format(year=P.datetime.datetime.now().year) == "vorher 2026"
NOW[0] = REAL(2027, 1, 1, 0, 10)
frame()
assert P.PARTY_SCREEN
NOW[0] = REAL(2026, 12, 31, 21, 0)
P.PARTY_HEADLINE_SECONDS = 8
print("ok   before / last minute / after midnight draw", flush=True)

# --- games list: most played first (all of a game's lists), or shuffled
P.PARTY_SHUFFLE = None
real_scores = party_games.HIGHSCORES
party_games.HIGHSCORES = {"KIEZBLOCK": [{}], "LASTENRAD-SIMULATOR": [{}], "LASTENRAD-SIMULATOR TAGESLADUNG": [{}, {}],
                          "MERZ": [{}, {}]}
order = [key for _, key, *_ in P.party_games_layout()[0]]
assert order[:3] == ["LASTENRAD-SIMULATOR", "merz", "KIEZBLOCK"], order
assert len(order) == len(party_games.GAMES) + 1
P.PARTY_SHUFFLE = 1
shuffled = [key for _, key, *_ in P.party_games_layout()[0]]
assert sorted(shuffled) == sorted(order) and shuffled != order
party_games.HIGHSCORES = real_scores  # the cards' record lines need real entries
P.PARTY_SHUFFLE_ONE_IN = 1
P.roll_party_screen("test")
assert P.PARTY_SHUFFLE is not None
P.PARTY_SHUFFLE_ONE_IN = 10 ** 9
P.roll_party_screen("test")
assert P.PARTY_SHUFFLE is None
P.PARTY_NORMAL_ONE_IN = 10 ** 9
P.roll_party_screen("test")
frame()
print("ok   games list most played first / shuffled", flush=True)

# --- after midnight only the first after-headline until 02:00, then all rotate
real_time = P.time.time
seen_early, seen_late = set(), set()
for step in range(4):  # the clock at four successive headline slots
    P.time.time = lambda: step * P.PARTY_HEADLINE_SECONDS + 1
    seen_early.add(P.party_headline(REAL(2027, 1, 1, 1, 59)))
    seen_late.add(P.party_headline(REAL(2027, 1, 1, 2, 0)))
P.time.time = real_time
assert seen_early == {"nachher"}, seen_early
assert seen_late == {"nachher", "nachher zwei"}, seen_late
print("ok   frohes-neues line alone until 02:00, rotation afterwards", flush=True)

# --- AFM-Test
tap(P.PARTY_RECTS["afm"].center)
assert P.QUIZ_STAGE == "name", P.QUIZ_STAGE
P.dismiss_quiz("test")
frame()
print("ok   AFM button opens the quiz", flush=True)

# --- scrolling the games list by drag doesn't start a game, a plain tap does
view = P.GAMES_MENU_LIST_RECT
assert P.GAMES_MENU_MAX_SCROLL > 0
start = (view.centerx, view.bottom - 20)
assert P.handle_tap(*start)
P.handle_games_menu_motion(start[0], start[1] - 150)
P.handle_games_menu_release()
frame()
assert P.GAMES_MENU_SCROLL == 150 and P.ACTIVE_GAME is None and not P.MERZ_VISIBLE, P.GAMES_MENU_SCROLL
rect, key = P.GAMES_MENU_RECTS[0]
tap(rect.center)
assert (P.ACTIVE_GAME is not None and P.ACTIVE_GAME.NAME == key) or (key == "merz" and P.MERZ_VISIBLE), key
P.close_games("test")
P.dismiss_merz_game("test")
frame()
assert P.party_screen_shown() and P.ACTIVE_GAME is None
print(f"ok   list scrolls by drag, tap starts {key}, closing returns to the party screen", flush=True)

# --- Bus & Wetter -> normal desktop, Start -> Party! -> back
tap(P.PARTY_RECTS["normal"].center)
assert not P.PARTY_SCREEN and P.START_BUTTON_RECT is not None
tap(P.START_BUTTON_RECT.center)
party_row = next(r for r, action in P.START_MENU_RECTS if action == "party")
tap(party_row.center)
assert P.PARTY_SCREEN
print("ok   Bus & Wetter -> desktop, Start -> Party! -> party screen", flush=True)

# --- the idle roll waits for no taps; on wake 1 in NORMAL_ONE_IN shows the desktop
P.PARTY_NORMAL_ONE_IN = 1  # randrange(1) == 0: always the normal screen
P.PARTY_NEXT_ROLL = 0
frame()
assert P.PARTY_SCREEN, "rolled although someone just tapped"
P.PARTY_LAST_TAP_TS -= P.PARTY_ROLL_SECONDS + 1
frame()
assert not P.PARTY_SCREEN, "idle roll didn't happen"
P.PARTY_NORMAL_ONE_IN = 10 ** 9
P.DISPLAY_BLANK = True
P.EGGS_ENABLED, P.EGGS_ONE_IN = True, 1
P.EMOTION_PENDING_TRIGGER = None
P.wake_display("motion", reason="test")
assert P.PARTY_SCREEN and P.EGG is not None and P.EMOTION_PENDING_TRIGGER is None
frame()  # a surprise over the party screen draws
P.EGG = None
print("ok   idle roll, wake roll, surprise yes / emotion prompt no at the party", flush=True)

# --- window over: normal screen, emotion prompts again
NOW[0] = REAL(2027, 1, 1, 15, 0)
frame()
assert not P.PARTY_SCREEN and not P.party_screen_shown()
P.schedule_emotion_prompt("test")
assert P.EMOTION_PENDING_TRIGGER == "test"
print("ok   window end -> normal screen, emotion prompt back", flush=True)
pygame.quit()
print("\nparty mode: all checks passed", flush=True)
