Script_BattleWhiteout::
	callasm BattleBGMap
	sjump Script_Whiteout

OverworldWhiteoutScript::
	reanchormap
	callasm OverworldBGMap

Script_Whiteout:
	special HealParty
	callasm CheckNuzlockeGameOver
	ifequal TRUE, .nuzlocke_game_over
	writetext .WhitedOutText
	waitbutton
	special FadeOutToWhite
	pause 40
	checkflag ENGINE_BUG_CONTEST_TIMER
	iftrue .bug_contest
	callasm HalveMoney
	callasm GetWhiteoutSpawn
	farscall Script_AbortBugContest
	special WarpToSpawnPoint
	newloadmap MAPSETUP_WARP
	endall

.bug_contest
	jumpstd BugContestResultsWarpScript

.nuzlocke_game_over
	writetext .NuzlockeGameOverText
	waitbutton
	special FadeOutToWhite
	pause 40
	callasm HalveMoney
	callasm GetWhiteoutSpawn
	callasm SetNuzlockeGameOverFlag
	farscall Script_AbortBugContest
	special WarpToSpawnPoint
	newloadmap MAPSETUP_WARP
	endall

.WhitedOutText:
	text_far _WhitedOutText
	text_end

.NuzlockeGameOverText:
	text_far _NuzlockeGameOverText
	text_end

OverworldBGMap:
	call ClearPalettes
	call ClearScreen
	call WaitBGMap2
	call HideSprites
	call RotateThreePalettesLeft
	ret

BattleBGMap:
	ld b, SCGB_BATTLE_GRAYSCALE
	call GetSGBLayout
	call SetDefaultBGPAndOBP
	ret

HalveMoney:
	farcall StubbedTrainerRankings_WhiteOuts

; Halve the player's money.
	ld hl, wMoney
	ld a, [hl]
	srl a
	ld [hli], a
	ld a, [hl]
	rra
	ld [hli], a
	ld a, [hl]
	rra
	ld [hl], a
	ret

GetWhiteoutSpawn:
	ld a, [wLastSpawnMapGroup]
	ld d, a
	ld a, [wLastSpawnMapNumber]
	ld e, a
	farcall IsSpawnPoint
	ld a, c
	jr c, .yes
	xor a ; SPAWN_HOME

.yes
	ld [wDefaultSpawnpoint], a
	ret

CheckNuzlockeGameOver:
	; Check if Nuzlocke mode is enabled
	ld a, [wOptions2]
	bit NUZLOCKE_MODE_F, a
	jr z, .not_game_over

	; Check all party Pokemon for any usable (not fallen)
	ld a, [wPartyCount]
	ld b, a
	ld c, 0 ; counter for usable Pokemon
	ld hl, wPartyMon1CaughtLocation

.check_party_loop:
	push bc
	push hl

	; Check fallen flag bit in caught location byte
	ld a, [hl]
	and CAUGHT_FALLEN_MASK
	jr nz, .next_party_mon ; Has fallen flag, skip

	; Found a usable Pokemon
	inc c

.next_party_mon:
	pop hl
	ld bc, PARTYMON_STRUCT_LENGTH
	add hl, bc
	pop bc
	dec b
	jr nz, .check_party_loop

	; If we found any usable Pokemon, not game over
	ld a, c
	and a
	jr nz, .not_game_over

	; No usable Pokemon found - game over!
	ld a, TRUE
	ld [wScriptVar], a
	ret

.not_game_over:
	ld a, FALSE
	ld [wScriptVar], a
	ret

SetNuzlockeGameOverFlag:
	; Set a flag to remember the Nuzlocke challenge has been failed
	; For now, just return - we could add persistent storage later
	ret
