#!/usr/bin/env python3
"""
SRAM Memory Map Interactive GUI for Pokémon Crystal
Displays comprehensive save file structure with Game Boy assembly context
"""

import sys
import struct
from pathlib import Path
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass

from rich.console import Console, Group
from rich.table import Table
from rich.panel import Panel
from rich.layout import Layout
from rich.live import Live
from rich.text import Text
from rich.style import Style
from rich import box
from rich.align import Align
from rich.columns import Columns
import time

# SRAM constants - Game Boy memory architecture
# SRAM Region: $A000-$BFFF per bank (8KB), battery-backed cartridge RAM
SRAM_BANK_SIZE = 0x2000  # 8KB per bank
NUM_SRAM_BANKS = 8
TOTAL_SRAM_SIZE = SRAM_BANK_SIZE * NUM_SRAM_BANKS  # 32KB total
SRAM_BASE_ADDR = 0xA000  # Game Boy address space base for SRAM

# Structure size constants (from macros/ram.asm)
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
NUM_LINK_BATTLE_RECORDS = 5

# Calculated structure sizes (from macros/ram.asm)
BOX_STRUCT_SIZE = 32
PARTY_STRUCT_SIZE = 48
MAILMSG_SIZE = 47
HOF_MON_SIZE = 16
HOF_TEAM_SIZE = 98
LINK_BATTLE_RECORD_SIZE = 16
BOX_SIZE = 1106  # Calculated: 1 + 21 + (32*20) + (11*20) + (11*20) + 4

# WRAM structure sizes (calculated from ram/wram.asm)
# These are conservative estimates - actual sizes are variable
WRAM_OPTIONS_SIZE = 8  # wOptions through wOptionsEnd
WRAM_CRYSTAL_DATA_SIZE = 7  # wCrystalData through wCrystalDataEnd
WRAM_PLAYER_DATA_SIZE = 600  # Conservative estimate
WRAM_CURMAP_DATA_SIZE = 200  # Conservative estimate
WRAM_POKEMON_DATA_SIZE = 1200  # Conservative estimate - party, pokedex, daycare


@dataclass
class MemoryRegion:
    """Represents a region of SRAM memory with GB assembly context"""
    name: str
    start: int  # Offset in save file (linear)
    size: int
    bank: int  # SRAM bank number (0-7)
    gb_addr: int  # Game Boy address space ($Axxxxxx)
    category: str  # "data", "padding", "safe", "scratch", "backup", "structure"
    description: str = ""
    asm_section: str = ""  # SECTION name from sram.asm

    @property
    def end(self) -> int:
        return self.start + self.size

    @property
    def gb_addr_end(self) -> int:
        return self.gb_addr + self.size

    @property
    def is_safe_for_romhacking(self) -> bool:
        """Returns True if this memory is safe to use for ROM hacking"""
        return self.category == "safe"

    @property
    def is_volatile(self) -> bool:
        """Returns True if this memory will be overwritten during gameplay"""
        return self.category == "scratch"


