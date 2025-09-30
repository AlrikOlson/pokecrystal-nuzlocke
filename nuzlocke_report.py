#!/usr/bin/env python3
"""
Nuzlocke Save Data Report Generator
Reads and displays Nuzlocke tracking data from Pokemon Crystal save files
"""

import sys
import struct
from pathlib import Path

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

# SRAM addresses (offsets in .sav file)
ADDR_CHECKSUM = 0x2d0d
ADDR_ENCOUNTER_FLAGS_SAVED = 0x2d0f
ADDR_FIRST_ENCOUNTER_SAVED = 0x2d2f
ADDR_CAUGHT_SPECIES_SAVED = 0x2daf
ADDR_HAS_RECEIVED_POKEBALLS = 0x2dcf
ADDR_ENCOUNTER_FLAGS_TEMP = 0x2dd0
ADDR_FIRST_ENCOUNTER_TEMP = 0x2df0
ADDR_CAUGHT_SPECIES_TEMP = 0x2e70

# Pokemon species names (Gen 2, 1-indexed)
SPECIES_NAMES = [
    None,  # 0 - no Pokemon
    "Bulbasaur", "Ivysaur", "Venusaur", "Charmander", "Charmeleon", "Charizard",
    "Squirtle", "Wartortle", "Blastoise", "Caterpie", "Metapod", "Butterfree",
    "Weedle", "Kakuna", "Beedrill", "Pidgey", "Pidgeotto", "Pidgeot",
    "Rattata", "Raticate", "Spearow", "Fearow", "Ekans", "Arbok",
    "Pikachu", "Raichu", "Sandshrew", "Sandslash", "Nidoran♀", "Nidorina",
    "Nidoqueen", "Nidoran♂", "Nidorino", "Nidoking", "Clefairy", "Clefable",
    "Vulpix", "Ninetales", "Jigglypuff", "Wigglytuff", "Zubat", "Golbat",
    "Oddish", "Gloom", "Vileplume", "Paras", "Parasect", "Venonat",
    "Venomoth", "Diglett", "Dugtrio", "Meowth", "Persian", "Psyduck",
    "Golduck", "Mankey", "Primeape", "Growlithe", "Arcanine", "Poliwag",
    "Poliwhirl", "Poliwrath", "Abra", "Kadabra", "Alakazam", "Machop",
    "Machoke", "Machamp", "Bellsprout", "Weepinbell", "Victreebel", "Tentacool",
    "Tentacruel", "Geodude", "Graveler", "Golem", "Ponyta", "Rapidash",
    "Slowpoke", "Slowbro", "Magnemite", "Magneton", "Farfetch'd", "Doduo",
    "Dodrio", "Seel", "Dewgong", "Grimer", "Muk", "Shellder",
    "Cloyster", "Gastly", "Haunter", "Gengar", "Onix", "Drowzee",
    "Hypno", "Krabby", "Kingler", "Voltorb", "Electrode", "Exeggcute",
    "Exeggutor", "Cubone", "Marowak", "Hitmonlee", "Hitmonchan", "Lickitung",
    "Koffing", "Weezing", "Rhyhorn", "Rhydon", "Chansey", "Tangela",
    "Kangaskhan", "Horsea", "Seadra", "Goldeen", "Seaking", "Staryu",
    "Starmie", "Mr. Mime", "Scyther", "Jynx", "Electabuzz", "Magmar",
    "Pinsir", "Tauros", "Magikarp", "Gyarados", "Lapras", "Ditto",
    "Eevee", "Vaporeon", "Jolteon", "Flareon", "Porygon", "Omanyte",
    "Omastar", "Kabuto", "Kabutops", "Aerodactyl", "Snorlax", "Articuno",
    "Zapdos", "Moltres", "Dratini", "Dragonair", "Dragonite", "Mewtwo",
    "Mew", "Chikorita", "Bayleef", "Meganium", "Cyndaquil", "Quilava",
    "Typhlosion", "Totodile", "Croconaw", "Feraligatr", "Sentret", "Furret",
    "Hoothoot", "Noctowl", "Ledyba", "Ledian", "Spinarak", "Ariados",
    "Crobat", "Chinchou", "Lanturn", "Pichu", "Cleffa", "Igglybuff",
    "Togepi", "Togetic", "Natu", "Xatu", "Mareep", "Flaaffy",
    "Ampharos", "Bellossom", "Marill", "Azumarill", "Sudowoodo", "Politoed",
    "Hoppip", "Skiploom", "Jumpluff", "Aipom", "Sunkern", "Sunflora",
    "Yanma", "Wooper", "Quagsire", "Espeon", "Umbreon", "Murkrow",
    "Slowking", "Misdreavus", "Unown", "Wobbuffet", "Girafarig", "Pineco",
    "Forretress", "Dunsparce", "Gligar", "Steelix", "Snubbull", "Granbull",
    "Qwilfish", "Scizor", "Shuckle", "Heracross", "Sneasel", "Teddiursa",
    "Ursaring", "Slugma", "Magcargo", "Swinub", "Piloswine", "Corsola",
    "Remoraid", "Octillery", "Delibird", "Mantine", "Skarmory", "Houndour",
    "Houndoom", "Kingdra", "Phanpy", "Donphan", "Porygon2", "Stantler",
    "Smeargle", "Tyrogue", "Hitmontop", "Smoochum", "Elekid", "Magby",
    "Miltank", "Blissey", "Raikou", "Entei", "Suicune", "Larvitar",
    "Pupitar", "Tyranitar", "Lugia", "Ho-Oh", "Celebi"
]


