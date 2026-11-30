"""
menus.py - The screens of esinos.

This file is the bridge between the user and the three subsystems:
it asks questions (with ui.py), calls the logic (scheduler.py, memory.py,
filesystem.py) and displays the answers. It contains no algorithm.
"""

import os

import filesystem
import memory
import scheduler
import selftest
import ui
from scheduler import Process

# Ready-made workloads, so a demo can start in one key press.
PROCESS_PRESETS = {
    "1": ("Mixed arrivals and priorities (default)",
          [Process("P1", 0, 8, 2), Process("P2", 1, 4, 3),
           Process("P3", 2, 9, 1), Process("P4", 3, 5, 4)]),
    "2": ("Convoy effect: one long job in front (textbook)",
          [Process("P1", 0, 24, 2), Process("P2", 0, 3, 1),
           Process("P3", 0, 3, 3)]),
    "3": ("With an idle CPU gap",
          [Process("P1", 0, 3, 2), Process("P2", 6, 4, 1),
           Process("P3", 7, 2, 3)]),
}
PAGE_PRESETS = {
    "1": ("Textbook string, 20 requests (default)", selftest.TEXTBOOK_PAGES),
    "2": ("Belady's anomaly string", selftest.BELADY_PAGES),
}


class State:
    """Everything the user has set up so far. One object shared by all
    screens, so the scheduler and the memory manager can use the disk."""

    def __init__(self, fs):
        self.fs = fs                                    # the mounted disk
        self.processes = PROCESS_PRESETS["1"][1]
        self.quantum = 2
        self.pages = list(selftest.TEXTBOOK_PAGES)
        self.n_frames = 3
        self.tlb_size = 2
        self.page_size = 256


# ==========================================================================
# 1. CPU scheduler
# ==========================================================================

def scheduler_menu(state):
    while True:
        show_processes(state)
        choice = ui.menu("CPU SCHEDULER", [
            ("1", "Run one algorithm (Gantt chart + step-by-step story)"),
            ("2", "Compare all algorithms on this workload"),
            ("3", "Explore the Round Robin quantum"),
            ("4", "Change the processes"),
            ("0", "Back"),
        ])
        if choice == "1":
            name = choose_algorithm()
            if name == "RR":
                state.quantum = ui.ask_int("Time quantum", state.quantum, 1)
            result = scheduler.simulate(state.processes, name, state.quantum)
            show_schedule(result, story=True)
            ui.pause()
        elif choice == "2":
            state.quantum = ui.ask_int("Time quantum for RR", state.quantum, 1)
            compare_schedulers(state)
            ui.pause()
        elif choice == "3":
            explore_quantum(state)
            ui.pause()
        elif choice == "4":
            change_processes(state)
        else:
            return


def show_processes(state):
    ui.title("Current processes")
    ui.table(["PID", "Arrival", "Burst", "Priority"],
             [[p.pid, p.arrival, p.burst, p.priority] for p in state.processes])


def choose_algorithm():
    names = list(scheduler.ALGORITHMS)
    options = []
    for number, name in enumerate(names, start=1):
        options.append((str(number), name.ljust(10) + " "
                        + scheduler.ALGORITHMS[name]["name"]))
    return names[int(ui.menu("Which algorithm?", options)) - 1]


def show_schedule(result, story=False):
    """Display one simulation: the story, the Gantt chart and the metrics."""
    name = result["algorithm"]
    heading = name + " - " + scheduler.ALGORITHMS[name]["name"]
    if name == "RR":
        heading += ", quantum = %d" % result["quantum"]
    ui.title(heading)

    if story:
        print(ui.bold(" What happened, and why:"))
        for time, sentence in result["log"]:
            print("   t=%-3d %s" % (time, sentence))
        print()

    ui.gantt(result["segments"])
    print()
    ui.table(
        ["PID", "Arrival", "Burst", "Finish", "Turnaround", "Waiting", "Response"],
        [[r["pid"], r["arrival"], r["burst"], r["finish"],
          r["turnaround"], r["waiting"], r["response"]] for r in result["rows"]])
    print()
    print(" turnaround = finish - arrival      waiting = turnaround - burst")
    print(ui.bold(" Average waiting time    : %.2f" % result["avg_waiting"]))
    print(ui.bold(" Average turnaround time : %.2f" % result["avg_turnaround"]))
    print(" Average response time   : %.2f" % result["avg_response"])
    print(" Context switches        : %d" % result["switches"])