class SRAMParser:
    """Parses SRAM structure based on ram/sram.asm and Game Boy memory architecture"""

    def __init__(self, sav_path: Optional[str] = None):
        self.regions: List[MemoryRegion] = []
        self.sav_data: Optional[bytes] = None

        if sav_path and Path(sav_path).exists():
            with open(sav_path, 'rb') as f:
                self.sav_data = f.read()

        self._build_memory_map()

    def _add_region(self, name: str, offset: int, size: int, bank: int,
                    category: str = "data", description: str = "", asm_section: str = ""):
        """Add a memory region with GB address calculation"""
        # Calculate Game Boy address space address
        gb_addr = SRAM_BASE_ADDR + (offset % SRAM_BANK_SIZE)

        self.regions.append(MemoryRegion(
            name=name,
            start=offset,
            size=size,
            bank=bank,
            gb_addr=gb_addr,
            category=category,
            description=description,
            asm_section=asm_section
        ))

    def _build_memory_map(self):
        """Build SRAM map based on ram/sram.asm structure"""

        # ========== SRAM BANK 0 ($A000-$BFFF) ==========
        # SECTION "Scratch", SRAM
        # WARNING: This is VOLATILE memory used for temporary graphics decompression
        bank0_start = 0x0000
        self._add_region("sScratch (VOLATILE)", bank0_start, 0x600, 0, "scratch",
                        "⚠️  VOLATILE: Temp tile buffer, constantly overwritten during gameplay",
                        "Scratch")

        # SECTION "SRAM Bank 0", SRAM (starts at org $a600 = offset $600)
        offset = 0x0600

        # Party Mail (sPartyMon1Mail - sPartyMon6Mail)
        self._add_region("Party Mail", offset, MAILMSG_SIZE * PARTY_LENGTH, 0, "data",
                        f"Mail attached to party Pokemon ({PARTY_LENGTH} slots)",
                        "SRAM Bank 0")
        offset += MAILMSG_SIZE * PARTY_LENGTH

        # Party Mail Backup
        self._add_region("Party Mail Backup", offset, MAILMSG_SIZE * PARTY_LENGTH, 0, "backup",
                        "Backup copy of party mail", "SRAM Bank 0")
        offset += MAILMSG_SIZE * PARTY_LENGTH

        # Mailbox
        self._add_region("sMailboxCount", offset, 1, 0, "data",
                        "Number of stored mail messages", "SRAM Bank 0")
        offset += 1

        self._add_region("Mailboxes", offset, MAILMSG_SIZE * MAILBOX_CAPACITY, 0, "data",
                        f"Stored mail messages ({MAILBOX_CAPACITY} slots)",
                        "SRAM Bank 0")
        offset += MAILMSG_SIZE * MAILBOX_CAPACITY

        # Mailbox Backup
        self._add_region("sMailboxCountBackup", offset, 1, 0, "backup",
                        "Backup of mailbox count", "SRAM Bank 0")
        offset += 1

        self._add_region("Mailboxes Backup", offset, MAILMSG_SIZE * MAILBOX_CAPACITY, 0, "backup",
                        "Backup of stored mail", "SRAM Bank 0")
        offset += MAILMSG_SIZE * MAILBOX_CAPACITY

        # Mystery Gift Data (sMysteryGiftData through sBackupMysteryGiftItemEnd)
        mystery_gift_size = 1 + 1 + 1 + 1 + 10 + 2 + 4 + 2 + 1 + 1 + NAME_LENGTH + 1 + 20
        self._add_region("Mystery Gift Data", offset, mystery_gift_size, 0, "data",
                        "Mystery Gift items, decorations, and trainer data",
                        "SRAM Bank 0")
        offset += mystery_gift_size

        # Padding (ds $30)
        self._add_region("Padding", offset, 0x30, 0, "padding",
                        "Reserved space", "SRAM Bank 0")
        offset += 0x30

        # RTC and Lucky Number
        self._add_region("sRTCStatusFlags", offset, 1, 0, "data",
                        "Real-time clock status", "SRAM Bank 0")
        offset += 1

        self._add_region("Padding", offset, 7, 0, "padding",
                        "Reserved space", "SRAM Bank 0")
        offset += 7

        self._add_region("sLuckyNumberDay", offset, 1, 0, "data",
                        "Day of lucky number draw", "SRAM Bank 0")
        offset += 1

        self._add_region("sLuckyIDNumber", offset, 2, 0, "data",
                        "Lucky ID number (dw = 16-bit word)", "SRAM Bank 0")
        offset += 2

        # SECTION "Backup Save", SRAM (org $b200 in layout.link = offset $1200 in Bank 0)
        backup_actual_start = 0x1200  # org $b200 in Game Boy addr space = offset $1200 in bank

        if offset < backup_actual_start:
            self._add_region("Unused (SAFE)", offset, backup_actual_start - offset, 0, "safe",
                            "✓ SAFE: Not written by game, available for ROM hacking", "SRAM Bank 0")
            offset = backup_actual_start

        # Backup Save section (still in Bank 0!)
        self._add_region("sBackupOptions", offset, WRAM_OPTIONS_SIZE, 0, "backup",
                        "Backup of game options (ds wOptionsEnd - wOptions)",
                        "Backup Save")
        offset += WRAM_OPTIONS_SIZE

        self._add_region("sBackupCheckValue1", offset, 1, 0, "backup",
                        "Corruption check value 1 (SAVE_CHECK_VALUE_1 = 99)",
                        "Backup Save")
        offset += 1

        # Backup Game Data (sBackupPlayerData, sBackupCurMapData, sBackupPokemonData)
        backup_game_data_size = WRAM_PLAYER_DATA_SIZE + WRAM_CURMAP_DATA_SIZE + WRAM_POKEMON_DATA_SIZE
        self._add_region("sBackupGameData", offset, backup_game_data_size, 0, "backup",
                        "Backup: Player data, map state, Pokemon data",
                        "Backup Save")
        offset += backup_game_data_size

        # Padding (ds $18a)
        self._add_region("Padding", offset, 0x18a, 0, "padding",
                        "Reserved space", "Backup Save")
        offset += 0x18a

        self._add_region("sBackupChecksum", offset, 2, 0, "backup",
                        "Save file checksum (dw = 16-bit)",
                        "Backup Save")
        offset += 2

        self._add_region("sBackupCheckValue2", offset, 1, 0, "backup",
                        "Corruption check value 2 (SAVE_CHECK_VALUE_2 = 127)",
                        "Backup Save")
        offset += 1

        self._add_region("sStackTop", offset, 2, 0, "data",
                        "Stack pointer backup (dw)",
                        "Backup Save")
        offset += 2

        # Fill rest of Bank 0
        bank0_end = SRAM_BANK_SIZE
        if offset < bank0_end:
            self._add_region("Unused (SAFE)", offset, bank0_end - offset, 0, "safe",
                            "✓ SAFE: Not written by game, available for ROM hacking", "Backup Save")

        # ========== SRAM BANK 1 ($A000-$BFFF) ==========
        # SECTION "Save", SRAM (starts at beginning of bank 1)
        bank1_start = SRAM_BANK_SIZE
        offset = bank1_start
        self._add_region("sOptions", offset, WRAM_OPTIONS_SIZE, 1, "data",
                        "Game options (text speed, stereo, battle style, etc.)",
                        "Save")
        offset += WRAM_OPTIONS_SIZE

        self._add_region("sCheckValue1", offset, 1, 1, "data",
                        "Corruption check value 1",
                        "Save")
        offset += 1

        # Main Game Data
        game_data_size = WRAM_PLAYER_DATA_SIZE + WRAM_CURMAP_DATA_SIZE + WRAM_POKEMON_DATA_SIZE
        self._add_region("sGameData", offset, game_data_size, 1, "data",
                        "Player data, current map state, Pokemon party/boxes/pokedex",
                        "Save")
        offset += game_data_size

        # Padding (ds $18a)
        self._add_region("Padding", offset, 0x18a, 1, "padding",
                        "Reserved space", "Save")
        offset += 0x18a

        self._add_region("sChecksum", offset, 2, 1, "data",
                        "Main save file checksum",
                        "Save")
        offset += 2

        # Nuzlocke saved data (committed/clean)
        self._add_region("sNuzlockeEncounterFlags_Saved", offset, 32, 1, "data",
                        "Committed encounter flags (bit flags for 256 map IDs)",
                        "Save")
        offset += 32

        self._add_region("sNuzlockeFirstEncounter_Saved", offset, 128, 1, "data",
                        "Committed first species per route (map_id → species)",
                        "Save")
        offset += 128

        self._add_region("sCaughtSpeciesFlags_Saved", offset, 32, 1, "data",
                        "Committed caught species (bit flags for 256 species)",
                        "Save")
        offset += 32

        self._add_region("sNuzlockeHasReceivedPokeballs", offset, 1, 1, "data",
                        "Flag: player has received first Pokeball (enables tracking)",
                        "Save")
        offset += 1

        # Nuzlocke temp data (uncommitted/dirty)
        self._add_region("sNuzlockeEncounterFlags_Temp", offset, 32, 1, "data",
                        "Uncommitted encounter flags (cleared on load)",
                        "Save")
        offset += 32

        self._add_region("sNuzlockeFirstEncounter_Temp", offset, 128, 1, "data",
                        "Uncommitted first species (cleared on load)",
                        "Save")
        offset += 128

        self._add_region("sCaughtSpeciesFlags_Temp", offset, 32, 1, "data",
                        "Uncommitted caught species (cleared on load)",
                        "Save")
        offset += 32

        self._add_region("sCheckValue2", offset, 1, 1, "data",
                        "Corruption check value 2",
                        "Save")
        offset += 1

        # SECTION "Active Box", SRAM
        self._add_region("sBox", offset, BOX_SIZE, 1, "structure",
                        f"Currently selected PC box ({MONS_PER_BOX} Pokemon)",
                        "Active Box")
        offset += BOX_SIZE

        # Padding (ds $100)
        self._add_region("Padding", offset, 0x100, 1, "padding",
                        "Reserved space", "Active Box")
        offset += 0x100

        # SECTION "Link Battle Data", SRAM
        link_battle_size = 6 + (LINK_BATTLE_RECORD_SIZE * NUM_LINK_BATTLE_RECORDS)
        self._add_region("sLinkBattleStats", offset, link_battle_size, 1, "data",
                        f"Win/loss/draw stats and {NUM_LINK_BATTLE_RECORDS} records",
                        "Link Battle Data")
        offset += link_battle_size

        # SECTION "SRAM Hall of Fame", SRAM
        hof_size = HOF_TEAM_SIZE * NUM_HOF_TEAMS
        self._add_region("sHallOfFame", offset, hof_size, 1, "data",
                        f"{NUM_HOF_TEAMS} Hall of Fame teams (6 Pokemon each)",
                        "SRAM Hall of Fame")
        offset += hof_size

        # SECTION "SRAM Crystal Data", SRAM
        self._add_region("sGSBallFlag", offset, 1, 1, "data",
                        "GS Ball event flag", "SRAM Crystal Data")
        offset += 1

        self._add_region("sCrystalData", offset, WRAM_CRYSTAL_DATA_SIZE, 1, "data",
                        "Crystal-specific data (gender, age, location)",
                        "SRAM Crystal Data")
        offset += WRAM_CRYSTAL_DATA_SIZE

        self._add_region("sGSBallFlagBackup", offset, 1, 1, "backup",
                        "Backup of GS Ball flag", "SRAM Crystal Data")
        offset += 1

        # SECTION "SRAM Battle Tower", SRAM
        battle_tower_size = 1 + 1 + 1 + 7 + 1 + 1 + 6  # Approximation
        self._add_region("sBattleTowerChallengeState", offset, battle_tower_size, 1, "data",
                        "Battle Tower challenge progress and trainer list",
                        "SRAM Battle Tower")
        offset += battle_tower_size

        # Unused space in bank 1
        bank1_end = SRAM_BANK_SIZE * 2
        if offset < bank1_end:
            self._add_region("Unused (SAFE)", offset, bank1_end - offset, 1, "safe",
                            "✓ SAFE: Not written by game, available for ROM hacking", "SRAM Bank 1")

        # ========== SRAM BANK 2-3 (PC Boxes) ==========
        # SECTION "Boxes 1-7", SRAM (Bank 2)
        bank2_start = SRAM_BANK_SIZE * 2
        self._add_region("PC Boxes 1-7", bank2_start, BOX_SIZE * 7, 2, "structure",
                        f"Pokemon storage boxes 1-7 ({MONS_PER_BOX} Pokemon each)",
                        "Boxes 1-7")

        remaining = SRAM_BANK_SIZE - (BOX_SIZE * 7)
        if remaining > 0:
            self._add_region("Unused (SAFE)", bank2_start + BOX_SIZE * 7, remaining, 2, "safe",
                            "✓ SAFE: Not written by game, available for ROM hacking", "Boxes 1-7")

        # SECTION "Boxes 8-14", SRAM (Bank 3)
        bank3_start = SRAM_BANK_SIZE * 3
        self._add_region("PC Boxes 8-14", bank3_start, BOX_SIZE * 7, 3, "structure",
                        f"Pokemon storage boxes 8-14 ({MONS_PER_BOX} Pokemon each)",
                        "Boxes 8-14")

        remaining = SRAM_BANK_SIZE - (BOX_SIZE * 7)
        if remaining > 0:
            self._add_region("Unused (SAFE)", bank3_start + BOX_SIZE * 7, remaining, 3, "safe",
                            "✓ SAFE: Not written by game, available for ROM hacking", "Boxes 8-14")

        # ========== SRAM BANKS 4-7 (Mobile Data) ==========
        for bank_num in range(4, 8):
            bank_start = SRAM_BANK_SIZE * bank_num
            section_name = f"SRAM Mobile {bank_num - 3}"
            self._add_region(
                f"Mobile Data Bank {bank_num - 3}",
                bank_start,
                SRAM_BANK_SIZE,
                bank_num,
                "data",
                "Mobile adapter functionality (networking, rankings, trade offers)",
                section_name
            )

    def get_regions_by_bank(self, bank: int) -> List[MemoryRegion]:
        """Get all regions in a specific bank"""
        return [r for r in self.regions if r.bank == bank]

    def get_region_at_offset(self, offset: int) -> Optional[MemoryRegion]:
        """Find region containing the given offset"""
        for region in self.regions:
            if region.start <= offset < region.end:
                return region
        return None

    def read_region_data(self, region: MemoryRegion) -> Optional[bytes]:
        """Read actual data from save file for a region"""
        if self.sav_data and region.start < len(self.sav_data):
            end = min(region.end, len(self.sav_data))
            return self.sav_data[region.start:end]
        return None