def read_bytes(data, offset, length):
    """Read bytes from data at offset"""
    return data[offset:offset + length]


def parse_bit_flags(data):
    """Parse a byte array as bit flags and return list of set bit indices"""
    flags = []
    for byte_idx, byte_val in enumerate(data):
        for bit_idx in range(8):
            if byte_val & (1 << bit_idx):
                flags.append(byte_idx * 8 + bit_idx)
    return flags


def parse_species_flags(data):
    """Parse caught species flags and return list of species numbers"""
    species = []
    for byte_idx, byte_val in enumerate(data):
        for bit_idx in range(8):
            if byte_val & (1 << bit_idx):
                species_id = byte_idx * 8 + bit_idx + 1  # Species are 1-indexed
                if species_id <= len(SPECIES_NAMES) - 1:
                    species.append(species_id)
    return species


def parse_first_encounters(data):
    """Parse first encounter data and return dict of {map_id: species}"""
    encounters = {}
    for map_id, species_id in enumerate(data):
        if species_id != 0 and species_id <= len(SPECIES_NAMES) - 1:
            encounters[map_id] = species_id
    return encounters


def format_species_name(species_id):
    """Get formatted species name with ID"""
    if 0 < species_id < len(SPECIES_NAMES):
        return f"{SPECIES_NAMES[species_id]} (#{species_id})"
    return f"Unknown (#{species_id})"


def print_header(title):
    """Print a fancy section header"""
    width = 80
    print(f"\n{BOLD}{CYAN}{'═' * width}{RESET}")
    print(f"{BOLD}{CYAN}║{WHITE} {title:^76} {CYAN}║{RESET}")
    print(f"{BOLD}{CYAN}{'═' * width}{RESET}\n")


def print_subsection(title, color=YELLOW):
    """Print a subsection header"""
    print(f"\n{BOLD}{color}▼ {title}{RESET}")
    print(f"{DIM}{color}{'─' * 78}{RESET}")


def print_data_row(label, value, color=WHITE):
    """Print a labeled data row"""
    print(f"  {DIM}{label}:{RESET} {color}{value}{RESET}")


def print_checksum(checksum):
    """Print checksum info"""
    print_subsection("Save File Checksum", MAGENTA)
    print_data_row("Checksum", f"0x{checksum:04x}", MAGENTA)


def print_encounter_flags(saved_flags, temp_flags):
    """Print encounter flags"""
    print_subsection("Encounter Flags (Routes/Areas with Nuzlocke Encounters)", YELLOW)

    if not saved_flags and not temp_flags:
        print(f"  {DIM}No encounters recorded yet{RESET}")
        return

    if saved_flags:
        print(f"\n  {BOLD}{GREEN}✓ Committed (Saved):{RESET}")
        for map_id in sorted(saved_flags):
            print(f"    • Map ID {map_id}")

    if temp_flags:
        print(f"\n  {BOLD}{YELLOW}⚠ Uncommitted (Temp/Dirty):{RESET}")
        for map_id in sorted(temp_flags):
            print(f"    • Map ID {map_id}")


def print_first_encounters(saved_encounters, temp_encounters):
    """Print first encounter species"""
    print_subsection("First Encounter Species (Per Route/Area)", BLUE)

    if not saved_encounters and not temp_encounters:
        print(f"  {DIM}No first encounters recorded yet{RESET}")
        return

    if saved_encounters:
        print(f"\n  {BOLD}{GREEN}✓ Committed (Saved):{RESET}")
        for map_id in sorted(saved_encounters.keys()):
            species_id = saved_encounters[map_id]
            species_name = format_species_name(species_id)
            print(f"    • Map ID {map_id:3d}: {species_name}")

    if temp_encounters:
        print(f"\n  {BOLD}{YELLOW}⚠ Uncommitted (Temp/Dirty):{RESET}")
        for map_id in sorted(temp_encounters.keys()):
            species_id = temp_encounters[map_id]
            species_name = format_species_name(species_id)
            print(f"    • Map ID {map_id:3d}: {species_name}")


