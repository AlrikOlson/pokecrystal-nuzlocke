; Nuzlocke Encounter Log
; Displays first encounters per route and their catch status

NuzlockeEncounterLog::
	; Check if Nuzlocke mode is enabled
	ld a, [wOptions2]
	bit NUZLOCKE_MODE_F, a
	jr z, .nuzlocke_disabled

	call ClearBGPalettes
	call ClearScreen
	call ClearSprites
	xor a
	ldh [hBGMapMode], a

	; Set up text box
	hlcoord 0, 0
	ld b, SCREEN_HEIGHT - 2
	ld c, SCREEN_WIDTH - 2
	call Textbox

	; Display title
	hlcoord 5, 1
	ld de, .TitleText
	call PlaceString

	; TEST: Display one hard-coded entry
	hlcoord 1, 3
	ld de, .TestText
	call PlaceString

	ld a, 1
	ldh [hBGMapMode], a
	call WaitBGMap
	call SetDefaultBGPAndOBP

.joypad_loop
	call JoyTextDelay
	ldh a, [hJoyPressed]
	and PAD_B
	jr nz, .exit
	jr .joypad_loop

.exit
	ret

.nuzlocke_disabled
	ret

.TitleText:
	db "NUZLOCKE LOG@"

.TestText:
	db "Area 1     BULBASAUR@"

.DisplayEncounters:
	; Iterate through array indices 0-127 (map numbers used as encounter IDs)
	xor a
	ld c, a ; map number / array index counter
	ld b, 0 ; display count

.encounter_loop
	ld a, c
	cp 128
	jr nc, .done_all ; done with all 128 possible indices

	; Check if this index has an encounter flag set
	call .CheckEncounterFlag
	jr nc, .next_encounter

	; Check if there's a species stored at this index
	call .GetSpeciesAtIndex
	and a
	jr z, .next_encounter ; skip if no species

	; We have an encounter, display it
	call .DisplayEncounterEntry ; This increments b

	; Check if we've filled the screen (max 10 entries)
	ld a, b
	cp 10
	jr nc, .done_all

.next_encounter
	inc c
	jr .encounter_loop

.done_all
	ret

.CheckEncounterFlag:
	; Input: c = map number / array index
	; Output: carry if encounter flag set
	; Preserves: bc
	push bc
	push hl

	; Calculate byte offset (index / 8)
	ld a, c
	ld b, a
	srl a
	srl a
	srl a
	ld e, a
	ld d, 0

	; Calculate bit position (index % 8)
	ld a, b
	and $07
	ld b, a

	; Open SRAM and check flag
	ld a, BANK(sNuzlockeEncounterFlags_Saved)
	call OpenSRAM

	ld hl, sNuzlockeEncounterFlags_Saved
	add hl, de
	ld a, [hl]

	call CloseSRAM

	; Check the bit (bit b in value a)
	ld c, a
	; Shift left b times to create bit mask (1 << b)
	ld a, b
	and a
	jr z, .no_shift
	; b > 0, so shift b times
	ld a, 1
.shift_loop
	sla a
	dec b
	jr nz, .shift_loop
	jr .check_bit
.no_shift
	; b = 0, so mask is just 1
	ld a, 1
.check_bit
	and c

	pop hl
	pop bc
	ret z ; nc if bit not set
	scf
	ret

.GetSpeciesAtIndex:
	; Input: c = array index
	; Output: a = species ID (0 if none)
	; Preserves: bc
	push bc
	push hl

	; Load offset into de (matching the pattern from engine/battle/core.asm:9210-9217)
	ld a, c
	ld e, a
	ld d, 0

	ld a, BANK(sNuzlockeFirstEncounter_Saved)
	call OpenSRAM

	ld hl, sNuzlockeFirstEncounter_Saved
	add hl, de
	ld a, [hl]

	call CloseSRAM

	pop hl
	pop bc
	ret

