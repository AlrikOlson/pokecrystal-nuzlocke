#!/usr/bin/env python3
"""
SRAM Memory Map Tool for Pokémon Crystal
Displays comprehensive save file structure and allocation analysis
"""

import sys
import struct
from pathlib import Path
from typing import List, Dict, Tuple, Optional

# ANSI color codes
RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
RED = "\033[91m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
BLUE = "\033[94m"
MAGENTA = "\033[95m"
CYAN = "\033[96m"
WHITE = "\033[97m"
BG_RED = "\033[41m"
BG_GREEN = "\033[42m"
BG_YELLOW = "\033[43m"
BG_BLUE = "\033[44m"
BG_MAGENTA = "\033[45m"
BG_CYAN = "\033[46m"
BG_WHITE = "\033[47m"
BG_DARK_GRAY = "\033[100m"

# SRAM constants
SRAM_BANK_SIZE = 0x2000  # 8KB per bank
NUM_SRAM_BANKS = 8
TOTAL_SRAM_SIZE = SRAM_BANK_SIZE * NUM_SRAM_BANKS  # 32KB

# Structure size constants (calculated from macros)
PARTY_LENGTH = 6
MAILBOX_CAPACITY = 10
NUM_HOF_TEAMS = 30
NUM_BOXES = 14
MONS_PER_BOX = 20
NUM_MOVES = 4
NAME_LENGTH = 11
PLAYER_NAME_LENGTH = 8
MON_NAME_LENGTH = 11
MAIL_MSG_LENGTH = 0x20
BATTLETOWER_PARTY_LENGTH = 3
BATTLETOWER_STREAK_LENGTH = 7
EASY_CHAT_MESSAGE_LENGTH = 12
NUM_LINK_BATTLE_RECORDS = 5
NAME_LENGTH_JAPANESE = 6

# Calculated structure sizes
BOX_STRUCT_SIZE = 32  # From box_struct macro
PARTY_STRUCT_SIZE = 48  # From party_struct macro
MAILMSG_SIZE = MAIL_MSG_LENGTH + 1 + PLAYER_NAME_LENGTH + 2 + 2 + 1 + 1  # 47 bytes
HOF_MON_SIZE = 1 + 2 + 2 + 1 + (MON_NAME_LENGTH - 1)  # 16 bytes
HOF_TEAM_SIZE = 1 + (HOF_MON_SIZE * PARTY_LENGTH) + 1  # 98 bytes
LINK_BATTLE_RECORD_SIZE = 2 + (NAME_LENGTH - 1) + 2 + 2 + 2  # 16 bytes
BOX_SIZE = 1 + (MONS_PER_BOX + 1) + (BOX_STRUCT_SIZE * MONS_PER_BOX) + (NAME_LENGTH * MONS_PER_BOX) + (MON_NAME_LENGTH * MONS_PER_BOX) + 2 + 2  # 1104 bytes


class MemoryRegion:
    """Represents a region of SRAM memory"""
    def __init__(self, name: str, start: int, size: int, bank: int,
                 category: str = "data", description: str = ""):
        self.name = name
        self.start = start
        self.size = size
        self.end = start + size
        self.bank = bank
        self.category = category  # "data", "padding", "unknown", "backup"
        self.description = description

    def __repr__(self):
        return f"MemoryRegion({self.name}, ${self.start:04x}-${self.end:04x}, {self.size} bytes, bank {self.bank})"


