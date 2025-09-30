# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a Pokémon Crystal disassembly ROM hack implementing Nuzlocke mode functionality. The project is written in Game Boy assembly (RGBASM) and builds the original Pokémon Crystal ROM with custom Nuzlocke challenge features.

A Nuzlocke challenge consists of three basic rules:
1. Any Pokémon that faints must be released/boxed permanently (marked as "dead")
2. Only the first wild Pokémon encountered in each route/area can be caught
3. All Pokémon must be nicknamed

This implementation adds an optional "Duplicate clause" - if the first Pokémon in an area is already owned, the player can continue battling until encountering one they don't own.

## Build Commands

**Basic build (pokecrystal.gbc):**
```bash
make
```

**Version 1.1 build:**
```bash
make crystal11
```

**Debug build:**
```bash
make crystal_debug
```

**Clean build artifacts:**
```bash
make clean  # removes generated files
make tidy   # removes ROMs and object files
```

**Build with local RGBDS:**
```bash
make RGBDS=rgbds-0.9.3/
```

**Compare built ROM to original:**
```bash
make compare
```

## Code Architecture

### Assembly Language and Toolchain
- Written in Game Boy assembly using **RGBDS 0.9.3** (rgbasm, rgblink, rgbfix, rgbgfx)
- The ROM is assembled from `.asm` files and linked using `layout.link`
- Graphics are converted from PNG to Game Boy 2bpp/1bpp formats during build

