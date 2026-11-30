"""
ui.py - Terminal helpers shared by every screen of esinos.

Nothing in this file knows about scheduling, memory or files.
It only knows how to PRINT (colors, tables, Gantt charts)
and how to ASK (text, numbers, menu choices).
"""

import os
import sys

# Colors are switched off automatically when the output is not a real
# terminal (for example when it is redirected to a file).
USE_COLOR = sys.stdout.isatty() and "NO_COLOR" not in os.environ

# When False, pause() does not wait for the Enter key (option --no-pause).
INTERACTIVE = True

if os.name == "nt":
    os.system("")  # Windows only: switches on ANSI colors in the console

# Background colors used for the processes in the Gantt chart.
PALETTE = ["44;97", "42;30", "45;97", "46;30", "43;30", "41;97", "47;30"]


# --------------------------------------------------------------------------
# Colors
# --------------------------------------------------------------------------

def paint(text, code):
    """Wrap text in an ANSI color code (does nothing when colors are off)."""
    if not USE_COLOR:
        return text
    return "\033[" + code + "m" + text + "\033[0m"


def bold(text):
    return paint(text, "1")


def green(text):
    return paint(text, "32")


def red(text):
    return paint(text, "31")


def yellow(text):
    return paint(text, "33")


def cyan(text):
    return paint(text, "36")


def title(text):
    """Print a section title."""
    print()
    print(bold(cyan("=== " + text + " ===")))


# --------------------------------------------------------------------------
# Tables
# --------------------------------------------------------------------------

def _is_number(text):
    try:
        float(text.rstrip("%"))
        return True
    except ValueError:
        return False


def table(headers, rows, highlight=None, words=None, step_by_step=False):
    """Print rows as an aligned table.

    highlight    : index of a row to print in green (the "winner"), or None
    words        : {"FAULT": red, ...} -> color these words wherever they appear
    step_by_step : wait for Enter after each row (to follow a simulation)
    """
    rows = [[str(cell) for cell in row] for row in rows]

    # Each column is as wide as its widest cell.
    widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(cell))

    def format_line(cells):
        parts = []
        for i, cell in enumerate(cells):
            if _is_number(cell):
                parts.append(cell.rjust(widths[i]))   # numbers to the right
            else:
                parts.append(cell.ljust(widths[i]))   # text to the left
        return " " + " | ".join(parts)

    print(bold(format_line(headers).rstrip()))
    print(" " + "-+-".join("-" * w for w in widths))
    for index, row in enumerate(rows):
        line = format_line(row).rstrip()
        if index == highlight:
            line = green(line)
        for word, color in (words or {}).items():
            line = line.replace(word, color(word))
        if step_by_step and INTERACTIVE:
            print(line, end="", flush=True)
            input()          # the Enter key typed by the user ends the line
        else:
            print(line)


# --------------------------------------------------------------------------
# Gantt chart
# --------------------------------------------------------------------------

def gantt(segments, unit=2, max_width=76):
    """Draw a Gantt chart.

    segments : list of (name, start, end); name None means the CPU is idle
    unit     : number of characters used for one unit of time

        +------+----+--------+
        |  P1  | P2 |   P3   |
        +------+----+--------+
        0      3    5        9
    """
    # Give every process a fixed color (P1 is always the same color).
    names = sorted({s[0] for s in segments if s[0] is not None},
                   key=lambda name: (len(name), name))

    border, middle, times, width_used = "", "", "", 0
    last_end = 0

    def flush():
        print(" " + border + "+")
        print(" " + middle + "|")
        print(" " + border + "+")
        print(" " + times + str(last_end))

    for name, start, end in segments:
        label = name if name is not None else "idle"
        width = max(len(label) + 2, (end - start) * unit)

        # Chart too wide for the screen: finish this row, continue below.
        if width_used and width_used + width + 1 > max_width:
            flush()
            border, middle, times, width_used = "", "", "", 0

        if name is None:
            cell = paint(label.center(width), "2")
        else:
            color = PALETTE[names.index(name) % len(PALETTE)]
            cell = paint(label.center(width), color)

        border += "+" + "-" * width
        middle += "|" + cell
        times += str(start).ljust(width + 1)
        width_used += width + 1
        last_end = end

    if segments:
        flush()


def bar(value, biggest, width=30):
    """A horizontal bar whose length is proportional to value."""
    if biggest <= 0:
        return ""
    return "#" * max(1, round(width * value / biggest))


# --------------------------------------------------------------------------
# Questions
# --------------------------------------------------------------------------

def ask(prompt, default=None):
    """Ask for a line of text. Pressing Enter alone returns the default."""
    if default is None:
        answer = input(prompt + ": ").strip()
    else:
        answer = input(prompt + " [" + str(default) + "]: ").strip()
    if answer == "" and default is not None:
        return str(default)
    return answer


def ask_int(prompt, default, minimum=0, maximum=10 ** 9):
    """Ask again and again until the user types a valid whole number."""
    while True:
        answer = ask(prompt, default)
        try:
            number = int(answer)
        except ValueError:
            print(red("  Please type a whole number."))
            continue
        if minimum <= number <= maximum:
            return number
        print(red("  The value must be between %d and %d." % (minimum, maximum)))


def ask_yes_no(prompt, default=False):
    answer = ask(prompt + " (y/n)", "y" if default else "n").lower()
    return answer.startswith("y")


def menu(heading, options):
    """Show a menu and return the key chosen by the user.

    options : list of (key, label), for example [("1", "Run"), ("0", "Back")]
    """
    title(heading)
    for key, label in options:
        print("  " + bold(key) + ". " + label)
    valid = [key for key, _ in options]
    while True:
        choice = ask("Your choice")
        if choice in valid:
            return choice
        print(red("  Unknown choice. Type one of: " + ", ".join(valid)))


def pause():
    """Wait for the Enter key so the user has time to read the screen."""
    if INTERACTIVE:
        input(paint("\n  [Press Enter to continue] ", "2"))