class SRAMMap:
    """SRAM memory map analyzer"""

    def __init__(self):
        self.regions: List[MemoryRegion] = []
        self._build_memory_map()

    def _add_region(self, name: str, start: int, size: int, bank: int,
                    category: str = "data", description: str = ""):
        """Add a memory region to the map"""
        self.regions.append(MemoryRegion(name, start, size, bank, category, description))

    def _build_memory_map(self):
        """Build the complete SRAM memory map based on ram/sram.asm"""

        # ========== SRAM BANK 0 ($a000-$bfff) ==========
        bank0_start = 0x0000

        # Scratch section
        self._add_region("Scratch", bank0_start, 0x600, 0, "data",
                        "Temporary tile buffer (96 tiles)")

        # SRAM Bank 0 section starts at $a600 (offset $600)
        bank0_data_start = 0x0600
        offset = bank0_data_start

        # Party Mail (6 slots)
        self._add_region("Party Mail", offset, MAILMSG_SIZE * PARTY_LENGTH, 0, "data",
                        "Mail attached to party Pokemon")
        offset += MAILMSG_SIZE * PARTY_LENGTH

        # Party Mail Backup
        self._add_region("Party Mail Backup", offset, MAILMSG_SIZE * PARTY_LENGTH, 0, "backup",
                        "Backup copy of party mail")
        offset += MAILMSG_SIZE * PARTY_LENGTH

        # Mailbox
        self._add_region("Mailbox Count", offset, 1, 0, "data")
        offset += 1
        self._add_region("Mailboxes", offset, MAILMSG_SIZE * MAILBOX_CAPACITY, 0, "data",
                        "10 stored mail messages")
        offset += MAILMSG_SIZE * MAILBOX_CAPACITY

        # Mailbox Backup
        self._add_region("Mailbox Count Backup", offset, 1, 0, "backup")
        offset += 1
        self._add_region("Mailboxes Backup", offset, MAILMSG_SIZE * MAILBOX_CAPACITY, 0, "backup",
                        "Backup of stored mail")
        offset += MAILMSG_SIZE * MAILBOX_CAPACITY

        # Mystery Gift Data (from sram.asm line 34-48)
        mystery_gift_size = 1 + 1 + 1 + 1 + 10 + 2 + 4 + 2 + 1 + 1 + NAME_LENGTH + 1 + 20  # Approximation
        self._add_region("Mystery Gift Data", offset, mystery_gift_size, 0, "data",
                        "Mystery Gift items and trainer data")
        offset += mystery_gift_size

        # Padding (ds $30)
        self._add_region("Padding", offset, 0x30, 0, "padding")
        offset += 0x30

        # RTC and Lucky Number
        self._add_region("RTC Status Flags", offset, 1, 0, "data")
        offset += 1
        self._add_region("Padding", offset, 7, 0, "padding")
        offset += 7
        self._add_region("Lucky Number Day", offset, 1, 0, "data")
        offset += 1
        self._add_region("Lucky ID Number", offset, 2, 0, "data")
        offset += 2

        # Fill rest of bank 0
        bank0_end = SRAM_BANK_SIZE
        if offset < bank0_end:
            self._add_region("Unused", offset, bank0_end - offset, 0, "unknown")

        # ========== SRAM BANK 1 ($a000-$bfff) ==========
        bank1_start = SRAM_BANK_SIZE
        offset = bank1_start

        # Backup Save section
        backup_start = offset
        self._add_region("Backup Options", offset, 8, 1, "backup",
                        "Backup of game options")
        offset += 8

        self._add_region("Backup Check Value 1", offset, 1, 1, "backup")
        offset += 1

        # Backup Game Data (approximation based on typical sizes)
        backup_game_data_size = 2000  # Approximation
        self._add_region("Backup Game Data", offset, backup_game_data_size, 1, "backup",
                        "Player, map, and Pokemon data backup")
        offset += backup_game_data_size

        # Padding (ds $18a)
        self._add_region("Padding", offset, 0x18a, 1, "padding")
        offset += 0x18a

        self._add_region("Backup Checksum", offset, 2, 1, "backup")
        offset += 2

        self._add_region("Backup Check Value 2", offset, 1, 1, "backup")
        offset += 1

        self._add_region("Stack Top", offset, 2, 1, "data")
        offset += 2

        # Main Save section (starts around $b200 based on layout.link)
        # Align to where "Save" section would start
        save_start = 0x1200  # Relative to SRAM bank 1 start
        if offset < bank1_start + save_start:
            self._add_region("Unused/Padding", offset, (bank1_start + save_start) - offset, 1, "padding")
            offset = bank1_start + save_start

        # Save section
        self._add_region("Options", offset, 8, 1, "data", "Game options")
        offset += 8

        self._add_region("Check Value 1", offset, 1, 1, "data")
        offset += 1

        # Game Data (approximation)
        game_data_size = 2000  # Approximation
        self._add_region("Game Data", offset, game_data_size, 1, "data",
                        "Player data, map state, Pokemon data")
        offset += game_data_size

        # Padding (ds $18a)
        self._add_region("Padding", offset, 0x18a, 1, "padding")
        offset += 0x18a

        self._add_region("Checksum", offset, 2, 1, "data")
        offset += 2

        # Nuzlocke data
        self._add_region("Nuzlocke Encounter Flags (Saved)", offset, 32, 1, "data",
                        "Committed encounter flags")
        offset += 32
        self._add_region("Nuzlocke First Encounter (Saved)", offset, 128, 1, "data",
                        "Committed first species per route")
        offset += 128
        self._add_region("Caught Species Flags (Saved)", offset, 32, 1, "data",
                        "Committed caught species for dupes clause")
        offset += 32
        self._add_region("Nuzlocke Has Received Pokeballs", offset, 1, 1, "data",
                        "Flag: player has received first Pokeball")
        offset += 1

        self._add_region("Nuzlocke Encounter Flags (Temp)", offset, 32, 1, "data",
                        "Uncommitted encounter flags")
        offset += 32
        self._add_region("Nuzlocke First Encounter (Temp)", offset, 128, 1, "data",
                        "Uncommitted first species per route")
        offset += 128
        self._add_region("Caught Species Flags (Temp)", offset, 32, 1, "data",
                        "Uncommitted caught species")
        offset += 32

        self._add_region("Check Value 2", offset, 1, 1, "data")
        offset += 1

        # Active Box
        self._add_region("Active Box", offset, BOX_SIZE, 1, "data",
                        "Currently selected PC box")
        offset += BOX_SIZE

        # Padding (ds $100)
        self._add_region("Padding", offset, 0x100, 1, "padding")
        offset += 0x100

        # Link Battle Data
        self._add_region("Link Battle Stats", offset,
                        6 + (LINK_BATTLE_RECORD_SIZE * NUM_LINK_BATTLE_RECORDS), 1, "data",
                        "Win/loss/draw stats and records")
        offset += 6 + (LINK_BATTLE_RECORD_SIZE * NUM_LINK_BATTLE_RECORDS)

        # Hall of Fame
        self._add_region("Hall of Fame", offset, HOF_TEAM_SIZE * NUM_HOF_TEAMS, 1, "data",
                        "30 Hall of Fame teams")
        offset += HOF_TEAM_SIZE * NUM_HOF_TEAMS

        # Crystal Data
        self._add_region("GS Ball Flag", offset, 1, 1, "data")
        offset += 1
        self._add_region("Crystal Data", offset, 50, 1, "data",
                        "Crystal-specific game data")
        offset += 50
        self._add_region("GS Ball Flag Backup", offset, 1, 1, "backup")
        offset += 1

        # Battle Tower
        battle_tower_size = 20  # Approximation
        self._add_region("Battle Tower Data", offset, battle_tower_size, 1, "data",
                        "Battle Tower challenge state")
        offset += battle_tower_size

        # Fill rest of bank 1
        bank1_end = SRAM_BANK_SIZE * 2
        if offset < bank1_end:
            self._add_region("Unused", offset, bank1_end - offset, 1, "unknown")

        # ========== SRAM BANK 2 ($a000-$bfff) ==========
        bank2_start = SRAM_BANK_SIZE * 2
        self._add_region("PC Boxes 1-7", bank2_start, BOX_SIZE * 7, 2, "data",
                        "Pokemon storage boxes 1-7")
        remaining = SRAM_BANK_SIZE - (BOX_SIZE * 7)
        if remaining > 0:
            self._add_region("Unused", bank2_start + BOX_SIZE * 7, remaining, 2, "unknown")

        # ========== SRAM BANK 3 ($a000-$bfff) ==========
        bank3_start = SRAM_BANK_SIZE * 3
        self._add_region("PC Boxes 8-14", bank3_start, BOX_SIZE * 7, 3, "data",
                        "Pokemon storage boxes 8-14")
        remaining = SRAM_BANK_SIZE - (BOX_SIZE * 7)
        if remaining > 0:
            self._add_region("Unused", bank3_start + BOX_SIZE * 7, remaining, 3, "unknown")

        # ========== SRAM BANKS 4-7 (Mobile data) ==========
        for bank_num in range(4, 8):
            bank_start = SRAM_BANK_SIZE * bank_num
            self._add_region(f"Mobile Data Bank {bank_num - 3}", bank_start,
                           SRAM_BANK_SIZE, bank_num, "data",
                           "Mobile adapter functionality data")

    def get_regions_by_bank(self, bank: int) -> List[MemoryRegion]:
        """Get all regions in a specific bank"""
        return [r for r in self.regions if r.bank == bank]

    def get_bank_statistics(self, bank: int) -> Dict[str, int]:
        """Calculate statistics for a specific bank"""
        regions = self.get_regions_by_bank(bank)
        stats = {
            "total_size": SRAM_BANK_SIZE,
            "data_size": sum(r.size for r in regions if r.category == "data"),
            "backup_size": sum(r.size for r in regions if r.category == "backup"),
            "padding_size": sum(r.size for r in regions if r.category == "padding"),
            "unknown_size": sum(r.size for r in regions if r.category == "unknown"),
            "num_regions": len(regions)
        }
        stats["used_size"] = stats["data_size"] + stats["backup_size"]
        stats["utilization"] = (stats["used_size"] / stats["total_size"]) * 100
        return stats

    def get_total_statistics(self) -> Dict[str, int]:
        """Calculate total SRAM statistics"""
        stats = {
            "total_size": TOTAL_SRAM_SIZE,
            "data_size": sum(r.size for r in self.regions if r.category == "data"),
            "backup_size": sum(r.size for r in self.regions if r.category == "backup"),
            "padding_size": sum(r.size for r in self.regions if r.category == "padding"),
            "unknown_size": sum(r.size for r in self.regions if r.category == "unknown"),
            "num_regions": len(self.regions)
        }
        stats["used_size"] = stats["data_size"] + stats["backup_size"]
        stats["utilization"] = (stats["used_size"] / stats["total_size"]) * 100
        return stats