def print_caught_species(saved_species, temp_species):
    """Print caught species for dupes clause"""
    print_subsection("Caught Species (Dupes Clause Tracking)", GREEN)

    if not saved_species and not temp_species:
        print(f"  {DIM}No species caught yet (except possibly starter){RESET}")
        return

    if saved_species:
        print(f"\n  {BOLD}{GREEN}✓ Committed (Saved):{RESET}")
        for species_id in sorted(saved_species):
            species_name = format_species_name(species_id)
            print(f"    • {species_name}")

    if temp_species:
        print(f"\n  {BOLD}{YELLOW}⚠ Uncommitted (Temp/Dirty):{RESET}")
        for species_id in sorted(temp_species):
            species_name = format_species_name(species_id)
            print(f"    • {species_name}")


def print_summary(saved_flags, temp_flags, saved_encounters, temp_encounters,
                  saved_species, temp_species):
    """Print summary statistics"""
    print_subsection("Summary Statistics", CYAN)

    total_encounters = len(saved_flags) + len(temp_flags)
    total_first_species = len(saved_encounters) + len(temp_encounters)
    total_caught = len(saved_species) + len(temp_species)

    print_data_row("Total Encounter Flags", str(total_encounters), CYAN)
    print_data_row("  └─ Committed", str(len(saved_flags)), GREEN)
    print_data_row("  └─ Uncommitted", str(len(temp_flags)), YELLOW)

    print_data_row("Total First Encounters", str(total_first_species), CYAN)
    print_data_row("  └─ Committed", str(len(saved_encounters)), GREEN)
    print_data_row("  └─ Uncommitted", str(len(temp_encounters)), YELLOW)

    print_data_row("Total Species Caught", str(total_caught), CYAN)
    print_data_row("  └─ Committed", str(len(saved_species)), GREEN)
    print_data_row("  └─ Uncommitted", str(len(temp_species)), YELLOW)

    if temp_flags or temp_encounters or temp_species:
        print(f"\n  {BOLD}{RED}⚠ WARNING:{RESET} You have uncommitted Nuzlocke data!")
        print(f"  {DIM}This data will be lost if you reset without saving.{RESET}")


def generate_report(sav_path):
    """Generate and display the Nuzlocke report"""
    # Read save file
    try:
        with open(sav_path, 'rb') as f:
            data = f.read()
    except FileNotFoundError:
        print(f"{RED}Error: Save file not found: {sav_path}{RESET}")
        return 1
    except Exception as e:
        print(f"{RED}Error reading save file: {e}{RESET}")
        return 1

    # Read checksum
    checksum = struct.unpack('<H', read_bytes(data, ADDR_CHECKSUM, 2))[0]

    # Read Nuzlocke data
    encounter_flags_saved = read_bytes(data, ADDR_ENCOUNTER_FLAGS_SAVED, 32)
    first_encounter_saved = read_bytes(data, ADDR_FIRST_ENCOUNTER_SAVED, 128)
    caught_species_saved = read_bytes(data, ADDR_CAUGHT_SPECIES_SAVED, 32)

    encounter_flags_temp = read_bytes(data, ADDR_ENCOUNTER_FLAGS_TEMP, 32)
    first_encounter_temp = read_bytes(data, ADDR_FIRST_ENCOUNTER_TEMP, 128)
    caught_species_temp = read_bytes(data, ADDR_CAUGHT_SPECIES_TEMP, 32)

    # Parse data
    saved_flags = parse_bit_flags(encounter_flags_saved)
    temp_flags = parse_bit_flags(encounter_flags_temp)

    saved_encounters = parse_first_encounters(first_encounter_saved)
    temp_encounters = parse_first_encounters(first_encounter_temp)

    saved_species = parse_species_flags(caught_species_saved)
    temp_species = parse_species_flags(caught_species_temp)

    # Print report
    print_header("NUZLOCKE SAVE DATA REPORT")
    print(f"{DIM}Save File: {sav_path}{RESET}")

    print_checksum(checksum)
    print_encounter_flags(saved_flags, temp_flags)
    print_first_encounters(saved_encounters, temp_encounters)
    print_caught_species(saved_species, temp_species)
    print_summary(saved_flags, temp_flags, saved_encounters, temp_encounters,
                  saved_species, temp_species)

    print(f"\n{BOLD}{CYAN}{'═' * 80}{RESET}\n")

    return 0


def main():
    """Main entry point"""
    if len(sys.argv) > 1:
        sav_path = sys.argv[1]
    else:
        sav_path = "pokecrystal.sav"

    return generate_report(sav_path)


if __name__ == "__main__":
    sys.exit(main())