"""
selftest.py - esinos checks its own answers.

Every check replays an exercise whose answer is known (most come from the
textbook "Operating System Concepts" by Silberschatz) and compares what our
code computes with the expected value. esinos runs these checks at every
boot, like the power-on self-test (POST) of a real computer.
"""

import os
import tempfile

import filesystem
import memory
import scheduler
from scheduler import Process

# Classic reference string of the textbook (20 page requests).
TEXTBOOK_PAGES = [7, 0, 1, 2, 0, 3, 0, 4, 2, 3, 0, 3, 2, 1, 2, 0, 1, 7, 0, 1]
# Reference string that shows Belady's anomaly with FIFO.
BELADY_PAGES = [1, 2, 3, 4, 1, 2, 5, 1, 2, 3, 4, 5]


def _average_waiting(processes, algorithm, quantum=2):
    return round(scheduler.simulate(processes, algorithm, quantum)["avg_waiting"], 2)


def _faults(pages, n_frames, policy):
    return memory.simulate(pages, n_frames, policy)["faults"]


def _file_system_round_trip():
    """Create, read and delete files on a temporary disk."""
    path = os.path.join(tempfile.mkdtemp(), "test.img")
    fs = filesystem.FileSystem(path)
    fs.format()
    free_at_start = fs.free_blocks()
    long_text = "esinos " * 30                    # 210 bytes -> 4 blocks
    fs.create("a.txt", "hello")
    fs.create("b.txt", long_text)

    fs2 = filesystem.FileSystem(path)             # re-open: is it on disk?
    fs2.mount()
    same = fs2.read("a.txt") == "hello" and fs2.read("b.txt") == long_text
    fs2.delete("a.txt")
    fs2.delete("b.txt")
    all_freed = fs2.free_blocks() == free_at_start
    os.remove(path)
    return same and all_freed


def checks():
    """Return the list of (description, value computed, value expected)."""
    burst_only = [Process("P1", 0, 24), Process("P2", 0, 3), Process("P3", 0, 3)]
    sjf_set = [Process("P1", 0, 6), Process("P2", 0, 8),
               Process("P3", 0, 7), Process("P4", 0, 3)]
    arrivals = [Process("P1", 0, 8), Process("P2", 1, 4),
                Process("P3", 2, 9), Process("P4", 3, 5)]
    priorities = [Process("P1", 0, 10, 3), Process("P2", 0, 1, 1),
                  Process("P3", 0, 2, 4), Process("P4", 0, 1, 5),
                  Process("P5", 0, 5, 2)]

    eat_80 = memory.effective_access_time(0.80, 0.0)[0]
    eat_98 = memory.effective_access_time(0.98, 0.0)[0]
    page, offset = memory.split_address(1000, 256)

    return [
        ("FCFS  average waiting (24, 3, 3)",
         _average_waiting(burst_only, "FCFS"), 17.0),
        ("SJF   average waiting (6, 8, 7, 3)",
         _average_waiting(sjf_set, "SJF"), 7.0),
        ("RR    average waiting, quantum 4",
         _average_waiting(burst_only, "RR", 4), 5.67),
        ("SRTF  average waiting with arrivals",
         _average_waiting(arrivals, "SRTF"), 6.5),
        ("SJF   average waiting with arrivals",
         _average_waiting(arrivals, "SJF"), 7.75),
        ("PRIORITY average waiting (5 processes)",
         _average_waiting(priorities, "PRIORITY"), 8.2),
        ("FIFO    page faults, 3 frames", _faults(TEXTBOOK_PAGES, 3, "FIFO"), 15),
        ("LRU     page faults, 3 frames", _faults(TEXTBOOK_PAGES, 3, "LRU"), 12),
        ("OPTIMAL page faults, 3 frames", _faults(TEXTBOOK_PAGES, 3, "OPTIMAL"), 9),
        ("Belady: FIFO with 3 frames", _faults(BELADY_PAGES, 3, "FIFO"), 9),
        ("Belady: FIFO with 4 frames", _faults(BELADY_PAGES, 4, "FIFO"), 10),
        ("Address 1000, page size 256 -> (page, offset)", (page, offset), (3, 232)),
        ("Page 3 in frame 5 -> physical address",
         memory.physical_address(5, offset, 256), 1512),
        ("EAT with 80% TLB hits (ns)", round(eat_80), 140),
        ("EAT with 98% TLB hits (ns)", round(eat_98), 122),
        ("File system: create, re-open, read, delete", _file_system_round_trip(), True),
    ]


def run():
    """Run every check. Return (number passed, total, list of results)."""
    results = []
    for description, got, expected in checks():
        results.append((description, got, expected, got == expected))
    passed = sum(1 for result in results if result[3])
    return passed, len(results), results
