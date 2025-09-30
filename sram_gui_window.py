#!/usr/bin/env python3
"""
SRAM Memory Map Visualizer - Graphical Window Version
Shows a comprehensive map of Pokémon Crystal save file memory allocation
"""

import tkinter as tk
from tkinter import ttk, scrolledtext
from dataclasses import dataclass
from typing import List, Dict
import sys

# Game Boy SRAM constants
SRAM_BANK_SIZE = 8192  # 8KB per bank
SRAM_NUM_BANKS = 8     # 8 banks total
SRAM_BASE_ADDR = 0xA000

@dataclass
class MemoryRegion:
    """Represents a region of SRAM memory"""
    name: str
    start: int          # Offset in save file (linear)
    size: int
    bank: int           # SRAM bank number (0-7)
    gb_addr: int        # Game Boy address space ($Axxxxxx)
    category: str       # "data", "padding", "safe", "scratch", "backup", "structure"
    description: str = ""
    asm_section: str = ""

    @property
    def end(self) -> int:
        return self.start + self.size

    @property
    def is_safe_for_romhacking(self) -> bool:
        return self.category == "safe"

    @property
    def is_volatile(self) -> bool:
        return self.category == "scratch"


class SRAMParser:
    """Parses SRAM structure based on ram/sram.asm"""

    def __init__(self):
        self.regions: List[MemoryRegion] = []
        self._build_memory_map()

    def _add_region(self, name: str, start: int, size: int, bank: int,
                   category: str, description: str = "", asm_section: str = ""):
        """Add a memory region to the map"""
        local_offset = start % SRAM_BANK_SIZE
        gb_addr = SRAM_BASE_ADDR + local_offset

        self.regions.append(MemoryRegion(
            name=name,
            start=start,
            size=size,
            bank=bank,
            gb_addr=gb_addr,
            category=category,
            description=description,
            asm_section=asm_section
        ))

    def _build_memory_map(self):
        """Build comprehensive SRAM memory map based on ram/sram.asm"""

        # Bank 0 - Mail, Mystery Gift, and Backup Save
        offset = 0

        # VOLATILE Scratch memory ($A000-$A5FF) - 1536 bytes
        self._add_region("sScratch (VOLATILE)", offset, 0x600, 0, "scratch",
                        "⚠️  VOLATILE: Temp tile buffer, constantly overwritten during gameplay",
                        "Scratch")
        offset += 0x600

        # Party Mail (6 * 47 = 282 bytes)
        mail_size = 6 * 47
        self._add_region("sPartyMail", offset, mail_size, 0, "data",
                        "Mail attached to party Pokémon", "SRAM Bank 0")
        offset += mail_size

        # Party Mail Backup (6 * 47 = 282 bytes)
        self._add_region("sPartyMailBackup", offset, mail_size, 0, "backup",
                        "Backup copy of party mail", "SRAM Bank 0")
        offset += mail_size

        # Mailboxes (10 * 47 + 1 = 471 bytes)
        mailbox_size = 10 * 47 + 1
        self._add_region("sMailboxes", offset, mailbox_size, 0, "data",
                        "Player's mailbox storage", "SRAM Bank 0")
        offset += mailbox_size

        # Mailboxes Backup
        self._add_region("sMailboxesBackup", offset, mailbox_size, 0, "backup",
                        "Backup copy of mailboxes", "SRAM Bank 0")
        offset += mailbox_size

        # Mystery Gift Data (~100 bytes estimated)
        mystery_gift_size = 100
        self._add_region("sMysteryGiftData", offset, mystery_gift_size, 0, "data",
                        "Mystery Gift event data", "SRAM Bank 0")
        offset += mystery_gift_size

        # Padding before RTC
        self._add_region("Padding", offset, 48, 0, "padding", "", "SRAM Bank 0")
        offset += 48

        # RTC Status (10 bytes)
        self._add_region("sRTCStatusFlags", offset, 10, 0, "data",
                        "Real-time clock status", "SRAM Bank 0")
        offset += 10

        # Safe unused memory before Backup Save
        backup_actual_start = 0xB200 - SRAM_BASE_ADDR  # Based on layout.link org $b200
        if offset < backup_actual_start:
            self._add_region("Unused (SAFE)", offset, backup_actual_start - offset, 0, "safe",
                            "✓ SAFE: Not written by game, available for ROM hacking", "SRAM Bank 0")
            offset = backup_actual_start

        # Backup Save section (based on wram structures)
        BACKUP_OPTIONS_SIZE = 8
        BACKUP_PLAYER_DATA_SIZE = 600
        BACKUP_CUR_MAP_DATA_SIZE = 200
        BACKUP_POKEMON_DATA_SIZE = 1200

        backup_game_data_size = (BACKUP_PLAYER_DATA_SIZE +
                                BACKUP_CUR_MAP_DATA_SIZE +
                                BACKUP_POKEMON_DATA_SIZE)

        self._add_region("sBackupOptions", offset, BACKUP_OPTIONS_SIZE, 0, "backup",
                        "Backup of game options", "Backup Save")
        offset += BACKUP_OPTIONS_SIZE

        self._add_region("sBackupCheckValue1", offset, 1, 0, "backup",
                        "Save corruption check value", "Backup Save")
        offset += 1

        self._add_region("sBackupGameData", offset, backup_game_data_size, 0, "backup",
                        "Backup of player, map, and Pokémon data", "Backup Save")
        offset += backup_game_data_size

        # Padding and checksum
        self._add_region("Padding", offset, 0x18A, 0, "padding", "", "Backup Save")
        offset += 0x18A

        self._add_region("sBackupChecksum", offset, 2, 0, "backup",
                        "Backup save checksum", "Backup Save")
        offset += 2

        self._add_region("sBackupCheckValue2", offset, 1, 0, "backup",
                        "Second corruption check", "Backup Save")
        offset += 1

        self._add_region("sStackTop", offset, 2, 0, "backup",
                        "Stack pointer backup", "Backup Save")
        offset += 2

        # Safe unused at end of Bank 0
        if offset < SRAM_BANK_SIZE:
            self._add_region("Unused (SAFE)", offset, SRAM_BANK_SIZE - offset, 0, "safe",
                            "✓ SAFE: Not written by game", "SRAM Bank 0")

        # Bank 1 - Main Save
        offset = SRAM_BANK_SIZE

        # Main save structure (mirrors backup)
        self._add_region("sOptions", offset, BACKUP_OPTIONS_SIZE, 1, "data",
                        "Game options", "Save")
        offset += BACKUP_OPTIONS_SIZE

        self._add_region("sCheckValue1", offset, 1, 1, "data",
                        "Save corruption check", "Save")
        offset += 1

        self._add_region("sGameData", offset, backup_game_data_size, 1, "data",
                        "Player, map, and Pokémon data", "Save")
        offset += backup_game_data_size

        self._add_region("Padding", offset, 0x18A, 1, "padding", "", "Save")
        offset += 0x18A

        self._add_region("sChecksum", offset, 2, 1, "data",
                        "Main save checksum", "Save")
        offset += 2

        # Nuzlocke data (committed/saved)
        nuzlocke_saved_size = 32 + 128 + 32 + 1  # encounter flags + first encounters + caught flags + pokeballs flag
        self._add_region("Nuzlocke Data (Saved)", offset, nuzlocke_saved_size, 1, "structure",
                        "Committed Nuzlocke tracking data", "Save")
        offset += nuzlocke_saved_size

        # Nuzlocke data (temporary/uncommitted)
        nuzlocke_temp_size = 32 + 128 + 32  # No pokeballs flag in temp
        self._add_region("Nuzlocke Data (Temp)", offset, nuzlocke_temp_size, 1, "structure",
                        "⚠️  Uncommitted Nuzlocke data (cleared on load)", "Save")
        offset += nuzlocke_temp_size

        self._add_region("sCheckValue2", offset, 1, 1, "data",
                        "Second corruption check", "Save")
        offset += 1

        # Safe unused in Bank 1
        box_start = SRAM_BANK_SIZE * 2
        if offset < box_start:
            self._add_region("Unused (SAFE)", offset, box_start - offset, 1, "safe",
                            "✓ SAFE: Not written by game", "Save")

        # Bank 1 continued - Active Box and Link Battle
        offset = box_start

        box_size = 32 * 48  # 32 Pokémon * 48 bytes
        self._add_region("sBox (Active)", offset, box_size, 1, "structure",
                        "Currently active PC box", "Active Box")
        offset += box_size

        self._add_region("Padding", offset, 0x100, 1, "padding", "", "Active Box")
        offset += 0x100

        # Link Battle Stats
        link_battle_size = 6 + (5 * 34)  # 6 bytes stats + 5 records
        self._add_region("sLinkBattleStats", offset, link_battle_size, 1, "data",
                        "Link battle win/loss records", "Link Battle Data")
        offset += link_battle_size

        # Safe unused before HOF
        hof_start = SRAM_BANK_SIZE * 3
        if offset < hof_start:
            self._add_region("Unused (SAFE)", offset, hof_start - offset, 1, "safe",
                            "✓ SAFE: Not written by game", "Link Battle Data")

        # Bank 2 - Hall of Fame
        offset = hof_start

        hof_size = 30 * 98  # 30 teams * 98 bytes
        self._add_region("sHallOfFame", offset, hof_size, 2, "structure",
                        "Hall of Fame teams", "SRAM Hall of Fame")
        offset += hof_size

        # Safe unused in Bank 2
        crystal_start = SRAM_BANK_SIZE * 4
        if offset < crystal_start:
            self._add_region("Unused (SAFE)", offset, crystal_start - offset, 2, "safe",
                            "✓ SAFE: Not written by game", "SRAM Hall of Fame")

        # Bank 3 - Crystal Data and Battle Tower
        offset = crystal_start

        self._add_region("sGSBallFlag", offset, 1, 3, "data",
                        "GS Ball event flag", "SRAM Crystal Data")
        offset += 1

        crystal_data_size = 7
        self._add_region("sCrystalData", offset, crystal_data_size, 3, "data",
                        "Crystal version data", "SRAM Crystal Data")
        offset += crystal_data_size

        self._add_region("sGSBallFlagBackup", offset, 1, 3, "backup",
                        "GS Ball backup", "SRAM Crystal Data")
        offset += 1

        # Battle Tower
        battle_tower_size = 200  # Estimated
        self._add_region("sBattleTowerData", offset, battle_tower_size, 3, "data",
                        "Battle Tower challenge data", "SRAM Battle Tower")
        offset += battle_tower_size

        # PC Boxes start
        boxes_start = SRAM_BANK_SIZE * 5
        if offset < boxes_start:
            self._add_region("Unused (SAFE)", offset, boxes_start - offset, 3, "safe",
                            "✓ SAFE: Not written by game", "SRAM Battle Tower")

        # Banks 4-5: PC Boxes (14 boxes total, 7 per bank)
        offset = boxes_start
        for box_num in range(1, 15):
            bank = 4 if box_num <= 7 else 5
            self._add_region(f"sBox{box_num}", offset, box_size, bank, "structure",
                            f"PC Box {box_num}", f"Boxes {'1-7' if bank == 4 else '8-14'}")
            offset += box_size

        # Banks 6-7: Mobile adapter data (mostly unused in international versions)
        mobile_start = SRAM_BANK_SIZE * 6
        for bank in [6, 7]:
            bank_offset = SRAM_BANK_SIZE * bank
            self._add_region(f"Mobile Data Bank {bank}", bank_offset, SRAM_BANK_SIZE, bank, "data",
                            "Mobile adapter/online features (unused internationally)", f"SRAM Mobile {bank - 5}")

    def get_regions_by_bank(self, bank: int) -> List[MemoryRegion]:
        """Get all regions in a specific bank"""
        return [r for r in self.regions if r.bank == bank]

    def get_bank_stats(self, bank: int) -> Dict:
        """Calculate statistics for a bank"""
        regions = self.get_regions_by_bank(bank)

        total_used = sum(r.size for r in regions if r.category in ["data", "structure", "backup"])
        total_padding = sum(r.size for r in regions if r.category == "padding")
        total_safe = sum(r.size for r in regions if r.category == "safe")
        total_scratch = sum(r.size for r in regions if r.category == "scratch")

        return {
            "used": total_used,
            "padding": total_padding,
            "safe": total_safe,
            "scratch": total_scratch,
            "total": SRAM_BANK_SIZE,
            "used_pct": (total_used / SRAM_BANK_SIZE) * 100,
            "padding_pct": (total_padding / SRAM_BANK_SIZE) * 100,
            "safe_pct": (total_safe / SRAM_BANK_SIZE) * 100,
            "scratch_pct": (total_scratch / SRAM_BANK_SIZE) * 100
        }


