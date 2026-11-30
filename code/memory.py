"""
memory.py - The memory manager of esinos (paging, page replacement, TLB).

MAIN IDEA
---------
Same design as the scheduler: ONE simulation loop (the function simulate)
for ALL page replacement algorithms. For every page that the program asks
for, the loop does the same thing a real MMU does:

    1. look in the TLB (a tiny, very fast cache)        -> TLB hit
    2. otherwise look in the page table                 -> TLB miss
    3. otherwise the page is not in memory              -> PAGE FAULT
         - a frame is free      : load the page into it
         - memory is full       : choose a victim, evict it, load the page

What changes between FIFO, LRU and OPTIMAL is only the function
choose_victim, which answers one question: "which page do we throw out?"

Vocabulary
    page   : a fixed-size piece of the program's LOGICAL address space
    frame  : a fixed-size piece of PHYSICAL memory (same size as a page)
    page table : for each page in memory, the frame that holds it

This file never prints anything: it returns data and the menus display it.
"""

POLICIES = ["FIFO", "LRU", "OPTIMAL"]


# --------------------------------------------------------------------------
# Address translation: logical address -> physical address
# --------------------------------------------------------------------------

def split_address(address, page_size):
    """Cut a logical address into (page number, offset inside the page)."""
    return address // page_size, address % page_size


def physical_address(frame, offset, page_size):
    """Rebuild the physical address: the offset is kept, the page number
    is replaced by the frame number."""
    return frame * page_size + offset


# --------------------------------------------------------------------------
# The rule: which page leaves memory?
# --------------------------------------------------------------------------

def choose_victim(policy, in_memory, loaded_at, last_used, future):
    """Return (victim page, explanation).

    in_memory : pages currently in the frames
    loaded_at : loaded_at[page] = time at which the page entered memory
    last_used : last_used[page] = time of its most recent use
    future    : the pages that will be requested after this one
    """
    if policy == "FIFO":
        # First In, First Out: the page that entered memory first.
        victim = min(in_memory, key=lambda page: loaded_at[page])
        why = "FIFO: page %d is the oldest in memory (loaded at t=%d)" % (
            victim, loaded_at[victim])

    elif policy == "LRU":
        # Least Recently Used: the page nobody has touched for the longest.
        victim = min(in_memory, key=lambda page: last_used[page])
        why = "LRU: page %d was used longest ago (last use at t=%d)" % (
            victim, last_used[victim])

    else:
        # OPTIMAL: the page whose next use is the farthest in the future.
        # It needs to know the future, so no real system can do it: it is
        # the perfect score that the other algorithms are compared to.
        victim = max(in_memory, key=lambda page: next_use(page, future))
        distance = next_use(victim, future)
        if distance == float("inf"):
            why = "OPTIMAL: page %d is never used again" % victim
        else:
            why = "OPTIMAL: page %d is the one needed latest (in %d steps)" % (
                victim, distance + 1)

    return victim, why


def next_use(page, future):
    """Number of steps before `page` is requested again (infinity if never)."""
    if page in future:
        return future.index(page)
    return float("inf")


# --------------------------------------------------------------------------
# The simulation loop
# --------------------------------------------------------------------------