def compare_schedulers(state, names=None):
    """Run several algorithms on the same processes, side by side."""
    names = names or list(scheduler.ALGORITHMS)
    results = [scheduler.simulate(state.processes, name, state.quantum)
               for name in names]

    ui.title("Same processes, different algorithms")
    for result in results:
        label = result["algorithm"]
        if label == "RR":
            label += " (quantum %d)" % result["quantum"]
        print(ui.bold(" " + label))
        ui.gantt(result["segments"])

    best = min(range(len(results)), key=lambda i: results[i]["avg_waiting"])
    longest = max(r["avg_waiting"] for r in results)
    print()
    ui.table(
        ["Algorithm", "Avg waiting", "Avg turnaround", "Avg response",
         "Switches", "Waiting time"],
        [[r["algorithm"], "%.2f" % r["avg_waiting"],
          "%.2f" % r["avg_turnaround"], "%.2f" % r["avg_response"],
          r["switches"], ui.bar(r["avg_waiting"], longest, 24)]
         for r in results],
        highlight=best)
    print()
    print(" Shortest average waiting time: "
          + ui.green(results[best]["algorithm"]))


def explore_quantum(state):
    """Show how the quantum changes Round Robin."""
    longest_burst = max(p.burst for p in state.processes)
    fcfs = scheduler.simulate(state.processes, "FCFS")
    rows = []
    for quantum in range(1, longest_burst + 1):
        result = scheduler.simulate(state.processes, "RR", quantum)
        rows.append([quantum, "%.2f" % result["avg_waiting"],
                     "%.2f" % result["avg_response"], result["switches"]])
    ui.title("Round Robin: effect of the quantum")
    ui.table(["Quantum", "Avg waiting", "Avg response", "Switches"], rows)
    print()
    print(" Small quantum : quick first response, but many context switches.")
    print(" Large quantum : few switches. From quantum = %d (the longest burst)"
          % longest_burst)
    print(" Round Robin behaves exactly like FCFS (average waiting %.2f)."
          % fcfs["avg_waiting"])


def change_processes(state):
    options = [(key, label) for key, (label, _) in PROCESS_PRESETS.items()]
    options += [("4", "Type the processes by hand"),
                ("5", "Load a file from the esinos disk"),
                ("6", "Save the current processes to the esinos disk"),
                ("0", "Cancel")]
    choice = ui.menu("Change the processes", options)
    try:
        if choice in PROCESS_PRESETS:
            state.processes = PROCESS_PRESETS[choice][1]
        elif choice == "4":
            count = ui.ask_int("How many processes", 3, 1, 12)
            print(" For each process type: arrival burst priority"
                  "   (example: 0 5 1)")
            lines = []
            for number in range(1, count + 1):
                lines.append("P%d %s" % (number, ui.ask("  P%d" % number)))
            state.processes = scheduler.parse_processes("\n".join(lines))
        elif choice == "5":
            name = choose_file(state)
            if name:
                state.processes = scheduler.parse_processes(state.fs.read(name))
        elif choice == "6":
            name = ui.ask("File name", "myprocs.txt")
            state.fs.create(name, scheduler.to_text(state.processes))
            print(ui.green(" Saved on the esinos disk as " + name))
    except (ValueError, filesystem.FSError) as error:
        print(ui.red(" Error: " + str(error)))
        ui.pause()


# ==========================================================================
# 2. Memory manager
# ==========================================================================

