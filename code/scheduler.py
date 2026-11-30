"""
scheduler.py - The CPU scheduler of esinos.

MAIN IDEA
---------
There is only ONE simulation loop (the function simulate) for ALL algorithms.
The loop moves the clock forward one unit of time at a time and, at each tick,
does the same five things:

    1. admit the processes that arrive now into the ready queue
    2. Round Robin only: take the CPU back if the quantum is used up
    3. preemptive algorithms only: take the CPU back if a better process waits
    4. if the CPU is free, pick the next process
    5. run the chosen process for one unit of time

What changes from one algorithm to another is only the RULE used to pick a
process (step 4) and whether the CPU can be taken back (steps 2 and 3).
Those differences are written in the small table ALGORITHMS below.

This file never prints anything: it returns data (a dictionary) and the
menus decide how to show it. That is why it can be tested automatically.
"""

# rule       : how the next process is picked from the ready queue
#                "queue"    -> the first one in the queue
#                "shortest" -> the one with the least CPU time left
#                "priority" -> the one with the smallest priority number
# preemptive : True if a newly arrived, better process can take the CPU away
ALGORITHMS = {
    "FCFS":       {"rule": "queue",    "preemptive": False,
                   "name": "First Come, First Served"},
    "SJF":        {"rule": "shortest", "preemptive": False,
                   "name": "Shortest Job First (non-preemptive)"},
    "SRTF":       {"rule": "shortest", "preemptive": True,
                   "name": "Shortest Remaining Time First (preemptive SJF)"},
    "RR":         {"rule": "queue",    "preemptive": False,
                   "name": "Round Robin (time quantum)"},
    "PRIORITY":   {"rule": "priority", "preemptive": False,
                   "name": "Priority (non-preemptive, 1 = most urgent)"},
    "PRIORITY-P": {"rule": "priority", "preemptive": True,
                   "name": "Priority (preemptive, 1 = most urgent)"},
}


class Process:
    """One process: what the user gives us + what the simulation fills in."""

    def __init__(self, pid, arrival, burst, priority=1):
        self.pid = pid              # name, for example "P1"
        self.arrival = arrival      # time at which it enters the ready queue
        self.burst = burst          # total CPU time it needs
        self.priority = priority    # smaller number = more urgent
        # Filled in by the simulation:
        self.remaining = burst      # CPU time still needed
        self.start = None           # first time it gets the CPU
        self.finish = None          # time at which it ends

    def copy(self):
        """A fresh copy, so one list can be reused for several simulations."""
        return Process(self.pid, self.arrival, self.burst, self.priority)


# --------------------------------------------------------------------------
# The rule: who goes next?
# --------------------------------------------------------------------------

def rank(process, rule):
    """Score of a process for a rule. The SMALLEST score is served first."""
    if rule == "shortest":
        return process.remaining
    if rule == "priority":
        return process.priority
    return 0    # "queue": everybody is equal, so the queue order decides


def pick(ready, rule):
    """Return the process of the ready queue that must run next.

    We keep the first process unless a later one is STRICTLY better,
    so a tie is always won by the process that has waited longest.
    """
    best = ready[0]
    for process in ready[1:]:
        if rank(process, rule) < rank(best, rule):
            best = process
    return best


# --------------------------------------------------------------------------
# The simulation loop
# --------------------------------------------------------------------------

def simulate(processes, algorithm, quantum=2):
    """Run one algorithm on a list of processes and return the results."""
    rule = ALGORITHMS[algorithm]["rule"]
    preemptive = ALGORITHMS[algorithm]["preemptive"]

    procs = [p.copy() for p in processes]
    incoming = sorted(procs, key=lambda p: p.arrival)   # not arrived yet
    ready = []          # the ready queue
    running = None      # the process that owns the CPU
    slice_used = 0      # time used by `running` since it got the CPU
    finished = 0
    timeline = []       # timeline[t] = pid running during [t, t+1), None = idle
    log = []            # (time, sentence): the story of every decision

    time = 0
    while finished < len(procs):

        # 1. New arrivals join the back of the ready queue.
        while incoming and incoming[0].arrival <= time:
            process = incoming.pop(0)
            ready.append(process)
            log.append((time, "%s arrives (burst %d, priority %d)"
                        % (process.pid, process.burst, process.priority)))

        # 2. Round Robin: the quantum is used up -> back of the queue.
        #    (If nobody else is waiting, the process simply continues.)
        if running and algorithm == "RR" and slice_used == quantum:
            if ready:
                log.append((time, "quantum of %d used up: %s goes to the back "
                            "of the queue" % (quantum, running.pid)))
                ready.append(running)
                running = None
            else:
                slice_used = 0

        # 3. Preemption: a waiting process is strictly better than the
        #    running one, so the CPU is taken away.
        if running and preemptive and ready:
            best = pick(ready, rule)
            if rank(best, rule) < rank(running, rule):
                log.append((time, "%s is preempted by %s"
                            % (running.pid, best.pid)))
                ready.append(running)
                running = None

        # 4. The CPU is free: pick the next process with the rule.
        if running is None and ready:
            running = pick(ready, rule)
            ready.remove(running)
            slice_used = 0
            if running.start is None:
                running.start = time
            log.append((time, "CPU -> %s (%s)"
                        % (running.pid, _reason(running, rule))))

        # 5. Run for one unit of time (or stay idle if nobody is ready).
        if running is None:
            timeline.append(None)
        else:
            timeline.append(running.pid)
            running.remaining -= 1
            slice_used += 1
            if running.remaining == 0:
                running.finish = time + 1
                log.append((time + 1, "%s finishes" % running.pid))
                running = None
                finished += 1

        time += 1

    return _results(algorithm, quantum, procs, timeline, log)