### Project Structure
- **home/** - Core ROM code that remains in the home bank
- **engine/** - Game engine subsystems (battle, overworld, menus, events, pokemon, etc.)
- **data/** - Static game data (pokemon stats, moves, items, maps, text, trainers, etc.)
- **maps/** - Individual map files with scripts and events
- **constants/** - Assembly constants and definitions used throughout the codebase
- **ram/** - RAM layout definitions (wram.asm, sram.asm, hram.asm, vram.asm)
- **macros/** - Assembly macro definitions
- **gfx/** - Graphics source files (PNG) that are converted to Game Boy formats
- **tools/** - C programs for graphics processing and build utilities
- **audio/** - Music and sound effect data
- **mobile/** - Mobile adapter functionality (Gen 2 mobile features)

### Entry Points
- **main.asm** - Primary assembly file that includes all game sections
- **includes.asm** - Central include file that pulls in all constants and macros
- **home.asm** - Home bank code entry point
- **audio.asm** - Audio system entry point
- **ram.asm** - RAM definitions entry point

### Nuzlocke Implementation

The Nuzlocke functionality uses a "dirty data" architecture where gameplay writes to temporary SRAM, and saving commits it to permanent SRAM.

**Save Data Architecture (ram/sram.asm):**
- **Saved sections** - Committed/clean data that persists in the save file
  - `sNuzlockeEncounterFlags_Saved` (32 bytes) - Routes where encounters occurred
  - `sNuzlockeFirstEncounter_Saved` (128 bytes) - First species per route (map_id → species)
  - `sCaughtSpeciesFlags_Saved` (32 bytes) - Species caught (for dupes clause)
  - `sNuzlockeHasReceivedPokeballs` (1 byte) - Flag set when player receives first Pokéball
- **Temp sections** - Uncommitted/dirty data cleared on load, lost on reset
  - `sNuzlockeEncounterFlags_Temp` (32 bytes)
  - `sNuzlockeFirstEncounter_Temp` (128 bytes)
  - `sCaughtSpeciesFlags_Temp` (32 bytes)

**Gameplay Flow:**
1. Battle starts → `CheckAndSetNuzlockeEncounter` tracks first species (does NOT set encounter flag)
2. Player throws Pokéball → `PokeBallEffect` checks encounter flags
3. On successful catch → `SetNuzlockeCaughtFlag` writes encounter flag + species to Temp sections
4. On defeat/run → `SetNuzlockeEncounterFlag` writes encounter flag to Temp sections
5. On save → `CommitNuzlockeData` merges Temp → Saved and clears Temp
6. On load → `ClearTempNuzlockeData` clears Temp sections

**Key Timing:**
- First species is tracked at battle **start** (to record what was encountered)
- Encounter flag is set at battle **end** (catch/defeat/run) to mark route as "used"
- This allows catching during the first encounter without being blocked

**Core files:**
- `engine/items/item_effects.asm:212-489` - PokeBallEffect with Nuzlocke/dupes clause checks
- `engine/items/item_effects.asm:3215-3322` - SetNuzlockeCaughtFlag (writes to Temp)
- `engine/items/items.asm:30-36,587-605` - SetNuzlockeHasReceivedPokeballs (hooks Ball receipt)
- `engine/menus/save.asm:524-589` - CommitNuzlockeData (merges Temp → Saved)
- `engine/menus/intro_menu.asm:1364-1406` - ClearNuzlockeFlags for new game
- `engine/battle/core.asm:9169-9234` - CheckAndSetNuzlockeEncounter (tracks first species only)
- `engine/battle/core.asm:9236-9310` - SetNuzlockeEncounterFlag (sets encounter flag at battle end)
- `engine/battle/core.asm:2032` - Calls SetNuzlockeEncounterFlag when wild mon faints
- `engine/battle/core.asm:3867` - Calls SetNuzlockeEncounterFlag when player runs away
- `engine/battle/core.asm:2668` - Sets CAUGHT_FALLEN_MASK when Pokemon faints
- `engine/menus/options_menu.asm` - OPT_NUZLOCKE and OPT_DUPES_CLAUSE options
- `constants/pokemon_data_constants.asm:125` - CAUGHT_FALLEN_MASK flag definition

**Debug Tools:**
- `nuzlocke_report.py` - Python script to inspect save data and show committed vs uncommitted state
  - Run: `python3 nuzlocke_report.py [path_to_sav]` (defaults to pokecrystal.sav)
- `sram_gui_window.py` - Interactive SRAM memory map visualizer and safety analyzer
  - **GUI Mode:** `uv run sram_gui_window.py` - Interactive visualization with 3 zoom levels
  - **Report Mode:** `uv run sram_gui_window.py --report` - Text-based safety report for AI/developers
  - The report identifies safe memory regions for ROM hacking and warns about volatile areas
  - Use this to find available SRAM space before adding new save data features

**Finding Safe SRAM Space:**
When adding new persistent data to the game, first check for safe SRAM regions:
```bash
uv run sram_gui_window.py --report
```
This outputs:
- Summary of available safe space across all 8 SRAM banks
- Critical warnings about volatile regions (never use sScratch!)
- Detailed list of safe regions with addresses and sizes
- Recommendations for AI assistants working with SRAM

Safe regions are memory that the game never writes to and can be repurposed for ROM hacking. The Nuzlocke implementation already uses some of this safe space in Bank 1.

### Important Patterns

**Memory layout:**
- ROM labels use PascalCase (global: `Label::`, local jump: `.label`)
- RAM labels are prefixed: `wLabel` (WRAM), `sLabel` (SRAM), `hLabel` (HRAM), `vLabel` (VRAM)
- Hardware registers prefixed with `r` (e.g., `rBGP`)
- Constants are UPPER_CASE

**SRAM Access Pattern:**
```asm
ld a, BANK(sSomeData)
call OpenSRAM
; ... read/write SRAM here ...
call CloseSRAM
```
Always use `OpenSRAM`/`CloseSRAM` to access battery-backed save RAM. SRAM is bank-switched and must be opened before access.

**Memory Constraints:**
- Game Boy Color has limited RAM: WRAM0 (4KB) + WRAMX banks 1-7 (7×4KB = 28KB)
- All WRAMX banks are typically full - adding new WRAM variables often causes overflow
- Prefer using SRAM for persistent data rather than trying to add WRAM
- UNION sections allow memory overlays but can cause corruption if timing is wrong

**Build variants:**
- Different build targets use conditional defines: `_CRYSTAL11`, `_CRYSTAL_AU`, `_DEBUG`
- Each variant has its own object files with suffixes (`.o`, `11.o`, `_au.o`, etc.)

**Data structures:**
- Pokemon party/box data defined using `rsreset`/`rb`/`rw` in `pokemon_data_constants.asm`
- Base stats stored in `data/pokemon/base_stats/`
- Move data in `data/moves/`
- Trainer data in `data/trainers/`

### Dependencies Between Systems

**Battle → Nuzlocke:**
When a Pokemon faints in battle, the core battle engine checks if Nuzlocke mode is enabled and sets the CAUGHT_FALLEN_MASK bit in the Pokemon's caught data, marking it as "dead."

**Pokéball Receipt → Nuzlocke Activation:**
When a player receives any Pokéball item (`_ReceiveItem::` Ball handler in `engine/items/items.asm`):
1. Checks if Nuzlocke mode is enabled in `wOptions2`
2. If enabled, sets `sNuzlockeHasReceivedPokeballs` flag to 1
3. This flag enables encounter tracking from that point forward

**Wild Battle → Nuzlocke Tracking:**
When a wild battle starts (`InitEnemyWildmon` in `engine/battle/core.asm`):
1. `CheckAndSetNuzlockeEncounter` checks if Pokéballs have been received
2. Records the first species encountered on each route (does NOT set encounter flag yet)
3. Encounter flag is only set when battle ends (catch/defeat/run)

**Pokéball Usage → Nuzlocke Validation:**
When a player throws a Pokéball (`PokeBallEffect` in `engine/items/item_effects.asm`):
1. Checks `OPT_NUZLOCKE` flag in `wOptions2`
2. If enabled, checks both Saved and Temp encounter flags for current route
3. If already caught on this route, prevents catch and shows error message
4. If dupes clause enabled, also checks caught species flags
5. On successful catch, `SetNuzlockeCaughtFlag` writes route flag and species to Temp sections

**Save/Load → Nuzlocke Data:**
- **On Save:** `CommitNuzlockeData` merges all Temp sections → Saved sections, then clears Temp
- **On Load:** `ClearTempNuzlockeData` clears all Temp sections (discards uncommitted data)
- **New Game:** `ClearNuzlockeFlags` zeroes both Saved and Temp sections, including Pokéball flag

**CRITICAL Timing Details:**
- Encounter tracking only activates after receiving first Pokéball (tutorial gates this appropriately)
- First species is recorded at battle **start** (to know what was encountered)
- Encounter flag is set at battle **end** (to mark route as used after resolution)
- This separation allows catching during the first encounter without being blocked mid-battle

## Style Guide

Follow the conventions in STYLE.md:

**Comments:**
- Use tabs for indentation, spaces for alignment
- Comments lead with spaces after semicolon
- Place comments above code, not inline
- 80 character soft limit

**Code formatting:**
- Directives: uppercase (SECTION, INCLUDE, MACRO, DEF)
- Data directives: lowercase (db, dw, etc.)
- Instructions: lowercase
- One exception: RGB macro is uppercase

**File naming:**
- Assembly files use snake_case.asm
- Graphics files use snake_case.png

## Testing

Run the built ROM in a Game Boy Color emulator to test changes. Common emulators:
- BGB (Windows, highly accurate)
- SameBoy (cross-platform, accurate)
- mGBA (cross-platform, fast)

The repository expects to build byte-identical ROMs matching the SHA-1 hashes in `roms.sha1`. Custom modifications will not match these hashes.