def memory_menu(state):
    while True:
        show_memory_settings(state)
        choice = ui.menu("MEMORY MANAGER", [
            ("1", "Run one algorithm step by step"),
            ("2", "Compare FIFO / LRU / OPTIMAL"),
            ("3", "Try every number of frames (Belady's anomaly)"),
            ("4", "Translate logical addresses to physical addresses"),
            ("5", "Change the settings"),
            ("0", "Back"),
        ])
        if choice == "1":
            options = [(str(i), p) for i, p in enumerate(memory.POLICIES, 1)]
            policy = memory.POLICIES[int(ui.menu("Which algorithm?", options)) - 1]
            slow = ui.ask_yes_no("Press Enter between steps", False)
            result = memory.simulate(state.pages, state.n_frames, policy,
                                     state.tlb_size)
            show_paging(result, step_by_step=slow)
            show_eat(result)
            ui.pause()
        elif choice == "2":
            compare_policies(state)
            ui.pause()
        elif choice == "3":
            show_frame_sweep(state)
            ui.pause()
        elif choice == "4":
            translate_addresses(state)
            ui.pause()
        elif choice == "5":
            change_memory_settings(state)
        else:
            return


def show_memory_settings(state):
    ui.title("Current memory settings")
    print(" Reference string : " + " ".join(str(p) for p in state.pages))
    print(" Frames           : %d" % state.n_frames)
    print(" TLB entries      : %d%s" % (
        state.tlb_size, "" if state.tlb_size else "  (TLB switched off)"))
    print(" Page size        : %d bytes" % state.page_size)


def show_paging(result, step_by_step=False):
    """Display a paging simulation, one line per page request."""
    ui.title("%s with %d frames" % (result["policy"], result["n_frames"]))
    use_tlb = result["tlb_size"] > 0

    headers = ["t", "Page"] + ["F%d" % f for f in range(result["n_frames"])]
    if use_tlb:
        headers.append("TLB")
    headers += ["Result", "Why"]

    rows = []
    for step in result["steps"]:
        row = [step["time"], step["page"]]
        for frame, page in enumerate(step["frames"]):
            if page is None:
                row.append(" - ")
            elif step["fault"] and frame == step["frame"]:
                row.append("[%d]" % page)         # the page just loaded
            else:
                row.append(" %d " % page)
        if use_tlb:
            row.append("{" + ",".join(str(page) for page in step["tlb"]) + "}")
        row.append("FAULT" if step["fault"] else "HIT")
        row.append(step["why"])
        rows.append(row)

    ui.table(headers, rows, words={"FAULT": ui.red, "HIT": ui.green},
             step_by_step=step_by_step)
    print()
    total = len(result["steps"])
    print(ui.bold(" Page faults : %d / %d  (%.0f%%)"
                  % (result["faults"], total, 100 * result["fault_rate"])))
    print(" Page hits   : %d / %d" % (result["hits"], total))
    print(" [n] = page just loaded in that frame")


def show_eat(result):
    """Display the Effective Access Time, with the numbers plugged in."""
    if result["tlb_size"] == 0:
        return
    a = result["tlb_hit_rate"]
    p = result["fault_rate"]
    eat_tlb, eat = memory.effective_access_time(a, p)
    total = len(result["steps"])
    ui.title("TLB and Effective Access Time (EAT)")
    print(" TLB hits : %d / %d   ->  hit rate a = %.2f"
          % (result["tlb_hits"], total, a))
    print(" Times    : TLB lookup e = 20 ns, memory access m = 100 ns,")
    print("            page fault = 8 ms = 8 000 000 ns")
    print()
    print(" EAT (TLB)   = a(e + m) + (1 - a)(e + 2m)")
    print("             = %.2f x 120 + %.2f x 220 = %s"
          % (a, 1 - a, ui.bold("%.1f ns" % eat_tlb)))
    print(" EAT (total) = (1 - p) x EAT(TLB) + p x fault time    with p = %.2f"
          % p)
    print("             = %.2f x %.1f + %.2f x 8 000 000 = %s"
          % (1 - p, eat_tlb, p, ui.bold("%.2f ms" % (eat / 1000000))))
    print(" One page fault costs as much as about 40 000 normal accesses:")
    print(" this is why fewer page faults matter so much.")


