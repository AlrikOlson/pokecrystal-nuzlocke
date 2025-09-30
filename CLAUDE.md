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
- **Temp sections** - Uncommitted/dirty data cleared on load, lost on reset
  - `sNuzlockeEncounterFlags_Temp` (32 bytes)
  - `sNuzlockeFirstEncounter_Temp` (128 bytes)
  - `sCaughtSpeciesFlags_Temp` (32 bytes)

**Gameplay Flow:**
1. Wild encounter → Player throws Pokéball → `engine/items/item_effects.asm:PokeBallEffect`
2. Before allowing catch, checks both Saved and Temp sections for existing encounters
3. On successful catch → `SetNuzlockeCaughtFlag` writes to Temp sections only
4. On save → `CommitNuzlockeData` (engine/menus/save.asm) copies Temp → Saved and clears Temp
5. On load → `ClearTempNuzlockeData` clears Temp sections

**Core files:**
- `engine/items/item_effects.asm:212-489` - PokeBallEffect with Nuzlocke/dupes clause checks
- `engine/items/item_effects.asm:3215-3322` - SetNuzlockeCaughtFlag (writes to Temp)
- `engine/menus/save.asm` - CommitNuzlockeData and ClearTempNuzlockeData
- `engine/menus/intro_menu.asm` - ClearNuzlockeFlags for new game
- `engine/battle/core.asm:8225-9178` - CheckAndSetNuzlockeEncounter for first species tracking
- `engine/battle/core.asm:2668` - Sets CAUGHT_FALLEN_MASK when Pokemon faints
- `engine/menus/options_menu.asm` - OPT_NUZLOCKE and OPT_DUPES_CLAUSE options
- `constants/pokemon_data_constants.asm:125` - CAUGHT_FALLEN_MASK flag definition

**Debug Tool:**
- `nuzlocke_report.py` - Python script to inspect save data and show committed vs uncommitted state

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

**Pokéball Usage → Nuzlocke Tracking:**
When a player throws a Pokéball (`PokeBallEffect` in `engine/items/item_effects.asm`):
1. Checks `OPT_NUZLOCKE` flag in `wOptions2`
2. If enabled, checks both Saved and Temp encounter flags for current route
3. If already caught on this route, prevents catch and shows error message
4. If dupes clause enabled, also checks caught species flags
5. On successful catch, `SetNuzlockeCaughtFlag` writes route flag and species to Temp sections

**Save/Load → Nuzlocke Data:**
- **On Save:** `CommitNuzlockeData` copies all Temp sections → Saved sections, then clears Temp
- **On Load:** `ClearTempNuzlockeData` clears all Temp sections (discards uncommitted data)
- **New Game:** `ClearNuzlockeFlags` zeroes both Saved and Temp sections

**CRITICAL:** Nuzlocke tracking only activates when catching (using Pokéball), not just from encountering wild Pokémon.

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