def print_header(title: str):
    """Print a section header"""
    width = 80
    print(f"\n{BOLD}{CYAN}{'═' * width}{RESET}")
    print(f"{BOLD}{CYAN}║{WHITE} {title:^76} {CYAN}║{RESET}")
    print(f"{BOLD}{CYAN}{'═' * width}{RESET}\n")


def print_subsection(title: str, color=YELLOW):
    """Print a subsection header"""
    print(f"\n{BOLD}{color}▼ {title}{RESET}")
    print(f"{DIM}{color}{'─' * 78}{RESET}")


def format_size(size: int) -> str:
    """Format size in bytes with KB conversion"""
    if size >= 1024:
        return f"{size:5d} bytes ({size/1024:.2f} KB)"
    return f"{size:5d} bytes"


def get_category_color(category: str) -> str:
    """Get color for a memory category"""
    colors = {
        "data": GREEN,
        "backup": YELLOW,
        "padding": DIM,
        "unknown": RED
    }
    return colors.get(category, WHITE)


def print_memory_map(sram_map: SRAMMap, bank: Optional[int] = None):
    """Print detailed memory map"""
    if bank is not None:
        print_subsection(f"SRAM Bank {bank} Memory Map (${bank*SRAM_BANK_SIZE:04x}-${(bank+1)*SRAM_BANK_SIZE-1:04x})", CYAN)
        regions = sram_map.get_regions_by_bank(bank)
    else:
        print_subsection("Complete SRAM Memory Map", CYAN)
        regions = sram_map.regions

    for region in regions:
        color = get_category_color(region.category)
        category_label = f"[{region.category.upper():7s}]"

        print(f"  {color}{category_label}{RESET} "
              f"${region.start:06x}-${region.end-1:06x} "
              f"({format_size(region.size):20s}) "
              f"{BOLD}{region.name}{RESET}")

        if region.description:
            print(f"           {DIM}{region.description}{RESET}")