def compare_policies(state):
    """FIFO, LRU and OPTIMAL on the same reference string."""
    results = [memory.simulate(state.pages, state.n_frames, policy)
               for policy in memory.POLICIES]
    width = max(len(str(page)) for page in state.pages)

    ui.title("Same reference string, %d frames" % state.n_frames)
    print(" " + "pages".ljust(8) + ": "
          + " ".join(str(page).rjust(width) for page in state.pages))
    for result in results:
        marks = []
        for step in result["steps"]:
            mark = "F" if step["fault"] else "."
            marks.append(mark.rjust(width))
        line = " ".join(marks).replace("F", ui.red("F"))
        print(" " + result["policy"].ljust(8) + ": " + line)
    print(" (F = page fault, . = hit)")
    print()

    best = min(range(len(results)), key=lambda i: results[i]["faults"])
    most = max(r["faults"] for r in results)
    ui.table(["Algorithm", "Faults", "Hits", "Fault rate", ""],
             [[r["policy"], r["faults"], r["hits"],
               "%.0f%%" % (100 * r["fault_rate"]), ui.bar(r["faults"], most, 24)]
              for r in results],
             highlight=best)
    print()
    print(" OPTIMAL is the lower limit: it looks at the future, so it cannot")
    print(" be built in a real system. LRU guesses the future from the past.")


def show_frame_sweep(state):
    """Page faults for 1, 2, 3... frames, and detection of Belady's anomaly."""
    distinct = len(set(state.pages))
    rows = memory.frame_sweep(state.pages, distinct)
    table_rows = []
    anomalies = []
    for index, row in enumerate(rows):
        note = ""
        if index > 0 and row["FIFO"] > rows[index - 1]["FIFO"]:
            note = "<- more frames, MORE faults with FIFO"
            anomalies.append(row["frames"])
        table_rows.append([row["frames"], row["FIFO"], row["LRU"],
                           row["OPTIMAL"], note])
    ui.title("Page faults for every number of frames")
    ui.table(["Frames", "FIFO", "LRU", "OPTIMAL", "Note"], table_rows,
             words={"<- more frames, MORE faults with FIFO": ui.yellow})
    print()
    if anomalies:
        print(ui.yellow(" Belady's anomaly found with FIFO at %s frames."
                        % ", ".join(str(n) for n in anomalies)))
        print(" LRU and OPTIMAL never do this: more frames never hurts them.")
    else:
        print(" No Belady anomaly with this string (try preset 2 in settings).")


def translate_addresses(state):
    """Follow logical addresses through the TLB, the page table and memory."""
    print(" Page size is %d bytes. Type logical addresses (decimal)."
          % state.page_size)
    text = ui.ask("Addresses", "1000 1010 300 4200 310 9000 1020 320")
    try:
        addresses = memory.parse_numbers(text)
    except ValueError as error:
        print(ui.red(" Error: " + str(error)))
        return

    # Each address is cut into (page, offset); the pages go through the
    # same simulation as before; the frame found gives the physical address.
    parts = [memory.split_address(a, state.page_size) for a in addresses]
    result = memory.simulate([page for page, _ in parts], state.n_frames,
                             "LRU", state.tlb_size)
    rows = []
    for address, (page, offset), step in zip(addresses, parts, result["steps"]):
        if step["tlb_hit"]:
            how = "TLB hit"
        elif step["fault"]:
            how = "PAGE FAULT"
        else:
            how = "page table"
        rows.append([address, page, offset, step["frame"],
                     memory.physical_address(step["frame"], offset,
                                             state.page_size), how])
    ui.title("Logical -> physical (LRU, %d frames)" % state.n_frames)
    ui.table(["Logical", "Page", "Offset", "Frame", "Physical", "Found by"],
             rows, words={"PAGE FAULT": ui.red, "TLB hit": ui.green})
    print()
    print(" page     = logical // %d        offset = logical %% %d"
          % (state.page_size, state.page_size))
    print(" physical = frame x %d + offset   (the offset never changes)"
          % state.page_size)


