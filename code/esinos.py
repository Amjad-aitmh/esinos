#!/usr/bin/env python3
"""
esinos.py - Entry point of esinos, a simulated operating system kernel.

    python3 esinos.py              start esinos (boot + main menu)
    python3 esinos.py --demo       play the guided demo directly
    python3 esinos.py --selftest   only run the self-test
    python3 esinos.py --no-pause   never wait for the Enter key
    python3 esinos.py --no-color   plain text, no colors

What happens at start-up, in order (function boot):
    1. the self-test checks the algorithms against textbook answers
    2. the disk image data/esinos.img is mounted (and created the first time)
    3. the main menu opens

The files of the project:
    scheduler.py    CPU scheduling     FCFS, SJF, SRTF, RR, Priority
    memory.py       paging             FIFO, LRU, OPTIMAL, TLB, EAT
    filesystem.py   mini file system   inodes on a disk file
    menus.py        the screens        asks, calls the logic, displays
    ui.py           terminal helpers   colors, tables, Gantt chart
    selftest.py     automatic checks   known exercises and their answers
    data/           example workloads and the disk image esinos.img
    tests/          the same checks, for python3 -m unittest
"""

import os
import sys

import filesystem
import memory
import menus
import scheduler
import selftest
import ui

# The disk image lives in the data/ folder next to this program, whatever
# the current folder is.
HERE = os.path.dirname(os.path.abspath(__file__))
DISK_PATH = os.path.join(HERE, "data", "esinos.img")

BANNER = r"""
              _
   ___  ___ (_) _ __    ___   ___
  / _ \/ __|| || '_ \  / _ \ / __|
 |  __/\__ \| || | | || (_) |\__ \
  \___||___/|_||_| |_| \___/ |___/

  A simulated operating system kernel - UIR / ESIN
"""

# Files written on a brand new disk, so that the scheduler and the memory
# manager can load their workloads FROM the esinos file system.
STARTER_FILES = {
    "procs.txt": "# pid arrival burst priority\n"
                 "P1 0 5 2\nP2 1 3 1\nP3 2 8 3\nP4 3 6 2\n",
    "refs.txt": "# a page reference string\n"
                "1 2 3 4 1 2 5 1 2 3 4 5\n",
}


def status(ok, message):
    """Print one boot line, like a real system: [  OK  ] message."""
    mark = ui.green("[  OK  ]") if ok else ui.red("[ FAIL ]")
    print(" " + mark + " " + message)


def boot():
    """Start esinos: self-test, then mount the disk. Return the State."""
    print(ui.cyan(BANNER))

    passed, total, _ = selftest.run()
    status(passed == total,
           "Self-test: %d/%d answers match the textbook" % (passed, total))

    fs = filesystem.FileSystem(DISK_PATH)
    if os.path.exists(DISK_PATH):
        fs.mount()
        status(True, "Disk mounted: data/esinos.img (%d files)"
               % len(fs.list_files()))
    else:
        fs.format()
        for name, text in STARTER_FILES.items():
            fs.create(name, text)
        status(True, "New disk formatted: data/esinos.img (%d blocks of %d bytes)"
               % (filesystem.NUM_BLOCKS, filesystem.BLOCK_SIZE))

    status(True, "CPU scheduler ready: " + ", ".join(scheduler.ALGORITHMS))
    status(True, "Memory manager ready: " + ", ".join(memory.POLICIES)
           + " + TLB")
    return menus.State(fs)


def main_menu(state):
    while True:
        choice = ui.menu("ESINOS - MAIN MENU", [
            ("1", "CPU scheduler      (FCFS, SJF, RR, Priority, Gantt chart)"),
            ("2", "Memory manager     (paging, FIFO, LRU, OPTIMAL, TLB, EAT)"),
            ("3", "File system        (inodes on a disk file)"),
            ("4", "Guided demo        (the three parts, step by step)"),
            ("5", "Self-test          (compare with textbook answers)"),
            ("0", "Shut down"),
        ])
        if choice == "1":
            menus.scheduler_menu(state)
        elif choice == "2":
            menus.memory_menu(state)
        elif choice == "3":
            menus.filesystem_menu(state)
        elif choice == "4":
            menus.guided_demo(state)
        elif choice == "5":
            menus.show_selftest()
            ui.pause()
        else:
            return


def main():
    arguments = sys.argv[1:]
    known = ["--demo", "--selftest", "--no-pause", "--no-color"]
    for argument in arguments:
        if argument not in known:
            print(__doc__)
            return 0 if argument in ("-h", "--help") else 2

    if "--no-color" in arguments:
        ui.USE_COLOR = False
    if "--no-pause" in arguments:
        ui.INTERACTIVE = False

    try:
        if "--selftest" in arguments:
            return 0 if menus.show_selftest() else 1
        state = boot()
        if "--demo" in arguments:
            menus.guided_demo(state)
        else:
            main_menu(state)
    except (KeyboardInterrupt, EOFError):
        print()     # Ctrl+C or end of input: leave cleanly, like a shutdown
    except filesystem.FSError as error:
        print(ui.red(" Disk error: " + str(error)))
        print(" Delete the file data/esinos.img to get a new empty disk.")
        return 1
    print(ui.cyan(" esinos is shut down. Goodbye!"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