def print_visual_map(sram_map: SRAMMap, bank: int, width: int = 64):
    """Print visual ASCII map of memory allocation"""
    print_subsection(f"SRAM Bank {bank} Visual Map", MAGENTA)

    regions = sram_map.get_regions_by_bank(bank)

    # Create character array representing memory
    chars = [' '] * SRAM_BANK_SIZE
    colors = [''] * SRAM_BANK_SIZE

    for region in regions:
        char = '█' if region.category == "data" else ('▓' if region.category == "backup"
                else ('░' if region.category == "padding" else '·'))
        color = get_category_color(region.category)

        for i in range(region.start % SRAM_BANK_SIZE, (region.end % SRAM_BANK_SIZE)):
            chars[i] = char
            colors[i] = color

    # Print in rows
    bytes_per_row = width
    for row_start in range(0, SRAM_BANK_SIZE, bytes_per_row):
        row_end = min(row_start + bytes_per_row, SRAM_BANK_SIZE)
        addr = bank * SRAM_BANK_SIZE + row_start

        # Address label
        print(f"  ${addr:06x}  ", end='')

        # Print characters with colors
        for i in range(row_start, row_end):
            print(f"{colors[i]}{chars[i]}{RESET}", end='')

        print()  # New line

    # Legend
    print(f"\n  {DIM}Legend:{RESET}")
    print(f"    {GREEN}█{RESET} Data    {YELLOW}▓{RESET} Backup    {DIM}░{RESET} Padding    {RED}·{RESET} Unused/Unknown")


