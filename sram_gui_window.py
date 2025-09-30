#!/usr/bin/env python3
"""
SRAM Memory Map Visualizer - Graphical Window Version
Shows a comprehensive map of Pokémon Crystal save file memory allocation
"""

import tkinter as tk
from tkinter import ttk, scrolledtext
from dataclasses import dataclass
from typing import List, Dict, Optional
import sys
import argparse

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

        # Zoom state (1=Region, 2=Block, 3=Byte)
        self.zoom_level = 1
        self.zoom_offset = 0  # For byte view scrolling

        # Performance caching
        self._byte_color_cache = {}  # bank -> color array
        self._stats_cache = {}  # bank -> stats dict
        self._last_visible_tab = None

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

        # Zoom controls
        ttk.Separator(control_frame, orient=tk.VERTICAL).pack(side=tk.LEFT, padx=10, fill=tk.Y)
        ttk.Label(control_frame, text="Zoom:").pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="-", command=self.zoom_out, width=3).pack(side=tk.LEFT, padx=2)
        self.zoom_label = ttk.Label(control_frame, text="Region View", width=15)
        self.zoom_label.pack(side=tk.LEFT, padx=2)
        ttk.Button(control_frame, text="+", command=self.zoom_in, width=3).pack(side=tk.LEFT, padx=2)

        ttk.Button(control_frame, text="Refresh", command=self.update_display).pack(side=tk.LEFT, padx=10)

        # Main content area with notebook tabs
        self.notebook = ttk.Notebook(self.root)
        self.notebook.grid(row=1, column=0, sticky="nsew", padx=10, pady=10)
        self.notebook.bind("<<NotebookTabChanged>>", self.on_tab_change)

        # Tab 1: Visual Map
        map_frame = ttk.Frame(self.notebook)
        self.notebook.add(map_frame, text="Visual Map")

        self.canvas = tk.Canvas(map_frame, bg="black", width=1150, height=600)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        map_scroll = ttk.Scrollbar(map_frame, orient=tk.VERTICAL, command=self.canvas.yview)
        map_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.canvas.configure(yscrollcommand=map_scroll.set)

        # Mouse bindings
        self.canvas.bind("<Button-1>", self.on_canvas_click)
        self.canvas.bind("<MouseWheel>", self.on_mouse_wheel)
        self.canvas.bind("<Motion>", self.on_canvas_hover)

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
        self.zoom_offset = 0  # Reset scroll on bank change
        self.update_display()

    def on_tab_change(self, event=None):
        """Handle tab change - lazy update only visible tab"""
        current_tab = self.notebook.index(self.notebook.select())
        if current_tab != self._last_visible_tab:
            self._last_visible_tab = current_tab
            self.update_display()

    def zoom_in(self):
        """Zoom in one level"""
        if self.zoom_level < 3:
            self.zoom_level += 1
            self.update_zoom_label()
            self.update_display()

    def zoom_out(self):
        """Zoom out one level"""
        if self.zoom_level > 1:
            self.zoom_level -= 1
            self.zoom_offset = 0  # Reset scroll
            self.update_zoom_label()
            self.update_display()

    def update_zoom_label(self):
        """Update zoom level label"""
        labels = {1: "Region View", 2: "Block View", 3: "Byte View"}
        self.zoom_label.config(text=labels.get(self.zoom_level, "Unknown"))

    def on_canvas_click(self, event):
        """Handle canvas click - zoom in on region or block"""
        if self.zoom_level < 3:
            self.zoom_in()

    def on_mouse_wheel(self, event):
        """Handle mouse wheel - zoom in/out"""
        if event.delta > 0:
            self.zoom_in()
        else:
            self.zoom_out()

    def on_canvas_hover(self, event):
        """Handle hover - show tooltip"""
        # TODO: Implement hover tooltips
        pass

    def update_display(self):
        """Update only the currently visible tab for performance"""
        current_tab = self.notebook.index(self.notebook.select())

        if current_tab == 0:  # Visual Map
            if self.zoom_level == 1:
                self.draw_region_view()
            elif self.zoom_level == 2:
                self.draw_block_view()
            else:
                self.draw_byte_view()
        elif current_tab == 1:  # Statistics
            self.update_statistics()
        elif current_tab == 2:  # Regions
            self.update_region_list()

    def _get_category_colors(self):
        """Return category color mapping"""
        return {
            "data": "#00ff00",          # Green
            "structure": "#00ff88",     # Bright green
            "backup": "#ffff00",        # Yellow
            "padding": "#404040",       # Dark gray
            "safe": "#0088ff",          # Blue
            "scratch": "#ff4444"        # Red
        }

    def draw_region_view(self):
        """Zoom Level 1: Draw memory as large region blocks - fastest rendering"""
        self.canvas.delete("all")

        regions = self.parser.get_regions_by_bank(self.current_bank)
        colors = self._get_category_colors()

        # Visual parameters
        start_x = 50
        start_y = 80
        width = 1050
        total_height = 500

        # Draw title
        self.canvas.create_text(
            575, 30,
            text=f"SRAM Bank {self.current_bank} - Region View (Click or scroll to zoom)",
            fill="white",
            font=("Courier", 14, "bold"),
            tags="ui"
        )

        # Draw regions as proportional blocks
        current_y = start_y
        for region in sorted(regions, key=lambda r: r.start):
            local_start = region.start % SRAM_BANK_SIZE
            proportion = region.size / SRAM_BANK_SIZE
            block_height = max(int(total_height * proportion), 3)  # Minimum 3px

            color = colors.get(region.category, "#888888")

            # Draw region block
            self.canvas.create_rectangle(
                start_x, current_y,
                start_x + width, current_y + block_height,
                fill=color,
                outline="white",
                width=1,
                tags="region"
            )

            # Draw region label if big enough
            if block_height > 20:
                gb_addr = SRAM_BASE_ADDR + local_start
                label = f"{region.name}  |  ${gb_addr:04X}  |  {region.size:,} bytes"
                self.canvas.create_text(
                    start_x + 10, current_y + block_height // 2,
                    text=label,
                    fill="white",
                    font=("Courier", 10, "bold"),
                    anchor="w",
                    tags="ui"
                )

            current_y += block_height

        # Draw legend
        self._draw_legend(start_y + total_height + 30)

        # Update scroll region
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def draw_block_view(self):
        """Zoom Level 2: Draw memory as 256-byte blocks"""
        self.canvas.delete("all")

        colors = self._get_category_colors()
        block_size = 256  # bytes per block
        num_blocks = SRAM_BANK_SIZE // block_size  # 32 blocks

        # Visual parameters
        blocks_per_row = 8
        block_width = 130
        block_height = 60
        start_x = 50
        start_y = 80

        # Draw title
        self.canvas.create_text(
            575, 30,
            text=f"SRAM Bank {self.current_bank} - Block View (256 bytes/block)",
            fill="white",
            font=("Courier", 14, "bold"),
            tags="ui"
        )

        # Build block ownership map
        regions = self.parser.get_regions_by_bank(self.current_bank)
        block_map = {}
        for block_idx in range(num_blocks):
            block_start = block_idx * block_size
            block_end = block_start + block_size

            # Find which region owns most of this block
            best_region = None
            best_overlap = 0
            for region in regions:
                local_start = region.start % SRAM_BANK_SIZE
                local_end = min((region.end % SRAM_BANK_SIZE) or SRAM_BANK_SIZE, SRAM_BANK_SIZE)

                overlap_start = max(block_start, local_start)
                overlap_end = min(block_end, local_end)
                overlap = max(0, overlap_end - overlap_start)

                if overlap > best_overlap:
                    best_overlap = overlap
                    best_region = region

            block_map[block_idx] = best_region

        # Draw blocks
        for block_idx in range(num_blocks):
            row = block_idx // blocks_per_row
            col = block_idx % blocks_per_row

            x = start_x + col * block_width
            y = start_y + row * block_height

            region = block_map[block_idx]
            color = colors.get(region.category, "#888888") if region else "#000000"

            # Draw block
            self.canvas.create_rectangle(
                x, y, x + block_width - 5, y + block_height - 5,
                fill=color,
                outline="white",
                width=1,
                tags="block"
            )

            # Draw block label
            block_addr = SRAM_BASE_ADDR + (block_idx * block_size)
            self.canvas.create_text(
                x + block_width // 2, y + 15,
                text=f"${block_addr:04X}",
                fill="white",
                font=("Courier", 9, "bold"),
                tags="ui"
            )

            if region:
                # Truncate long names
                name = region.name[:15] + "..." if len(region.name) > 15 else region.name
                self.canvas.create_text(
                    x + block_width // 2, y + 35,
                    text=name,
                    fill="white",
                    font=("Courier", 7),
                    tags="ui"
                )

        # Draw legend
        legend_y = start_y + ((num_blocks // blocks_per_row) + 1) * block_height + 20
        self._draw_legend(legend_y)

        # Update scroll region
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def draw_byte_view(self):
        """Zoom Level 3: Draw individual bytes (64 per row)"""
        self.canvas.delete("all")

        colors = self._get_category_colors()

        # Visual parameters
        bytes_per_row = 64
        cell_size = 12
        start_x = 80
        start_y = 60

        # Draw title
        self.canvas.create_text(
            575, 20,
            text=f"SRAM Bank {self.current_bank} - Byte View",
            fill="white",
            font=("Courier", 14, "bold"),
            tags="ui"
        )

        # Build byte-to-region map
        regions = self.parser.get_regions_by_bank(self.current_bank)
        byte_to_region = [None] * SRAM_BANK_SIZE

        for region in regions:
            local_start = region.start % SRAM_BANK_SIZE
            local_end = min((region.end % SRAM_BANK_SIZE) or SRAM_BANK_SIZE, SRAM_BANK_SIZE)

            for byte_addr in range(local_start, local_end):
                byte_to_region[byte_addr] = region

        # Draw address labels and memory grid
        num_rows = SRAM_BANK_SIZE // bytes_per_row

        for row in range(num_rows):
            addr = SRAM_BASE_ADDR + (row * bytes_per_row)
            y = start_y + row * cell_size

            # Address label
            self.canvas.create_text(
                10, y + cell_size // 2,
                text=f"${addr:04X}",
                fill="gray",
                font=("Courier", 7),
                anchor="w",
                tags="ui"
            )

            # Draw row of bytes
            for col in range(bytes_per_row):
                byte_idx = row * bytes_per_row + col
                region = byte_to_region[byte_idx]

                color = colors.get(region.category, "#000000") if region else "#000000"

                x = start_x + col * cell_size

                self.canvas.create_rectangle(
                    x, y,
                    x + cell_size - 1, y + cell_size - 1,
                    fill=color,
                    outline="",
                    tags="byte"
                )

        # Draw region boundaries
        for region in regions:
            local_start = region.start % SRAM_BANK_SIZE
            local_end = min((region.end % SRAM_BANK_SIZE) or SRAM_BANK_SIZE, SRAM_BANK_SIZE)

            start_row = local_start // bytes_per_row
            start_col = local_start % bytes_per_row
            end_row = (local_end - 1) // bytes_per_row
            end_col = (local_end - 1) % bytes_per_row

            x1 = start_x + start_col * cell_size
            y1 = start_y + start_row * cell_size
            x2 = start_x + (end_col + 1) * cell_size
            y2 = start_y + (end_row + 1) * cell_size

            self.canvas.create_rectangle(
                x1, y1, x2, y2,
                outline="#666666",
                width=1,
                tags="boundary"
            )

        # Draw legend
        legend_y = start_y + (num_rows + 2) * cell_size
        self._draw_legend(legend_y)

        # Update scroll region
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _draw_legend(self, y_pos):
        """Draw color legend at specified Y position"""
        colors = self._get_category_colors()
        legend_items = [
            ("Data", "data"),
            ("Structure", "structure"),
            ("Backup", "backup"),
            ("Padding", "padding"),
            ("Safe Unused", "safe"),
            ("Volatile Scratch", "scratch")
        ]

        self.canvas.create_text(
            20, y_pos,
            text="Legend:",
            fill="white",
            font=("Courier", 10, "bold"),
            anchor="w",
            tags="ui"
        )

        legend_x = 20
        legend_y = y_pos + 20
        for label, category in legend_items:
            self.canvas.create_rectangle(
                legend_x, legend_y,
                legend_x + 15, legend_y + 15,
                fill=colors[category],
                outline="white",
                tags="ui"
            )
            self.canvas.create_text(
                legend_x + 20, legend_y + 7,
                text=label,
                fill="white",
                font=("Courier", 9),
                anchor="w",
                tags="ui"
            )
            legend_x += 150

    def update_statistics(self):
        """Update the statistics tab with caching"""
        self.stats_text.delete(1.0, tk.END)

        # Use cached stats if available
        if self.current_bank not in self._stats_cache:
            self._stats_cache[self.current_bank] = self.parser.get_bank_stats(self.current_bank)

        stats = self._stats_cache[self.current_bank]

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


def generate_safety_report(parser: SRAMParser) -> str:
    """Generate a text report of safe SRAM regions for AI/developer reference"""
    output = []

    output.append("=" * 80)
    output.append("POKÉMON CRYSTAL SRAM SAFETY REPORT")
    output.append("Safe Memory Regions for ROM Hacking")
    output.append("=" * 80)
    output.append("")

    output.append("SUMMARY:")
    output.append("-" * 80)

    # Calculate totals across all banks
    total_safe = 0
    total_volatile = 0
    total_used = 0

    safe_regions = []
    volatile_regions = []

    for bank in range(SRAM_NUM_BANKS):
        regions = parser.get_regions_by_bank(bank)
        for region in regions:
            if region.category == "safe":
                total_safe += region.size
                safe_regions.append(region)
            elif region.category == "scratch":
                total_volatile += region.size
                volatile_regions.append(region)
            elif region.category in ["data", "structure", "backup"]:
                total_used += region.size

    total_sram = SRAM_BANK_SIZE * SRAM_NUM_BANKS

    output.append(f"Total SRAM: {total_sram:,} bytes ({SRAM_NUM_BANKS} banks × {SRAM_BANK_SIZE:,} bytes)")
    output.append(f"Used by game: {total_used:,} bytes ({total_used / total_sram * 100:.1f}%)")
    output.append(f"Safe for ROM hacking: {total_safe:,} bytes ({total_safe / total_sram * 100:.1f}%)")
    output.append(f"Volatile scratch: {total_volatile:,} bytes ({total_volatile / total_sram * 100:.1f}%)")
    output.append("")

    output.append("⚠️  CRITICAL WARNINGS:")
    output.append("-" * 80)
    for region in volatile_regions:
        output.append(f"• Bank {region.bank} ${region.gb_addr:04X}: {region.name}")
        output.append(f"  VOLATILE - {region.description}")
    output.append("")

    output.append("✓ SAFE REGIONS FOR ROM HACKING:")
    output.append("-" * 80)
    output.append("These regions are NOT written by the game and can be used for custom data.")
    output.append("")

    # Group safe regions by bank
    for bank in range(SRAM_NUM_BANKS):
        bank_safe = [r for r in safe_regions if r.bank == bank]
        if not bank_safe:
            continue

        output.append(f"Bank {bank}:")
        for region in sorted(bank_safe, key=lambda r: r.start):
            output.append(f"  • ${region.gb_addr:04X}-${region.gb_addr + region.size - 1:04X}  ({region.size:,} bytes)")
            if region.description:
                output.append(f"    {region.description}")
        output.append("")

    output.append("DETAILED BANK ANALYSIS:")
    output.append("-" * 80)

    for bank in range(SRAM_NUM_BANKS):
        stats = parser.get_bank_stats(bank)
        regions = parser.get_regions_by_bank(bank)

        output.append(f"\nBank {bank} (${SRAM_BASE_ADDR:04X}-${SRAM_BASE_ADDR + SRAM_BANK_SIZE - 1:04X}):")
        output.append(f"  Used: {stats['used']:>6,} bytes ({stats['used_pct']:5.1f}%)")
        output.append(f"  Safe: {stats['safe']:>6,} bytes ({stats['safe_pct']:5.1f}%)")
        output.append(f"  Volatile: {stats['scratch']:>6,} bytes ({stats['scratch_pct']:5.1f}%)")

        # List all regions
        output.append(f"  Regions:")
        for region in sorted(regions, key=lambda r: r.start):
            local_start = region.start % SRAM_BANK_SIZE
            gb_addr = SRAM_BASE_ADDR + local_start

            safety_marker = ""
            if region.is_safe_for_romhacking:
                safety_marker = " ✓ SAFE"
            elif region.is_volatile:
                safety_marker = " ⚠️  VOLATILE"

            output.append(f"    ${gb_addr:04X}-${gb_addr + region.size - 1:04X}  {region.size:>5} bytes  [{region.category:>10}]{safety_marker}")
            output.append(f"      {region.name}")

    output.append("")
    output.append("=" * 80)
    output.append("RECOMMENDATIONS FOR AI ASSISTANTS:")
    output.append("=" * 80)
    output.append("")
    output.append("When assisting with Pokémon Crystal ROM hacking:")
    output.append("")
    output.append("1. ONLY use regions marked as 'SAFE' above for adding new save data")
    output.append("2. NEVER use 'sScratch' - it's constantly overwritten during gameplay")
    output.append("3. Banks 0-2 have the most safe space available")
    output.append("4. Bank 6-7 (Mobile data) are mostly unused internationally but NOT marked safe")
    output.append("   because they may be referenced by code")
    output.append("5. Always use OpenSRAM/CloseSRAM when accessing any SRAM in assembly code")
    output.append("6. Check ram/sram.asm for the definitive SRAM layout")
    output.append("")
    output.append("Example assembly pattern for accessing SRAM:")
    output.append("  ld a, BANK(sYourData)")
    output.append("  call OpenSRAM")
    output.append("  ; ... read/write SRAM here ...")
    output.append("  call CloseSRAM")
    output.append("")
    output.append("=" * 80)

    return "\n".join(output)


def main():
    """Main entry point"""
    # Parse command-line arguments
    parser_args = argparse.ArgumentParser(
        description="Pokémon Crystal SRAM Memory Map Visualizer",
        epilog="Run without arguments to launch GUI, or use --report for text output"
    )
    parser_args.add_argument(
        "--report",
        action="store_true",
        help="Output text-based safety report instead of launching GUI"
    )

    args = parser_args.parse_args()

    # Create SRAM parser
    sram_parser = SRAMParser()

    if args.report:
        # Output report to stdout for piping
        print(generate_safety_report(sram_parser))
    else:
        # Launch GUI
        root = tk.Tk()
        app = SRAMVisualizerGUI(root)
        root.mainloop()


if __name__ == "__main__":
    main()