class SRAMViewer:
    """Interactive TUI for viewing SRAM memory map"""

    def __init__(self, sav_path: Optional[str] = None):
        self.console = Console()
        self.parser = SRAMParser(sav_path)
        self.current_bank = 0
        self.selected_region_idx = 0
        self.sav_path = sav_path

    def create_header(self) -> Panel:
        """Create header panel"""
        text = Text()
        text.append("POKÉMON CRYSTAL SRAM MEMORY MAP\n", style="bold cyan")
        text.append("Game Boy Assembly Context • 8 Banks × 8KB = 32KB Total\n", style="dim")
        text.append("SRAM Region: $A000-$BFFF per bank (battery-backed cartridge RAM)", style="dim italic")

        if self.sav_path:
            text.append(f"\n\nSave File: {self.sav_path}", style="yellow")

        return Panel(text, box=box.DOUBLE, border_style="cyan")

    def create_bank_selector(self) -> Panel:
        """Create bank selection panel"""
        banks = []
        for i in range(NUM_SRAM_BANKS):
            regions = self.parser.get_regions_by_bank(i)
            used = sum(r.size for r in regions if r.category in ["data", "backup", "structure"])
            pct = (used / SRAM_BANK_SIZE) * 100

            style = "bold white on blue" if i == self.current_bank else "white"
            banks.append(Text(f" Bank {i} ({pct:5.1f}%) ", style=style))

        return Panel(
            Columns(banks, equal=True, expand=True),
            title="[bold]SRAM Banks[/bold]",
            border_style="blue"
        )

    def create_visual_map(self, bank: int, chars_per_row: int = 80) -> Panel:
        """Create ASCII visual memory map for a bank"""
        regions = self.parser.get_regions_by_bank(bank)

        # Show 64 bytes per row, which with spacing fits in ~80 columns
        bytes_per_row = 64
        num_rows = SRAM_BANK_SIZE // bytes_per_row  # 128 rows total

        # Build character map
        segments = []
        for region in sorted(regions, key=lambda r: r.start):
            local_start = region.start % SRAM_BANK_SIZE
            local_end = (region.end % SRAM_BANK_SIZE) or SRAM_BANK_SIZE

            if region.category == "data":
                char, style = "█", "green"
            elif region.category == "structure":
                char, style = "█", "bright_green"
            elif region.category == "backup":
                char, style = "▓", "yellow"
            elif region.category == "padding":
                char, style = "░", "dim"
            elif region.category == "safe":
                char, style = "·", "blue"
            elif region.category == "scratch":
                char, style = "░", "red"
            else:
                char, style = "?", "white"

            segments.append((local_start, local_end, char, style))

        # Render the map
        lines = []

        for row in range(num_rows):
            row_start = row * bytes_per_row
            row_end = row_start + bytes_per_row
            addr = SRAM_BASE_ADDR + row_start

            # Build the line
            line = Text(f"${addr:04X} ", style="dim")

            # Build character representation of this row
            for byte_offset in range(bytes_per_row):
                byte_addr = row_start + byte_offset

                # Find which segment this byte belongs to
                char_to_use = ' '
                style_to_use = None

                for seg_start, seg_end, char, style in segments:
                    if seg_start <= byte_addr < seg_end:
                        char_to_use = char
                        style_to_use = style
                        break

                # Append the character (grouped for better visual)
                if byte_offset % 4 == 0 and byte_offset > 0:
                    line.append(" ")  # Space every 4 characters for readability

                if style_to_use:
                    line.append(char_to_use, style=style_to_use)
                else:
                    line.append(char_to_use)

            lines.append(line)

        # Legend
        legend = Text("\n")
        legend.append("█", style="green")
        legend.append(" Data  ")
        legend.append("▓", style="yellow")
        legend.append(" Backup  ")
        legend.append("░", style="dim")
        legend.append(" Padding  ")
        legend.append("·", style="blue")
        legend.append(" Safe  ")
        legend.append("░", style="red")
        legend.append(" Volatile")

        content = Group(*lines, legend)

        return Panel(
            content,
            title=f"[bold]Bank {bank} Visual Map ($A000-$BFFF)[/bold]",
            border_style="magenta"
        )

    def create_regions_table(self, bank: int) -> Panel:
        """Create table of memory regions for a bank"""
        regions = self.parser.get_regions_by_bank(bank)

        table = Table(box=box.SIMPLE, show_header=True, header_style="bold cyan")
        table.add_column("Address", style="cyan", width=18)
        table.add_column("Size", style="yellow", width=12)
        table.add_column("Type", width=10)
        table.add_column("Name", style="bold")

        for region in sorted(regions, key=lambda r: r.start):
            # Category style
            if region.category == "data":
                type_style = "green"
            elif region.category == "structure":
                type_style = "bright_green"
            elif region.category == "backup":
                type_style = "yellow"
            elif region.category == "padding":
                type_style = "dim"
            else:
                type_style = "red"

            # Size formatting
            if region.size >= 1024:
                size_str = f"{region.size} ({region.size/1024:.2f}K)"
            else:
                size_str = f"{region.size}"

            table.add_row(
                f"${region.gb_addr:04X}-${region.gb_addr_end-1:04X}",
                size_str,
                Text(region.category.upper()[:8], style=type_style),
                region.name
            )

        return Panel(
            table,
            title=f"[bold]Bank {bank} Memory Regions[/bold]",
            border_style="cyan"
        )

    def create_statistics(self) -> Panel:
        """Create statistics panel"""
        table = Table(box=box.SIMPLE, show_header=False)
        table.add_column("Label", style="cyan")
        table.add_column("Value", style="bold white")

        # Overall stats
        total_data = sum(r.size for r in self.parser.regions if r.category in ["data", "structure"])
        total_backup = sum(r.size for r in self.parser.regions if r.category == "backup")
        total_padding = sum(r.size for r in self.parser.regions if r.category == "padding")
        total_safe = sum(r.size for r in self.parser.regions if r.category == "safe")
        total_scratch = sum(r.size for r in self.parser.regions if r.category == "scratch")
        total_used = total_data + total_backup

        table.add_row("Total SRAM", f"{TOTAL_SRAM_SIZE} bytes ({TOTAL_SRAM_SIZE/1024:.0f}KB)")
        table.add_row("Data", f"{total_data} bytes ({total_data/TOTAL_SRAM_SIZE*100:.1f}%)")
        table.add_row("Backup", f"{total_backup} bytes ({total_backup/TOTAL_SRAM_SIZE*100:.1f}%)")
        table.add_row("Used", f"{total_used} bytes ({total_used/TOTAL_SRAM_SIZE*100:.1f}%)")
        table.add_row("Padding", f"{total_padding} bytes ({total_padding/TOTAL_SRAM_SIZE*100:.1f}%)")
        table.add_row("", "")
        table.add_row("Safe Unused", f"{total_safe} bytes ({total_safe/TOTAL_SRAM_SIZE*100:.1f}%)", style="blue")
        table.add_row("Volatile", f"{total_scratch} bytes ({total_scratch/TOTAL_SRAM_SIZE*100:.1f}%)", style="red")
        table.add_row("", "")
        table.add_row("Regions", str(len(self.parser.regions)))

        return Panel(table, title="[bold]Statistics[/bold]", subtitle="[dim]Safe = ROM hack friendly[/dim]", border_style="green")

    def create_layout(self) -> Layout:
        """Create the main layout"""
        layout = Layout()

        layout.split_column(
            Layout(name="header", size=7),
            Layout(name="banks", size=3),
            Layout(name="main"),
            Layout(name="footer", size=3)
        )

        layout["main"].split_row(
            Layout(name="left", ratio=2),
            Layout(name="right", ratio=1)
        )

        layout["left"].split_column(
            Layout(name="visual", ratio=2),
            Layout(name="regions", ratio=3)
        )

        # Populate
        layout["header"].update(self.create_header())
        layout["banks"].update(self.create_bank_selector())
        layout["visual"].update(self.create_visual_map(self.current_bank))
        layout["regions"].update(self.create_regions_table(self.current_bank))
        layout["right"].update(self.create_statistics())

        # Footer
        footer_text = Text()
        footer_text.append("Controls: ", style="bold")
        footer_text.append("[0-7]", style="cyan")
        footer_text.append(" Select Bank  ")
        footer_text.append("[Q]", style="cyan")
        footer_text.append(" Quit   ")
        footer_text.append("·", style="blue")
        footer_text.append("=Safe ", style="blue")
        footer_text.append("░", style="red")
        footer_text.append("=Volatile", style="red")
        layout["footer"].update(Panel(footer_text, border_style="dim"))

        return layout

    def run(self, interactive: bool = True):
        """Run the interactive viewer"""
        if interactive:
            try:
                import sys
                import tty
                import termios

                layout = self.create_layout()
                self.console.print(layout)

                # Simple interaction loop
                self.console.print("\n[dim]Press any key to cycle banks, Q to quit...[/dim]")

                old_settings = termios.tcgetattr(sys.stdin)
                try:
                    tty.setcbreak(sys.stdin.fileno())
                    while True:
                        char = sys.stdin.read(1).lower()

                        if char == 'q':
                            break
                        elif char in '01234567':
                            self.current_bank = int(char)
                            self.console.clear()
                            layout = self.create_layout()
                            self.console.print(layout)
                            self.console.print("\n[dim]Press any key to cycle banks, Q to quit...[/dim]")
                        elif char == ' ':
                            self.current_bank = (self.current_bank + 1) % NUM_SRAM_BANKS
                            self.console.clear()
                            layout = self.create_layout()
                            self.console.print(layout)
                            self.console.print("\n[dim]Press any key to cycle banks, Q to quit...[/dim]")
                finally:
                    termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old_settings)
                return

            except (ImportError, OSError, termios.error):
                # Fall through to non-interactive mode
                pass

        # Non-interactive mode: display all banks
        self.console.print(self.create_header())
        self.console.print()
        self.console.print(self.create_statistics())
        self.console.print()

        for bank in range(NUM_SRAM_BANKS):
            self.current_bank = bank
            self.console.print(self.create_bank_selector())
            self.console.print(self.create_regions_table(bank))
            self.console.print(self.create_visual_map(bank))
            self.console.print()


