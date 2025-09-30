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

	; Display encounters with area numbers
	call .SimpleLoopTest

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

.SimpleLoopTest:
	; Iterate through SRAM indices 0-127 and display encounters
	; This avoids the bank-switching problem
	xor a
	ld [wNuzlockeDisplayCount], a

	ld c, 0 ; index counter

.index_loop:
	ld a, c
	cp 128
	ret nc ; done with all indices

	; Check if this index has an encounter flag
	call .CheckEncounterFlag
	jr nc, .next_index

	; Check if species exists
	call .GetSpeciesAtIndex
	and a
	jr z, .next_index

	; Display this encounter
	push bc
	call .DisplayGenericEncounter
	pop bc

	; Increment display count
	ld a, [wNuzlockeDisplayCount]
	inc a
	ld [wNuzlockeDisplayCount], a
	cp 10
	ret nc ; screen full

.next_index:
	inc c
	jr .index_loop

.SimpleLoopTest_OLD:
	; Iterate through MapScenes table and display encounters
	; This approach works because GetMapIndexForNuzlocke prioritizes MapScenes entries

	xor a
	ld [wNuzlockeDisplayCount], a ; display row counter

	; Switch to MapScenes bank
	ldh a, [hROMBank]
	push af
	ld a, BANK(MapScenes)
	rst Bankswitch

	ld hl, MapScenes
	xor a
	ld [wNuzlockeMapIndex], a ; scene index counter

.scene_loop_start:
	; Check if we hit terminator
	ld a, [hli]
	cp $ff
	jr z, .scenes_done

	; Save map group
	ld d, a
	; Get map number
	ld a, [hli]
	ld e, a
	; Skip WRAM pointer (2 bytes)
	inc hl
	inc hl

	; Check if we've filled screen (max 10 entries)
	ld a, [wNuzlockeDisplayCount]
	cp 10
	jr nc, .scenes_done

	; Save HL (MapScenes pointer)
	push hl

	; Convert this map to Nuzlocke index
	ld a, d
	ld b, a
	ld a, e
	ld c, a
	call GetMapIndexForNuzlocke
	jr c, .next_scene ; Skip if overflow

	; Check if this index has an encounter
	push bc
	push de
	call .CheckEncounterFlag
	pop de
	pop bc
	jr nc, .next_scene

	; Check if species exists
	push bc
	push de
	call .GetSpeciesAtIndex
	pop de
	pop bc
	and a
	jr z, .next_scene

	; We have an encounter! Display it
	push bc
	push de
	call .DisplayEncounterForMap ; d=group, e=number
	pop de
	pop bc

	; Increment display counter
	ld a, [wNuzlockeDisplayCount]
	inc a
	ld [wNuzlockeDisplayCount], a

.next_scene:
	; Restore HL and increment scene index
	pop hl
	ld a, [wNuzlockeMapIndex]
	inc a
	ld [wNuzlockeMapIndex], a
	jr .scene_loop_start

.scenes_done:
	; Restore ROM bank
	pop af
	rst Bankswitch
	ret

.DisplayEncounterForMap:
	; Input: d = map group, e = map number, c = index
	; Display encounter at current row
	ld a, d
	ld [wNuzlockeCurrentMapGroup], a
	ld a, e
	ld [wNuzlockeCurrentMapNumber], a
	ld a, c
	ld [wNuzlockeMapIndex], a

	; Get species for this index
	call .GetSpeciesAtIndex
	ld [wCurSpecies], a

	; Calculate screen position based on display count
	ld a, [wNuzlockeDisplayCount]
	add 3
	ld d, a
	hlcoord 1, 0
	ld bc, SCREEN_WIDTH
.display_find_row:
	dec d
	jr z, .display_row_found
	add hl, bc
	jr .display_find_row
.display_row_found:

	; Get landmark name for this map
	push hl
	ld a, [wNuzlockeCurrentMapGroup]
	ld b, a
	ld a, [wNuzlockeCurrentMapNumber]
	ld c, a
	call GetWorldMapLocation
	ld e, a
	call GetLandmarkName

	; Display location name (10 chars max)
	pop hl
	push hl
	ld de, wStringBuffer1
	ld b, 10
.display_copy_name:
	ld a, [de]
	cp "@"
	jr z, .display_name_done
	ld [hli], a
	inc de
	dec b
	jr nz, .display_copy_name
.display_name_done:
	ld a, " "
.display_pad_name:
	dec b
	jr c, .display_species_position
	ld [hli], a
	jr .display_pad_name

.display_species_position:
	pop hl
	ld bc, 11
	add hl, bc

	; Display species name
	ld a, [wCurSpecies]
	ld [wNamedObjectIndex], a
	call GetPokemonName
	ld de, wStringBuffer1
.display_copy_species:
	ld a, [de]
	cp "@"
	ret z
	ld [hli], a
	inc de
	jr .display_copy_species

.DisplayGenericEncounter:
	; Input: c = index
	; Tries to get proper route name, falls back to "Area XX" for hashed indices
	ld a, c
	ld [wNuzlockeMapIndex], a

	; Get species
	call .GetSpeciesAtIndex
	ld [wCurSpecies], a

	; Calculate screen row
	ld a, [wNuzlockeDisplayCount]
	add 3
	ld d, a
	hlcoord 1, 0
	ld bc, SCREEN_WIDTH
.generic_find_row:
	dec d
	jr z, .generic_row_found
	add hl, bc
	jr .generic_find_row
.generic_row_found:

	; Save screen position
	push hl

	; Try to get map from index (works for 0-79)
	ld a, [wNuzlockeMapIndex]
	ld c, a
	call GetMapByNuzlockeIndex
	jr c, .use_generic_name ; carry set = hashed index, can't reverse

	; Got map, get landmark name
	call GetWorldMapLocation
	ld e, a
	call GetLandmarkName
	jr .display_name

.use_generic_name:
	; Build "Area XX" string in wStringBuffer1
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

	; Convert index to decimal
	ld a, [wNuzlockeMapIndex]
	ld d, 0
.generic_div_loop:
	cp 10
	jr c, .generic_write_digit
	sub 10
	inc d
	jr .generic_div_loop
.generic_write_digit:
	ld e, a
	ld a, d
	and a
	jr z, .generic_skip_tens
	add "0"
	ld [hli], a
.generic_skip_tens:
	ld a, e
	add "0"
	ld [hli], a
	ld a, "@"
	ld [hl], a

.display_name:

	; Display area name
	pop hl
	push hl
	ld de, wStringBuffer1
	ld b, 10
.generic_copy_area:
	ld a, [de]
	cp "@"
	jr z, .generic_area_done
	ld [hli], a
	inc de
	dec b
	jr nz, .generic_copy_area
.generic_area_done:
	ld a, " "
.generic_pad_area:
	dec b
	jr c, .generic_species_pos
	ld [hli], a
	jr .generic_pad_area

.generic_species_pos:
	pop hl
	ld bc, 11
	add hl, bc

	; Display species name
	ld a, [wCurSpecies]
	ld [wNamedObjectIndex], a
	call GetPokemonName
	ld de, wStringBuffer1
.generic_copy_species:
	ld a, [de]
	cp "@"
	ret z
	ld [hli], a
	inc de
	jr .generic_copy_species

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

