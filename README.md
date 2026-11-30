# esinos — a simulated operating system kernel

Semester project, *Operating Systems* (Pr. Ilias Tougui), UIR / ESIN — Project 4.

## Team

| Member | Part | Files |
|---|---|---|
| Ziad | esinos: boot, integrated menu, display, self-test | `esinos.py`, `menus.py`, `ui.py`, `selftest.py`, `tests/`, `data/` |
| Amjad | CPU scheduler | `scheduler.py` |
| Chennouf | Memory manager | `memory.py` |
| Ali Gsimi | File system | `filesystem.py` |

esinos is a small operating system that runs **inside a terminal**, in user space.
It simulates the three jobs of a kernel that we studied in the course:

| Part | What it does |
|---|---|
| **CPU scheduler** | FCFS, SJF, Round Robin, Priority (plus the preemptive versions SRTF and Priority-P), Gantt chart, average waiting / turnaround / response times |
| **Memory manager** | Paging, logical → physical address translation, FIFO / LRU / OPTIMAL page replacement, TLB, Effective Access Time (EAT) |
| **File system** (bonus) | Inode-based allocation on a disk file: create, read, delete, inode table, block map |
| **Integrated menu** | One program, one menu, one guided demo |

## What makes it different

1. **It explains itself.** Every decision is printed with its reason:
   `t=2  quantum of 2 used up: P1 goes to the back of the queue`,
   `FIFO: page 7 is the oldest in memory (loaded at t=1)`.
2. **One loop, small rules.** The scheduler has a single simulation loop for all
   six algorithms; the memory manager has a single loop for all three policies.
   An algorithm is only a small rule plugged into the loop, so the code is short
   and the algorithms are easy to compare.
3. **It checks itself at boot.** Like the power-on self-test of a real computer,
   esinos replays 16 exercises with known answers (most from Silberschatz,
   *Operating System Concepts*) every time it starts.
4. **The three parts are connected.** The scheduler and the memory manager can
   load their workloads from files stored on the esinos file system.
5. **It goes one step further than the brief:** Round Robin quantum explorer,
   automatic detection of Belady's anomaly, context-switch counter.

## Requirements

- Python 3 — standard library only, nothing to install.
- Tested with Python 3.14 on Ubuntu (WSL) and on Windows 11.

## How to run

```bash
git clone https://github.com/Amjad-aitmh/esinos.git
cd esinos/code
python3 esinos.py
```

On Windows, use `python esinos.py`.

| Command | Effect |
|---|---|
| `python3 esinos.py` | Boot esinos and open the main menu |
| `python3 esinos.py --demo` | Boot, then play the guided demo (the three parts in order) |
| `python3 esinos.py --selftest` | Only run the 16 self-test checks and show the details |
| `python3 esinos.py --no-pause` | Never wait for the Enter key (useful to save the output in a file) |
| `python3 esinos.py --no-color` | Plain text without colors |
| `python3 -m unittest discover tests` | Run the same checks with unittest (from `code/`) |

Options can be combined: `python3 esinos.py --demo --no-pause --no-color > output.txt`

## A quick tour

```
 [  OK  ] Self-test: 16/16 answers match the textbook
 [  OK  ] Disk mounted: data/esinos.img (2 files)
 [  OK  ] CPU scheduler ready: FCFS, SJF, SRTF, RR, PRIORITY, PRIORITY-P
 [  OK  ] Memory manager ready: FIFO, LRU, OPTIMAL + TLB

=== ESINOS - MAIN MENU ===
  1. CPU scheduler      (FCFS, SJF, RR, Priority, Gantt chart)
  2. Memory manager     (paging, FIFO, LRU, OPTIMAL, TLB, EAT)
  3. File system        (inodes on a disk file)
  4. Guided demo        (the three parts, step by step)
  5. Self-test          (compare with textbook answers)
  0. Shut down
```

### 1. CPU scheduler

- **Run one algorithm**: prints the story of every decision, the Gantt chart and
  the table of finish / turnaround / waiting / response times.
- **Compare all algorithms**: all Gantt charts one under the other, then a table
  with the best average waiting time highlighted.