def print_statistics(sram_map: SRAMMap):
    """Print SRAM statistics"""
    print_subsection("SRAM Statistics", CYAN)

    # Total statistics
    total_stats = sram_map.get_total_statistics()
    print(f"\n  {BOLD}Total SRAM:{RESET}")
    print(f"    Size:        {format_size(total_stats['total_size'])}")
    print(f"    Data:        {format_size(total_stats['data_size'])} {GREEN}({total_stats['data_size']/total_stats['total_size']*100:.1f}%){RESET}")
    print(f"    Backup:      {format_size(total_stats['backup_size'])} {YELLOW}({total_stats['backup_size']/total_stats['total_size']*100:.1f}%){RESET}")
    print(f"    Padding:     {format_size(total_stats['padding_size'])} {DIM}({total_stats['padding_size']/total_stats['total_size']*100:.1f}%){RESET}")
    print(f"    Unused:      {format_size(total_stats['unknown_size'])} {RED}({total_stats['unknown_size']/total_stats['total_size']*100:.1f}%){RESET}")
    print(f"    Utilization: {BOLD}{total_stats['utilization']:.1f}%{RESET}")
    print(f"    Regions:     {total_stats['num_regions']}")

    # Per-bank statistics
    print(f"\n  {BOLD}Per-Bank Utilization:{RESET}")
    for bank in range(NUM_SRAM_BANKS):
        stats = sram_map.get_bank_statistics(bank)
        bar_width = 40
        used_width = int((stats['used_size'] / stats['total_size']) * bar_width)

        print(f"    Bank {bank}: [", end='')
        print(f"{GREEN}{'█' * used_width}{RESET}", end='')
        print(f"{DIM}{'·' * (bar_width - used_width)}{RESET}", end='')
        print(f"] {stats['utilization']:5.1f}%  ({format_size(stats['used_size'])} / {format_size(stats['total_size'])})")


def print_largest_structures(sram_map: SRAMMap, n: int = 10):
    """Print N largest memory structures"""
    print_subsection(f"Top {n} Largest Structures", YELLOW)

    sorted_regions = sorted(sram_map.regions, key=lambda r: r.size, reverse=True)

    for i, region in enumerate(sorted_regions[:n], 1):
        color = get_category_color(region.category)
        print(f"  {i:2d}. {color}{region.name:40s}{RESET} "
              f"{format_size(region.size):20s} "
              f"(Bank {region.bank}, ${region.start:06x})")


def main():
    """Main entry point"""
    sram_map = SRAMMap()

    # Print header
    print_header("POKÉMON CRYSTAL SRAM MEMORY MAP")

    # Print statistics
    print_statistics(sram_map)

    # Print largest structures
    print_largest_structures(sram_map, 15)

    # Print memory maps for key banks
    for bank in [0, 1, 2, 3]:
        print_memory_map(sram_map, bank)
        print_visual_map(sram_map, bank)

    # Brief summary for mobile banks
    print_subsection("SRAM Banks 4-7 (Mobile Data)", CYAN)
    print(f"  {DIM}Banks 4-7 contain mobile adapter data (4 × 8KB = 16KB){RESET}")
    for bank in range(4, 8):
        print(f"  Bank {bank}: ${bank*SRAM_BANK_SIZE:06x}-${(bank+1)*SRAM_BANK_SIZE-1:06x} (Mobile Data Bank {bank-3})")

    print(f"\n{BOLD}{CYAN}{'═' * 80}{RESET}\n")

    return 0


if __name__ == "__main__":
    sys.exit(main())