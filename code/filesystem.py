"""
filesystem.py - The mini file system of esinos (bonus part).

MAIN IDEA
---------
The whole "hard disk" is ONE ordinary file (data/esinos.img) cut into blocks of
64 bytes. Files are stored the Unix way, with INODES:

    block 0        superblock : identity card of the disk (magic word, sizes)
    block 1        block map  : one byte per block, 0 = free, 1 = used
    blocks 2-5     inode table: 16 inodes of 16 bytes each
    blocks 6-63    data blocks: the contents of the files

An inode describes ONE file: its type, its size and the numbers of the data
blocks that hold its contents (8 direct pointers, so 8 x 64 = 512 bytes max).
An inode does NOT contain the file name.

The names live in the root directory, and the root directory is itself a
file (inode 0) whose contents are a list of entries "name -> inode number".
So "a directory is just a file" is literally true in this code: reading the
directory and reading a text file use the same function (_read_data).
"""

import struct

BLOCK_SIZE = 64         # bytes per block
NUM_BLOCKS = 64         # blocks on the disk  -> the disk is 4096 bytes
NUM_INODES = 16         # maximum number of files (the root directory uses 1)
DIRECT_POINTERS = 8     # data blocks one inode can point to
MAX_FILE_SIZE = DIRECT_POINTERS * BLOCK_SIZE
MAX_NAME = 14           # characters in a file name

SUPERBLOCK = 0          # block number of the superblock
MAP_BLOCK = 1           # block number of the block map
INODE_START = 2         # first block of the inode table
DATA_START = 6          # first data block
ROOT_INODE = 0          # inode number of the root directory

FREE, FILE, DIRECTORY = 0, 1, 2     # inode types
MAGIC = b"ESINOSFS"                 # proves the file is an esinos disk

# How the structures are written as bytes (see the `struct` module):
#   <  little endian     B  1 byte     H  2 bytes     14s  14 characters
SUPER_FORMAT = struct.Struct("<8sHHH")   # magic, block size, blocks, inodes
INODE_FORMAT = struct.Struct("<BH8B5x")  # type, size, 8 pointers, 5 unused
ENTRY_FORMAT = struct.Struct("<14sH")    # file name, inode number


class FSError(Exception):
    """An error the user can understand (file not found, disk full...)."""