- **Explore the Round Robin quantum**: shows how the quantum changes waiting
  time, response time and the number of context switches.
- **Change the processes**: three ready-made workloads, manual entry, or a file
  from the esinos disk.

```
 +----+----+----+----+----+----+----+----+----+----+----+----+------+
 | P1 | P2 | P3 | P1 | P4 | P2 | P3 | P1 | P4 | P3 | P1 | P4 |  P3  |
 +----+----+----+----+----+----+----+----+----+----+----+----+------+
 0    2    4    6    8    10   12   14   16   18   20   22   23     26
```

### 2. Memory manager

- **Run one algorithm step by step**: one line per page request with the
  contents of the frames, the TLB, HIT or FAULT, and the reason for the eviction.
  Then the EAT with the numbers plugged into the formula.
- **Compare FIFO / LRU / OPTIMAL** on the same reference string.
- **Try every number of frames**: flags Belady's anomaly when FIFO gets *more*
  faults with *more* frames.
- **Translate logical addresses**: shows page, offset, frame, physical address
  and whether the TLB, the page table or a page fault gave the answer.

```
 t  | Page | F0  | F1  | F2  | TLB   | Result | Why
  4 |    2 | [2] |  0  |  1  | {1,2} | FAULT  | FIFO: page 7 is the oldest in memory (loaded at t=1)
  5 |    0 |  2  |  0  |  1  | {2,0} | HIT    | page 0 is already in frame 1
```

### 3. File system

The disk is one ordinary file, `code/data/esinos.img` (4096 bytes = 64 blocks of 64
bytes). It is created automatically at the first boot.

```
 Inode | Type      | Size | Data blocks | Name (from the directory)
     0 | directory |   48 |           8 | / (root directory)
     1 | file      |   65 | 6 7         | procs.txt
     3 | file      |   85 | 10 11       | demo.txt

   0  S M I I I I # # D # # # . . . .      S superblock   M block map   I inode table
  16  . . . . . . . . . . . . . . . .      D directory    # file data   . free
```

Limits (chosen small on purpose, so everything fits on one screen): 16 inodes,
8 direct pointers per inode, so a file is at most 512 bytes; one flat root
directory; names of 1 to 14 characters.

## Input file formats

Processes — one per line, `pid arrival burst [priority]` (1 = most urgent):

```
# pid arrival burst priority
P1 0 8 2
P2 1 4 3
```

Reference string — page numbers separated by spaces or commas:

```
7 0 1 2 0 3 0 4 2 3 0 3
```

Examples are in `code/data/`. To use your own file: *File system → Import a
file from the real computer*, then *CPU scheduler → Change the processes → Load
a file from the esinos disk*.

## Project structure

```
esinos/
├── code/
│   ├── esinos.py        entry point: boot sequence + main menu
│   ├── scheduler.py     CPU scheduling logic (never prints)
│   ├── memory.py        paging, page replacement, TLB, EAT (never prints)
│   ├── filesystem.py    inode file system on a disk file (never prints)
│   ├── menus.py         the screens: ask, call the logic, display
│   ├── ui.py            terminal helpers: colors, tables, Gantt chart
│   ├── selftest.py      16 exercises with known answers
│   ├── data/            example workloads + the disk image (created at boot)
│   └── tests/           the self-test as a unittest suite
├── docs/
│   └── report.html      source of report.pdf
├── report.pdf
├── demo.mp4
└── README.md
```

The logic files (`scheduler.py`, `memory.py`, `filesystem.py`) only compute and
return data. Everything that is printed is in `menus.py` and `ui.py`. This
separation is what allows `selftest.py` to check the algorithms automatically.

## Conventions used by the simulation

- Time advances one unit at a time. A tie is always won by the process that has
  been in the ready queue the longest.
- Round Robin: when a process arrives at the exact moment a quantum ends, the
  new process enters the queue *before* the process that just lost the CPU.
- Priority: the smallest number is the most urgent.
- TLB replacement is FIFO; when a page is evicted from memory its TLB entry is
  removed too.
- EAT uses: TLB lookup 20 ns, memory access 100 ns, page fault 8 ms.