.DisplayEncounterEntry:
	; Input: b = display count, c = map number (array index)
	; Output: b incremented if displayed
	; Save b and c to memory to avoid stack issues
	ld a, b
	ld [wNuzlockeDisplayCount], a
	ld a, c
	ld [wNuzlockeMapIndex], a

	; Get species at this index (already checked, but get it again)
	call .GetSpeciesAtIndex
	ld [wCurSpecies], a

	; Get map from MapScenes by index
	ld a, [wNuzlockeMapIndex]
	ld c, a
	call .GetMapBySceneIndex
	jr c, .use_generic_name ; not found, use generic

	; de has map group/number, get landmark
	ld b, d
	ld c, e
	call GetWorldMapLocation
	ld e, a
	call GetLandmarkName
	jr .display_it

.use_generic_name
	; Create generic name like "Area XX"
	ld hl, wStringBuffer1
	ld a, "A"
	ld [hli], a
	ld a, "r"
	ld [hli], a
	ld a, "e"
	ld [hli], a
	ld a, "a"
	ld [hli], a
	ld a, " "
	ld [hli], a

	; Convert map number to decimal
	ld a, [wNuzlockeMapIndex]
	; Simple decimal conversion for 0-127
	ld d, 0
.div_loop
	cp 10
	jr c, .write_digit
	sub 10
	inc d
	jr .div_loop
.write_digit
	; d = tens, a = ones
	ld e, a  ; Save ones in e
	ld a, d  ; Load tens
	and a
	jr z, .skip_tens
	add "0"
	ld [hli], a
.skip_tens
	ld a, e  ; Load ones
	add "0"
	ld [hli], a
	ld a, "@"
	ld [hl], a

.display_it
	; Calculate screen position based on display count
	ld a, [wNuzlockeDisplayCount]
	add 3
	ld d, a
	hlcoord 1, 0
	ld bc, SCREEN_WIDTH
.find_row
	dec d
	jr z, .row_found
	add hl, bc
	jr .find_row
.row_found

	; Display location name (10 chars)
	push hl
	ld de, wStringBuffer1
	ld b, 10
.copy_name
	ld a, [de]
	cp "@"
	jr z, .name_done
	ld [hli], a
	inc de
	dec b
	jr nz, .copy_name
.name_done
	ld a, " "
.pad_name
	dec b
	jr c, .species_position
	ld [hli], a
	jr .pad_name

.species_position
	pop hl
	ld bc, 11
	add hl, bc

	; Display species name
	ld a, [wCurSpecies]
	ld [wNamedObjectIndex], a
	call GetPokemonName
	ld de, wStringBuffer1
	ld b, 7
.copy_species
	ld a, [de]
	cp "@"
	jr z, .done_display
	ld [hli], a
	inc de
	dec b
	jr nz, .copy_species

.done_display
	; Increment display count and return
	ld a, [wNuzlockeDisplayCount]
	inc a
	ld b, a
	ld a, [wNuzlockeMapIndex]
	ld c, a
	ret

.GetMapBySceneIndex:
	; Input: c = scene index (0-127)
	; Output: d = map group, e = map number, carry if index out of bounds
	; Gets the map at position c in MapScenes table
	push hl
	push bc

	; Save current ROM bank and switch to MapScenes bank
	ldh a, [hROMBank]
	push af
	ld a, BANK(MapScenes)
	rst Bankswitch

	; Each MapScenes entry is 4 bytes: group, number, wram_addr_low, wram_addr_high
	ld a, c
	add a ; x2
	add a ; x4
	jr c, .out_of_bounds ; overflow
	ld l, a
	ld h, 0

	ld bc, MapScenes
	add hl, bc

	; Check for terminator
	ld a, [hli]
	cp $ff
	jr z, .out_of_bounds

	ld d, a ; map group
	ld a, [hl]
	ld e, a ; map number

	; Restore ROM bank
	pop af
	rst Bankswitch

	pop bc
	pop hl
	and a ; clear carry
	ret

.out_of_bounds
	; Restore ROM bank
	pop af
	rst Bankswitch

	pop bc
	pop hl
	scf
	ret