class FileSystem:

    def __init__(self, path):
        self.path = path        # the host file that plays the hard disk
        self.disk = None        # its contents, loaded in memory

    # ----------------------------------------------------------------------
    # Disk level: format, mount, save
    # ----------------------------------------------------------------------

    def format(self):
        """Create an empty file system (like the command mkfs)."""
        self.disk = bytearray(BLOCK_SIZE * NUM_BLOCKS)       # all zeros
        self._write_block(SUPERBLOCK, SUPER_FORMAT.pack(
            MAGIC, BLOCK_SIZE, NUM_BLOCKS, NUM_INODES))
        for block in range(DATA_START):        # the system blocks are taken
            self._set_used(block, True)
        self._write_inode(ROOT_INODE, {
            "type": DIRECTORY, "size": 0, "blocks": [0] * DIRECT_POINTERS})
        self._save()

    def mount(self):
        """Load the disk file in memory and check that it is one of ours."""
        with open(self.path, "rb") as host_file:
            self.disk = bytearray(host_file.read())
        magic = bytes(self.disk[:len(MAGIC)])
        if len(self.disk) != BLOCK_SIZE * NUM_BLOCKS or magic != MAGIC:
            raise FSError(self.path + " is not an esinos disk")

    def _save(self):
        """Write the whole disk back to the host file."""
        with open(self.path, "wb") as host_file:
            host_file.write(self.disk)

    # ----------------------------------------------------------------------
    # Block level
    # ----------------------------------------------------------------------

    def _read_block(self, number):
        start = number * BLOCK_SIZE
        return bytes(self.disk[start:start + BLOCK_SIZE])

    def _write_block(self, number, data):
        start = number * BLOCK_SIZE
        data = data.ljust(BLOCK_SIZE, b"\0")       # fill the rest with zeros
        self.disk[start:start + BLOCK_SIZE] = data

    def _is_used(self, block):
        return self.disk[MAP_BLOCK * BLOCK_SIZE + block] == 1

    def _set_used(self, block, used):
        self.disk[MAP_BLOCK * BLOCK_SIZE + block] = 1 if used else 0

    def _allocate_block(self):
        """Find the first free data block (first fit) and mark it used."""
        for block in range(DATA_START, NUM_BLOCKS):
            if not self._is_used(block):
                self._set_used(block, True)
                return block
        raise FSError("the disk is full")

    # ----------------------------------------------------------------------
    # Inode level
    # ----------------------------------------------------------------------

    def _read_inode(self, number):
        start = INODE_START * BLOCK_SIZE + number * INODE_FORMAT.size
        fields = INODE_FORMAT.unpack_from(self.disk, start)
        return {"type": fields[0], "size": fields[1], "blocks": list(fields[2:])}

    def _write_inode(self, number, inode):
        start = INODE_START * BLOCK_SIZE + number * INODE_FORMAT.size
        INODE_FORMAT.pack_into(self.disk, start,
                               inode["type"], inode["size"], *inode["blocks"])

    def _allocate_inode(self):
        """Return the number of the first free inode."""
        for number in range(NUM_INODES):
            if self._read_inode(number)["type"] == FREE:
                return number
        raise FSError("no free inode left (too many files)")

    def _read_data(self, number):
        """Return the contents of a file, given its inode number."""
        inode = self._read_inode(number)
        data = b""
        for block in inode["blocks"]:
            if block != 0:                    # 0 means "pointer not used"
                data += self._read_block(block)
        return data[:inode["size"]]           # drop the padding zeros

    def _write_data(self, number, data):
        """Replace the contents of a file, given its inode number."""
        if len(data) > MAX_FILE_SIZE:
            raise FSError("file too big (maximum %d bytes)" % MAX_FILE_SIZE)
        inode = self._read_inode(number)

        # Give back the old blocks...
        for block in inode["blocks"]:
            if block != 0:
                self._set_used(block, False)

        # ...then store the new contents, one block at a time.
        pointers = []
        for start in range(0, len(data), BLOCK_SIZE):
            block = self._allocate_block()
            self._write_block(block, data[start:start + BLOCK_SIZE])
            pointers.append(block)

        inode["size"] = len(data)
        inode["blocks"] = pointers + [0] * (DIRECT_POINTERS - len(pointers))
        self._write_inode(number, inode)

    # ----------------------------------------------------------------------
    # Directory level: the root directory is the file of inode 0
    # ----------------------------------------------------------------------

    def _read_directory(self):
        """Return the directory as a dictionary {name: inode number}."""
        data = self._read_data(ROOT_INODE)
        entries = {}
        for start in range(0, len(data), ENTRY_FORMAT.size):
            raw_name, number = ENTRY_FORMAT.unpack_from(data, start)
            entries[raw_name.rstrip(b"\0").decode("ascii")] = number
        return entries

    def _write_directory(self, entries):
        data = b""
        for name, number in entries.items():
            data += ENTRY_FORMAT.pack(name.encode("ascii"), number)
        self._write_data(ROOT_INODE, data)

    # ----------------------------------------------------------------------
    # What the user can do
    # ----------------------------------------------------------------------

    def create(self, name, text):
        """Create a new file containing `text`."""
        self._check_name(name)
        try:
            entries = self._read_directory()
            if name in entries:
                raise FSError("the file '" + name + "' already exists")
            number = self._allocate_inode()
            self._write_inode(number, {
                "type": FILE, "size": 0, "blocks": [0] * DIRECT_POINTERS})
            self._write_data(number, text.encode("utf-8"))
            entries[name] = number
            self._write_directory(entries)
        except FSError:
            self.mount()    # undo: reload the last good state from the disk
            raise
        self._save()

    def read(self, name):
        """Return the text stored in a file."""
        number = self._find(name)
        return self._read_data(number).decode("utf-8")

    def delete(self, name):
        """Delete a file: free its blocks, free its inode, remove its name."""
        number = self._find(name)
        entries = self._read_directory()
        self._write_data(number, b"")             # frees the data blocks
        self._write_inode(number, {
            "type": FREE, "size": 0, "blocks": [0] * DIRECT_POINTERS})
        del entries[name]
        self._write_directory(entries)
        self._save()

    def list_files(self):
        """Return [(name, inode number, size in bytes)] sorted by name."""
        files = []
        for name, number in sorted(self._read_directory().items()):
            files.append((name, number, self._read_inode(number)["size"]))
        return files

    def exists(self, name):
        return name in self._read_directory()

    def inode_table(self):
        """Return every inode in use, as (number, type name, size, blocks)."""
        names = {FILE: "file", DIRECTORY: "directory"}
        table = []
        for number in range(NUM_INODES):
            inode = self._read_inode(number)
            if inode["type"] != FREE:
                blocks = [b for b in inode["blocks"] if b != 0]
                table.append((number, names[inode["type"]],
                              inode["size"], blocks))
        return table

    def block_map(self):
        """One letter per block: S superblock, M map, I inodes,
        D directory data, # file data, . free."""
        root_blocks = self._read_inode(ROOT_INODE)["blocks"]
        letters = []
        for block in range(NUM_BLOCKS):
            if block == SUPERBLOCK:
                letters.append("S")
            elif block == MAP_BLOCK:
                letters.append("M")
            elif block < DATA_START:
                letters.append("I")
            elif block in root_blocks:
                letters.append("D")
            elif self._is_used(block):
                letters.append("#")
            else:
                letters.append(".")
        return letters

    def free_blocks(self):
        return self.block_map().count(".")

    # ----------------------------------------------------------------------
    # Small helpers
    # ----------------------------------------------------------------------

    def _find(self, name):
        entries = self._read_directory()
        if name not in entries:
            raise FSError("no file named '" + name + "'")
        return entries[name]

    def _check_name(self, name):
        allowed = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-"
        if not 1 <= len(name) <= MAX_NAME:
            raise FSError("a name must have 1 to %d characters" % MAX_NAME)
        for character in name:
            if character not in allowed:
                raise FSError("only letters, digits, '.', '_' and '-' are "
                              "allowed in a name")