class SRAMVisualizerGUI:
    """Graphical window interface for SRAM visualization"""

    def __init__(self, root):
        self.root = root
        self.root.title("Pokémon Crystal SRAM Memory Map")
        self.root.geometry("1200x800")

        self.parser = SRAMParser()
        self.current_bank = 0

        self.setup_ui()
        self.update_display()

    def setup_ui(self):
        """Setup the GUI layout"""

        # Top controls
        control_frame = ttk.Frame(self.root, padding="10")
        control_frame.grid(row=0, column=0, sticky="ew")

        ttk.Label(control_frame, text="Bank:").pack(side=tk.LEFT, padx=5)

        self.bank_var = tk.IntVar(value=0)
        bank_spinbox = ttk.Spinbox(
            control_frame,
            from_=0,
            to=7,
            textvariable=self.bank_var,
            command=self.on_bank_change,
            width=5
        )
        bank_spinbox.pack(side=tk.LEFT, padx=5)

        ttk.Button(control_frame, text="Refresh", command=self.update_display).pack(side=tk.LEFT, padx=5)

        # Main content area with notebook tabs
        self.notebook = ttk.Notebook(self.root)
        self.notebook.grid(row=1, column=0, sticky="nsew", padx=10, pady=10)

        # Tab 1: Visual Map
        map_frame = ttk.Frame(self.notebook)
        self.notebook.add(map_frame, text="Visual Map")

        self.canvas = tk.Canvas(map_frame, bg="black", width=1150, height=600)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        map_scroll = ttk.Scrollbar(map_frame, orient=tk.VERTICAL, command=self.canvas.yview)
        map_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.canvas.configure(yscrollcommand=map_scroll.set)

        # Tab 2: Statistics
        stats_frame = ttk.Frame(self.notebook)
        self.notebook.add(stats_frame, text="Statistics")

        self.stats_text = scrolledtext.ScrolledText(stats_frame, width=80, height=30, font=("Courier", 10))
        self.stats_text.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Tab 3: Region List
        list_frame = ttk.Frame(self.notebook)
        self.notebook.add(list_frame, text="Regions")

        self.region_tree = ttk.Treeview(
            list_frame,
            columns=("Address", "Size", "Category", "Description"),
            show="tree headings"
        )
        self.region_tree.heading("#0", text="Name")
        self.region_tree.heading("Address", text="GB Address")
        self.region_tree.heading("Size", text="Size")
        self.region_tree.heading("Category", text="Type")
        self.region_tree.heading("Description", text="Description")

        self.region_tree.column("#0", width=200)
        self.region_tree.column("Address", width=100)
        self.region_tree.column("Size", width=80)
        self.region_tree.column("Category", width=100)
        self.region_tree.column("Description", width=400)

        self.region_tree.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        tree_scroll = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.region_tree.yview)
        tree_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.region_tree.configure(yscrollcommand=tree_scroll.set)

        # Configure grid weights
        self.root.grid_rowconfigure(1, weight=1)
        self.root.grid_columnconfigure(0, weight=1)

    def on_bank_change(self):
        """Handle bank selection change"""
        self.current_bank = self.bank_var.get()
        self.update_display()

    def update_display(self):
        """Update all displays for current bank"""
        self.draw_visual_map()
        self.update_statistics()
        self.update_region_list()

    def draw_visual_map(self):
        """Draw the visual memory map on canvas"""
        self.canvas.delete("all")

        regions = self.parser.get_regions_by_bank(self.current_bank)

        # Draw title
        self.canvas.create_text(
            575, 20,
            text=f"SRAM Bank {self.current_bank} Memory Map (${SRAM_BASE_ADDR:04X}-${SRAM_BASE_ADDR + SRAM_BANK_SIZE - 1:04X})",
            fill="white",
            font=("Courier", 14, "bold")
        )

        # Visual parameters
        bytes_per_row = 64
        cell_size = 16
        start_x = 80
        start_y = 60

        # Draw address labels
        for row in range(0, SRAM_BANK_SIZE, bytes_per_row):
            addr = SRAM_BASE_ADDR + row
            y = start_y + (row // bytes_per_row) * cell_size
            self.canvas.create_text(
                10, y + cell_size // 2,
                text=f"${addr:04X}",
                fill="gray",
                font=("Courier", 8),
                anchor="w"
            )

        # Draw memory cells
        category_colors = {
            "data": "#00ff00",          # Green
            "structure": "#00ff88",     # Bright green
            "backup": "#ffff00",        # Yellow
            "padding": "#404040",       # Dark gray
            "safe": "#0088ff",          # Blue
            "scratch": "#ff4444"        # Red
        }

        for row in range(0, SRAM_BANK_SIZE, bytes_per_row):
            for col in range(bytes_per_row):
                byte_addr = row + col

                # Find which region this byte belongs to
                color = "#000000"  # Default black
                for region in regions:
                    local_start = region.start % SRAM_BANK_SIZE
                    local_end = (region.end % SRAM_BANK_SIZE) or SRAM_BANK_SIZE

                    if local_start <= byte_addr < local_end:
                        color = category_colors.get(region.category, "#888888")
                        break

                x = start_x + col * cell_size
                y = start_y + (row // bytes_per_row) * cell_size

                self.canvas.create_rectangle(
                    x, y, x + cell_size - 1, y + cell_size - 1,
                    fill=color,
                    outline=""
                )

        # Draw legend
        legend_y = start_y + ((SRAM_BANK_SIZE // bytes_per_row) + 2) * cell_size
        legend_items = [
            ("Data", "data"),
            ("Structure", "structure"),
            ("Backup", "backup"),
            ("Padding", "padding"),
            ("Safe Unused", "safe"),
            ("Volatile Scratch", "scratch")
        ]

        self.canvas.create_text(
            20, legend_y,
            text="Legend:",
            fill="white",
            font=("Courier", 10, "bold"),
            anchor="w"
        )

        legend_x = 20
        legend_y += 20
        for label, category in legend_items:
            # Color box
            self.canvas.create_rectangle(
                legend_x, legend_y,
                legend_x + 15, legend_y + 15,
                fill=category_colors[category],
                outline="white"
            )
            # Label
            self.canvas.create_text(
                legend_x + 20, legend_y + 7,
                text=label,
                fill="white",
                font=("Courier", 9),
                anchor="w"
            )
            legend_x += 150

        # Update scroll region
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def update_statistics(self):
        """Update the statistics tab"""
        self.stats_text.delete(1.0, tk.END)

        stats = self.parser.get_bank_stats(self.current_bank)

        output = f"SRAM Bank {self.current_bank} Statistics\n"
        output += "=" * 60 + "\n\n"
        output += f"Total Bank Size: {SRAM_BANK_SIZE:,} bytes (8 KB)\n"
        output += f"Game Boy Address: ${SRAM_BASE_ADDR:04X}-${SRAM_BASE_ADDR + SRAM_BANK_SIZE - 1:04X}\n\n"

        output += "Memory Usage:\n"
        output += f"  Data/Structure: {stats['used']:>6,} bytes ({stats['used_pct']:5.1f}%)\n"
        output += f"  Backup Data:    {stats['used']:>6,} bytes (included in Data)\n"
        output += f"  Padding:        {stats['padding']:>6,} bytes ({stats['padding_pct']:5.1f}%)\n"
        output += f"  Safe Unused:    {stats['safe']:>6,} bytes ({stats['safe_pct']:5.1f}%) ✓\n"
        output += f"  Volatile:       {stats['scratch']:>6,} bytes ({stats['scratch_pct']:5.1f}%) ⚠️\n\n"

        total_unused_pct = stats['safe_pct'] + stats['scratch_pct'] + stats['padding_pct']
        output += f"Total Unused: {total_unused_pct:.1f}%\n"
        output += f"  └─ Safe for ROM hacking: {stats['safe_pct']:.1f}%\n"
        output += f"  └─ Volatile (will be overwritten): {stats['scratch_pct']:.1f}%\n\n"

        output += "Region Breakdown:\n"
        output += "-" * 60 + "\n"

        regions = sorted(
            self.parser.get_regions_by_bank(self.current_bank),
            key=lambda r: r.start
        )

        for region in regions:
            local_offset = region.start % SRAM_BANK_SIZE
            gb_addr = SRAM_BASE_ADDR + local_offset

            safety = ""
            if region.is_safe_for_romhacking:
                safety = " ✓ SAFE"
            elif region.is_volatile:
                safety = " ⚠️ VOLATILE"

            output += f"\n${gb_addr:04X} - ${gb_addr + region.size - 1:04X}  "
            output += f"{region.size:>5} bytes  [{region.category:>10}]{safety}\n"
            output += f"  {region.name}\n"
            if region.description:
                output += f"  {region.description}\n"

        self.stats_text.insert(1.0, output)

    def update_region_list(self):
        """Update the region list tab"""
        # Clear existing items
        for item in self.region_tree.get_children():
            self.region_tree.delete(item)

        regions = sorted(
            self.parser.get_regions_by_bank(self.current_bank),
            key=lambda r: r.start
        )

        for region in regions:
            local_offset = region.start % SRAM_BANK_SIZE
            gb_addr = SRAM_BASE_ADDR + local_offset

            self.region_tree.insert(
                "",
                tk.END,
                text=region.name,
                values=(
                    f"${gb_addr:04X}",
                    f"{region.size} bytes",
                    region.category,
                    region.description
                )
            )


def main():
    """Main entry point"""
    root = tk.Tk()
    app = SRAMVisualizerGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()