def simulate(pages, n_frames, policy, tlb_size=0):
    """Replay a list of page requests and return what happened at each step.

    pages    : the reference string, for example [7, 0, 1, 2, 0, 3]
    n_frames : number of frames of physical memory
    policy   : "FIFO", "LRU" or "OPTIMAL"
    tlb_size : number of entries of the TLB (0 = no TLB)
    """
    frames = [None] * n_frames  # frames[f] = page stored in frame f
    page_table = {}             # page -> frame, only for pages in memory
    tlb = {}                    # page -> frame, at most tlb_size entries
    loaded_at = {}              # used by FIFO
    last_used = {}              # used by LRU
    steps = []

    for index, page in enumerate(pages):
        time = index + 1
        tlb_hit = page in tlb
        fault = page not in page_table
        victim = None

        if tlb_hit:
            # 1. Fastest case: the TLB already knows the frame.
            frame = tlb[page]
            why = "TLB hit: frame %d found without the page table" % frame

        elif not fault:
            # 2. The page is in memory, the page table gives its frame.
            frame = page_table[page]
            why = "page %d is already in frame %d" % (page, frame)

        else:
            # 3. Page fault: the page must be loaded from the disk.
            if None in frames:
                frame = frames.index(None)
                why = "page fault: frame %d is free" % frame
            else:
                victim, why = choose_victim(
                    policy, frames, loaded_at, last_used, pages[index + 1:])
                frame = page_table.pop(victim)   # the victim leaves memory
                tlb.pop(victim, None)            # ...and the TLB forgets it
            frames[frame] = page
            page_table[page] = frame
            loaded_at[page] = time

        last_used[page] = time

        # Keep the translation in the TLB for next time. When the TLB is
        # full, its oldest entry is dropped (a dict keeps insertion order).
        if tlb_size > 0 and not tlb_hit:
            if len(tlb) == tlb_size:
                del tlb[next(iter(tlb))]
            tlb[page] = frame

        steps.append({
            "time": time, "page": page, "frame": frame,
            "fault": fault, "tlb_hit": tlb_hit, "victim": victim,
            "why": why,
            "frames": list(frames),     # copies: a photo of this moment
            "tlb": list(tlb),
        })

    total = len(pages)
    faults = sum(1 for step in steps if step["fault"])
    tlb_hits = sum(1 for step in steps if step["tlb_hit"])
    return {
        "policy": policy,
        "n_frames": n_frames,
        "tlb_size": tlb_size,
        "steps": steps,
        "faults": faults,
        "hits": total - faults,
        "fault_rate": faults / total if total else 0.0,
        "tlb_hits": tlb_hits,
        "tlb_hit_rate": tlb_hits / total if total else 0.0,
        "page_table": dict(page_table),
    }


def frame_sweep(pages, max_frames):
    """Count the page faults of every policy for 1, 2, ... max_frames frames.

    Used to show Belady's anomaly: with FIFO, MORE frames can sometimes
    cause MORE page faults. Returns rows like {"frames": 3, "FIFO": 9, ...}.
    """
    rows = []
    for n_frames in range(1, max_frames + 1):
        row = {"frames": n_frames}
        for policy in POLICIES:
            row[policy] = simulate(pages, n_frames, policy)["faults"]
        rows.append(row)
    return rows


# --------------------------------------------------------------------------
# EAT: Effective Access Time
# --------------------------------------------------------------------------

def effective_access_time(tlb_hit_rate, fault_rate,
                          tlb_time=20, memory_time=100, fault_time=8000000):
    """Average time of one memory access, in nanoseconds.

    Without a page fault, an access costs:
        TLB hit  : tlb_time + memory_time          (1 memory access)
        TLB miss : tlb_time + 2 * memory_time      (page table + the data)

        EAT_tlb = a * (e + m) + (1 - a) * (e + 2m)       a = TLB hit rate

    A page fault costs fault_time (the disk is about 100 000 times slower):

        EAT     = (1 - p) * EAT_tlb + p * fault_time     p = page fault rate

    Returns (EAT_tlb, EAT).
    """
    hit_cost = tlb_time + memory_time
    miss_cost = tlb_time + 2 * memory_time
    eat_tlb = tlb_hit_rate * hit_cost + (1 - tlb_hit_rate) * miss_cost
    eat = (1 - fault_rate) * eat_tlb + fault_rate * fault_time
    return eat_tlb, eat


# --------------------------------------------------------------------------
# Reading a reference string written as text
# --------------------------------------------------------------------------

def parse_numbers(text):
    """Turn "7 0 1, 2" into [7, 0, 1, 2]. Lines starting with # are ignored."""
    numbers = []
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("#"):
            continue
        for word in line.replace(",", " ").split():
            try:
                number = int(word)
            except ValueError:
                raise ValueError("'" + word + "' is not a whole number")
            if number < 0:
                raise ValueError("negative numbers are not allowed")
            numbers.append(number)
    if not numbers:
        raise ValueError("no number found")
    return numbers