def change_memory_settings(state):
    options = [(key, label) for key, (label, _) in PAGE_PRESETS.items()]
    options += [("3", "Type a reference string by hand"),
                ("4", "Load a reference string from the esinos disk"),
                ("5", "Change frames / TLB entries / page size"),
                ("0", "Cancel")]
    choice = ui.menu("Change the memory settings", options)
    try:
        if choice in PAGE_PRESETS:
            state.pages = list(PAGE_PRESETS[choice][1])
        elif choice == "3":
            state.pages = memory.parse_numbers(
                ui.ask("Page numbers separated by spaces"))
        elif choice == "4":
            name = choose_file(state)
            if name:
                state.pages = memory.parse_numbers(state.fs.read(name))
        elif choice == "5":
            state.n_frames = ui.ask_int("Number of frames", state.n_frames, 1, 16)
            state.tlb_size = ui.ask_int("TLB entries (0 = no TLB)",
                                        state.tlb_size, 0, 16)
            state.page_size = ui.ask_int("Page size in bytes",
                                         state.page_size, 1, 65536)
    except (ValueError, filesystem.FSError) as error:
        print(ui.red(" Error: " + str(error)))
        ui.pause()


# ==========================================================================
# 3. File system
# ==========================================================================

def filesystem_menu(state):
    while True:
        show_files(state)
        choice = ui.menu("FILE SYSTEM  (disk: "
                         + os.path.basename(state.fs.path) + ")", [
            ("1", "Create a file"),
            ("2", "Read a file"),
            ("3", "Delete a file"),
            ("4", "Show the inode table and the block map"),
            ("5", "Import a file from the real computer"),
            ("6", "Format the disk (erase everything)"),
            ("0", "Back"),
        ])
        try:
            if choice == "1":
                name = ui.ask("File name")
                print(" Type the contents. Finish with an empty line.")
                lines = []
                while True:
                    line = input("  > ")
                    if line == "":
                        break
                    lines.append(line)
                state.fs.create(name, "\n".join(lines) + "\n")
                print(ui.green(" File created."))
            elif choice == "2":
                name = choose_file(state)
                if name:
                    ui.title("Contents of " + name)
                    print(state.fs.read(name))
            elif choice == "3":
                name = choose_file(state)
                if name:
                    state.fs.delete(name)
                    print(ui.green(" File deleted: its inode and its blocks "
                                   "are free again."))
            elif choice == "4":
                show_inodes(state)
            elif choice == "5":
                sample = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                      "data", "processes.txt")
                path = ui.ask("Path of the file on your computer", sample)
                with open(path, "r", encoding="utf-8") as host_file:
                    text = host_file.read()
                name = ui.ask("Name on the esinos disk",
                              path.replace("\\", "/").split("/")[-1][:14])
                state.fs.create(name, text)
                print(ui.green(" Imported."))
            elif choice == "6":
                if ui.ask_yes_no("Really erase the whole esinos disk", False):
                    state.fs.format()
                    print(ui.green(" Disk formatted."))
            else:
                return
        except (filesystem.FSError, OSError, UnicodeError) as error:
            print(ui.red(" Error: " + str(error)))
        if choice != "0":
            ui.pause()


def show_files(state):
    ui.title("Files on the esinos disk")
    files = state.fs.list_files()
    if files:
        ui.table(["Name", "Inode", "Size (bytes)"], files)
    else:
        print(" (the disk is empty)")
    print(" Free blocks: %d of %d"
          % (state.fs.free_blocks(),
             filesystem.NUM_BLOCKS - filesystem.DATA_START))