def _reason(process, rule):
    """A short sentence that explains why this process was picked."""
    if rule == "shortest":
        return "shortest: %d left" % process.remaining
    if rule == "priority":
        return "most urgent: priority %d" % process.priority
    return "first in the queue"


# --------------------------------------------------------------------------
# Results
# --------------------------------------------------------------------------

def segments(timeline):
    """Group equal neighbours to get the blocks of the Gantt chart.

    ["A", "A", "B", None]  ->  [("A", 0, 2), ("B", 2, 3), (None, 3, 4)]
    """
    blocks = []
    for time, pid in enumerate(timeline):
        if blocks and blocks[-1][0] == pid:
            blocks[-1] = (pid, blocks[-1][1], time + 1)   # extend the block
        else:
            blocks.append((pid, time, time + 1))          # start a new block
    return blocks


def _results(algorithm, quantum, procs, timeline, log):
    """Compute the classic metrics from the finish times.

    turnaround = finish - arrival     (total time spent in the system)
    waiting    = turnaround - burst   (time spent in the ready queue)
    response   = start - arrival      (delay before the first CPU access)
    """
    rows = []
    for p in sorted(procs, key=lambda p: (len(p.pid), p.pid)):
        turnaround = p.finish - p.arrival
        rows.append({
            "pid": p.pid, "arrival": p.arrival, "burst": p.burst,
            "priority": p.priority, "start": p.start, "finish": p.finish,
            "turnaround": turnaround,
            "waiting": turnaround - p.burst,
            "response": p.start - p.arrival,
        })

    # A context switch = the CPU goes from one process to a different one.
    work = [block for block in segments(timeline) if block[0] is not None]
    count = len(rows)
    return {
        "algorithm": algorithm,
        "quantum": quantum,
        "timeline": timeline,
        "segments": segments(timeline),
        "log": log,
        "rows": rows,
        "avg_waiting": sum(r["waiting"] for r in rows) / count,
        "avg_turnaround": sum(r["turnaround"] for r in rows) / count,
        "avg_response": sum(r["response"] for r in rows) / count,
        "switches": len(work) - 1,
    }


# --------------------------------------------------------------------------
# Reading a workload written as text
# --------------------------------------------------------------------------

def parse_processes(text):
    """Turn text into a list of Process objects.

    One process per line:   pid arrival burst [priority]
    Empty lines and lines starting with # are ignored. Example:

        # pid arrival burst priority
        P1 0 8 3
        P2 1 4 1
    """
    processes = []
    for line in text.splitlines():
        line = line.strip()
        if line == "" or line.startswith("#"):
            continue
        parts = line.replace(",", " ").split()
        if len(parts) not in (3, 4):
            raise ValueError("expected 'pid arrival burst [priority]', got: "
                             + line)
        try:
            numbers = [int(part) for part in parts[1:]]
        except ValueError:
            raise ValueError("arrival, burst and priority must be whole "
                             "numbers: " + line)
        pid, arrival, burst = parts[0], numbers[0], numbers[1]
        priority = numbers[2] if len(numbers) == 3 else 1
        if arrival < 0 or burst < 1:
            raise ValueError("arrival must be >= 0 and burst >= 1: " + line)
        if pid in [p.pid for p in processes]:
            raise ValueError("the pid " + pid + " is used twice")
        processes.append(Process(pid, arrival, burst, priority))
    if not processes:
        raise ValueError("no process found")
    return processes


def to_text(processes):
    """The opposite of parse_processes (used to save a workload in a file)."""
    lines = ["# pid arrival burst priority"]
    for p in processes:
        lines.append("%s %d %d %d" % (p.pid, p.arrival, p.burst, p.priority))
    return "\n".join(lines) + "\n"