def main():
    """Main entry point"""
    import argparse

    parser = argparse.ArgumentParser(description="SRAM Memory Map Viewer for Pokémon Crystal")
    parser.add_argument("sav_file", nargs="?", default="pokecrystal.sav",
                       help="Path to .sav file (default: pokecrystal.sav)")
    parser.add_argument("--all", "-a", action="store_true",
                       help="Display all banks (non-interactive mode)")
    parser.add_argument("--bank", "-b", type=int, metavar="N",
                       help="Display only bank N (0-7)")

    args = parser.parse_args()

    sav_path = args.sav_file
    if not Path(sav_path).exists():
        console = Console()
        console.print(f"[yellow]Warning: Save file not found: {sav_path}[/yellow]")
        console.print("[dim]Showing memory map structure only...[/dim]\n")
        sav_path = None

    viewer = SRAMViewer(sav_path)

    if args.bank is not None:
        if 0 <= args.bank < NUM_SRAM_BANKS:
            viewer.current_bank = args.bank
            viewer.console.print(viewer.create_header())
            viewer.console.print()
            viewer.console.print(viewer.create_bank_selector())
            viewer.console.print(viewer.create_regions_table(args.bank))
            viewer.console.print(viewer.create_visual_map(args.bank))
        else:
            viewer.console.print(f"[red]Error: Bank must be 0-{NUM_SRAM_BANKS-1}[/red]")
    elif args.all:
        viewer.run(interactive=False)
    else:
        viewer.run(interactive=True)


if __name__ == "__main__":
    main()