def choose_file(state):
    """Ask for a file name; return None if the user gives up."""
    names = [name for name, _, _ in state.fs.list_files()]
    if not names:
        print(ui.red(" The esinos disk is empty."))
        return None
    print(" Files: " + "  ".join(names))
    name = ui.ask("File name", names[0])
    if name not in names:
        print(ui.red(" No file named '" + name + "'."))
        return None
    return name


def show_inodes(state):
    """Display the inode table, the directory and the map of the blocks."""
    names = {number: name for name, number, _ in state.fs.list_files()}
    names[filesystem.ROOT_INODE] = "/ (root directory)"

    ui.title("Inode table")
    ui.table(["Inode", "Type", "Size", "Data blocks", "Name (from the directory)"],
             [[number, kind, size, " ".join(str(b) for b in blocks) or "-",
               names.get(number, "?")]
              for number, kind, size, blocks in state.fs.inode_table()])
    print(" The name is NOT stored in the inode: it comes from the root")
    print(" directory, which is the file of inode 0.")

    ui.title("Block map (%d blocks of %d bytes)"
             % (filesystem.NUM_BLOCKS, filesystem.BLOCK_SIZE))
    letters = state.fs.block_map()
    for start in range(0, len(letters), 16):
        print("  %2d  %s" % (start, " ".join(letters[start:start + 16])))
    print()
    print("  S superblock   M block map   I inode table")
    print("  D directory    # file data   . free")


# ==========================================================================
# 4. Guided demo: the three parts in the order of the oral defense
# ==========================================================================

def guided_demo(state):
    """Play the whole defense scenario, one screen at a time."""
    # --- Part 1: scheduler ---
    state.processes = PROCESS_PRESETS["1"][1]
    state.quantum = 2
    show_processes(state)
    ui.pause()
    for name in ["FCFS", "SJF", "RR"]:
        show_schedule(scheduler.simulate(state.processes, name, state.quantum),
                      story=True)
        ui.pause()
    compare_schedulers(state)
    ui.pause()

    # --- Part 2: memory ---
    state.pages = list(selftest.TEXTBOOK_PAGES)
    state.n_frames, state.tlb_size = 3, 2
    show_memory_settings(state)
    ui.pause()
    fifo = memory.simulate(state.pages, state.n_frames, "FIFO", state.tlb_size)
    show_paging(fifo, step_by_step=True)
    ui.pause()
    lru = memory.simulate(state.pages, state.n_frames, "LRU", state.tlb_size)
    show_paging(lru)
    show_eat(lru)
    ui.pause()
    compare_policies(state)
    ui.pause()

    # --- Part 3: file system ---
    if state.fs.exists("demo.txt"):
        state.fs.delete("demo.txt")
    text = "Hello from esinos!\n" + "This file is long enough to need " \
           "more than one block of 64 bytes.\n"
    ui.title("File system: create demo.txt (%d bytes)" % len(text))
    state.fs.create("demo.txt", text)
    show_files(state)
    show_inodes(state)
    ui.pause()
    ui.title("File system: read demo.txt")
    print(state.fs.read("demo.txt"))
    ui.pause()
    ui.title("File system: delete demo.txt")
    state.fs.delete("demo.txt")
    show_inodes(state)
    print()
    print(ui.green(" End of the guided demo."))
    ui.pause()


def show_selftest():
    """Display every self-test with the value computed and expected."""
    passed, total, results = selftest.run()
    ui.title("Self-test: our answers against the textbook answers")
    ui.table(["Check", "Computed", "Expected", "Status"],
             [[description, got, expected, "OK" if ok else "FAILED"]
              for description, got, expected, ok in results],
             words={"OK": ui.green, "FAILED": ui.red})
    print()
    print(ui.bold(" %d / %d checks passed" % (passed, total)))
    return passed == total
