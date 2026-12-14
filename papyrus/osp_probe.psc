; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois.
;
; The measuring probe (docs/harness.md, "JUMP read-outs through the probe"): global functions the
; harness calls from a console batch with the game's call-a-global-function command, each writing
; one line to a user log of the game's script engine. No plugin file, no quest, no property, no
; event: the script is loose in the game's script folder only for the length of one run.
;
; Forms come in as a plugin file name and the form's ID within it (decimal), never as a load-order
; ID, so a line means the same thing in any load order. Every line is
;     osp TAG KIND VALUE...     or     osp TAG KIND none
; TAG is the harness's (phase letter and read-out number), KIND names the read, VALUE is the
; game's answer as the script engine prints it; `none` means the form was not found or is not of
; the kind asked. Booleans are written as 0 or 1.
;
; Functions it calls (signatures in papyrus/stubs/, each with its public source):
; Debug.OpenUserLog, Debug.TraceUser, Game.GetFormFromFile, Game.GetPlayer, Quest.GetStage,
; Quest.GetStageDone, Quest.IsRunning, Quest.IsCompleted, Quest.IsObjectiveDisplayed,
; Quest.IsObjectiveCompleted, ObjectReference.GetPositionX/Y/Z, ObjectReference.GetAngleX/Y/Z,
; ObjectReference.GetValue, Actor.GetLevel, GlobalVariable.GetValue; for AV1 (docs/av1.md) also
; ObjectReference.GetBaseValue, GetValuePercentage, SetValue, ModValue, DamageValue, RestoreValue, PlaceAtMe,
; Delete, Game.GetXPForLevel and Game.RewardPlayerXP; for IT1 (docs/it1.md) also Game.FindClosestReferenceOfType,
; ObjectReference.GetItemCount,
; GetInventoryValue, GetContainer, AddItem, RemoveItem, RemoveAllItems, DropObject, Drop, Actor.IsEquipped,
; EquipItem, UnequipItem, IsOverEncumbered, Form.GetFormID, Utility.GetCurrentRealTime and Utility.Wait, and three
; functions the script extender adds to the game's scripts (ObjectReference.GetInventoryItems and
; GetInventoryWeight, Form.GetWeight; listed as such on the public wiki); for C1 (docs/c1.md) also
; Actor.IsInFaction, GetFactionRank, SetFactionRank, GetActorBase, HasPerk, IsDead, Kill, ActorBase.GetSex,
; ObjectReference.HasKeyword, GetParentCell, IsInLocation, GetCurrentLocation, Form.HasKeyword and
; GlobalVariable.SetValue; for AL1 (docs/al1.md) also Quest.GetAlias, Start and Stop, ReferenceAlias.GetReference,
; RefCollectionAlias.GetCount and GetAt, ObjectReference.Is3DLoaded, Form.GetGoldValue and
; Utility.GetCurrentGameTime (and a cast to Ammo); for DM1 (docs/dm1.md) also Actor.IsEssential, GetKiller,
; IsBleedingOut, StartCombat, ObjectReference.MoveTo, Disable, Weapon.Fire and a cast of the player to our second
; script, papyrus/osp_hits.psc (which receives the hit and death events); AM1 (docs/am1.md) adds no new native (GiveRead and
; PlacedMany use PlaceAtMe, AddItem, RemoveItem, GetItemCount, GetInventoryItems, GetLevel and Delete, and the
; language's array Find); for EF1 (docs/ef1.md) also Actor.AddSpell, RemoveSpell, HasSpell, HasMagicEffect,
; DispelSpell, AddPerk, RemovePerk, Spell.Cast and ObjectReference.GetValuePercentage on the same actors (EfDose also
; ObjectReference.ModValue); revision 2's reads (docs/probe-reads.md) also ObjectReference.GetDistance, Actor.IsInCombat,
; GetCombatState and GetCombatTarget, ScriptObject.CastAs and GetPropertyValue, and the type check operator `is`;
; revision 3's (docs/probe-reads.md) also ObjectReference.IsLocked, GetLockLevel, GetOpenState, GetScale, Lock and
; SetPosition, ScriptObject.GetState, and our second script's lock watcher (ObjectReference.OnLockStateChanged).
;
; Reads and changes. The JUMP read-outs call only reads. AV1 also calls the four functions marked
; "changes the game" below: they change actor values, the player's XP or place a disabled actor, in a
; session that is never saved. IT1 adds reads of inventories and the changes marked below (items added,
; removed, dropped and equipped; containers placed and deleted), in a session that is never saved. C1 adds the
; condition reads of Ask and the changes marked there (a faction rank set, an actor killed, a global set), in a
; session that is never saved. AL1 adds reads of quest aliases and two changes (a quest started, or stopped and
; started again; leveled-list draws into a placed container), in a session that is never saved. DM1 adds the
; changes marked in its section (actors placed, equipped, set, moved, set to fight, hurt, killed and deleted; armour
; worn by the player; the player firing a weapon), in a session that is never saved. AM1 adds weapons given to the
; player and to placed actors (and removed again) and actors placed and deleted, in a session that is never saved EF1 adds the
; changes marked in its section (the game's own items consumed, its spells cast, added, removed and dispelled, its perks
; added and removed, an actor placed disabled and deleted), in a session that is never saved. Revision 2's four
; reads (Distance, Combat, QuestProperty, QuestState) change nothing. Revision 3's four reads (HasEffect, LockState, Angle,
; ScriptState) and its registration (LockWatch) change nothing; LockSet (a lock) and MoveRef (a reference moved)
; change the game, in a session that is never saved.
ScriptName osp_probe

Function Put(string asLog, string asText) global
	Debug.TraceUser(asLog, "osp " + asText, 0)
EndFunction

Quest Function QuestOf(string asPlugin, int aiId) global
	return Game.GetFormFromFile(aiId, asPlugin) as Quest
EndFunction

; Opens the run's user log (its name is the harness's, one per run) and marks it.
Function Open(string asLog) global
	Debug.OpenUserLog(asLog)
	Put(asLog, "open open 1")
EndFunction

Function Mark(string asLog, string asTag) global
	Put(asLog, asTag + " mark 1")
EndFunction

Function Stage(string asLog, string asTag, string asPlugin, int aiId) global
	Quest q = QuestOf(asPlugin, aiId)
	if q
		Put(asLog, asTag + " stage " + q.GetStage())
	else
		Put(asLog, asTag + " stage none")
	endif
EndFunction

Function StageDone(string asLog, string asTag, string asPlugin, int aiId, int aiStage) global
	Quest q = QuestOf(asPlugin, aiId)
	if q
		Put(asLog, asTag + " stagedone " + (q.GetStageDone(aiStage) as int))
	else
		Put(asLog, asTag + " stagedone none")
	endif
EndFunction

Function Running(string asLog, string asTag, string asPlugin, int aiId) global
	Quest q = QuestOf(asPlugin, aiId)
	if q
		Put(asLog, asTag + " running " + (q.IsRunning() as int))
	else
		Put(asLog, asTag + " running none")
	endif
EndFunction

Function Completed(string asLog, string asTag, string asPlugin, int aiId) global
	Quest q = QuestOf(asPlugin, aiId)
	if q
		Put(asLog, asTag + " completed " + (q.IsCompleted() as int))
	else
		Put(asLog, asTag + " completed none")
	endif
EndFunction

Function ObjectiveDisplayed(string asLog, string asTag, string asPlugin, int aiId, int aiObjective) global
	Quest q = QuestOf(asPlugin, aiId)
	if q
		Put(asLog, asTag + " objective " + (q.IsObjectiveDisplayed(aiObjective) as int))
	else
		Put(asLog, asTag + " objective none")
	endif
EndFunction

Function ObjectiveCompleted(string asLog, string asTag, string asPlugin, int aiId, int aiObjective) global
	Quest q = QuestOf(asPlugin, aiId)
	if q
		Put(asLog, asTag + " objectivedone " + (q.IsObjectiveCompleted(aiObjective) as int))
	else
		Put(asLog, asTag + " objectivedone none")
	endif
EndFunction

; The player's position (x y z), angles about x, y and z, and level, in one line.
Function Player(string asLog, string asTag) global
	Actor p = Game.GetPlayer()
	Put(asLog, asTag + " player " + p.GetPositionX() + " " + p.GetPositionY() + " " + p.GetPositionZ() + " " + p.GetAngleX() + " " + p.GetAngleY() + " " + p.GetAngleZ() + " " + p.GetLevel())
EndFunction

Function GlobalValue(string asLog, string asTag, string asPlugin, int aiId) global
	GlobalVariable g = Game.GetFormFromFile(aiId, asPlugin) as GlobalVariable
	if g
		Put(asLog, asTag + " global " + g.GetValue())
	else
		Put(asLog, asTag + " global none")
	endif
EndFunction

; An actor value of a reference; the reference `player` (as the plugin name) is the player.
Function ValueOf(string asLog, string asTag, string asRefPlugin, int aiRefId, string asAvPlugin, int aiAvId) global
	ObjectReference r
	if asRefPlugin == "player"
		r = Game.GetPlayer()
	else
		r = Game.GetFormFromFile(aiRefId, asRefPlugin) as ObjectReference
	endif
	ActorValue av = Game.GetFormFromFile(aiAvId, asAvPlugin) as ActorValue
	if r && av
		Put(asLog, asTag + " av " + r.GetValue(av))
	else
		Put(asLog, asTag + " av none")
	endif
EndFunction

ObjectReference Function RefOf(string asRefPlugin, int aiRefId) global
	if asRefPlugin == "player"
		return Game.GetPlayer()
	endif
	return Game.GetFormFromFile(aiRefId, asRefPlugin) as ObjectReference
EndFunction

ActorValue Function AvOf(string asAvPlugin, int aiAvId) global
	return Game.GetFormFromFile(aiAvId, asAvPlugin) as ActorValue
EndFunction

string Function Triple(ObjectReference r, ActorValue av) global
	return "" + r.GetValue(av) + " " + r.GetBaseValue(av) + " " + r.GetValuePercentage(av)
EndFunction

; An actor value of a reference as three numbers: GetValue, GetBaseValue, GetValuePercentage.
Function Values(string asLog, string asTag, string asRefPlugin, int aiRefId, string asAvPlugin, int aiAvId) global
	ObjectReference r = RefOf(asRefPlugin, aiRefId)
	ActorValue av = AvOf(asAvPlugin, aiAvId)
	if r && av
		Put(asLog, asTag + " values " + Triple(r, av))
	else
		Put(asLog, asTag + " values none")
	endif
EndFunction

; The total XP needed to obtain a level (the game's own function).
Function XPForLevel(string asLog, string asTag, int aiLevel) global
	Put(asLog, asTag + " xpfor " + Game.GetXPForLevel(aiLevel))
EndFunction

; The level of an actor reference (`player` or plugin + id).
Function Level(string asLog, string asTag, string asRefPlugin, int aiRefId) global
	Actor a = RefOf(asRefPlugin, aiRefId) as Actor
	if a
		Put(asLog, asTag + " level " + a.GetLevel())
	else
		Put(asLog, asTag + " level none")
	endif
EndFunction

; Changes the game: one of set, mod, damage, restore on an actor value of a reference, with the three
; numbers of Values before and after it in one line.
Function Change(string asLog, string asTag, string asRefPlugin, int aiRefId, string asAvPlugin, int aiAvId, string asOp, int aiAmount) global
	ObjectReference r = RefOf(asRefPlugin, aiRefId)
	ActorValue av = AvOf(asAvPlugin, aiAvId)
	if !(r && av)
		Put(asLog, asTag + " change none")
		return
	endif
	string before = Triple(r, av)
	float amount = aiAmount as float
	if asOp == "set"
		r.SetValue(av, amount)
	elseif asOp == "mod"
		r.ModValue(av, amount)
	elseif asOp == "damage"
		r.DamageValue(av, amount)
	elseif asOp == "restore"
		r.RestoreValue(av, amount)
	else
		Put(asLog, asTag + " change none")
		return
	endif
	Put(asLog, asTag + " change " + before + " " + Triple(r, av))
EndFunction

; Changes the game: rewards the player XP through the game's own function (aiDirect 1: ignoring the
; XP gain modifiers), with the player's XP actor value and level before and after it in one line.
Function RewardXP(string asLog, string asTag, int aiAmount, int aiDirect, string asAvPlugin, int aiAvId) global
	Actor p = Game.GetPlayer()
	ActorValue av = AvOf(asAvPlugin, aiAvId)
	if !av
		Put(asLog, asTag + " reward none")
		return
	endif
	string before = "" + p.GetValue(av) + " " + p.GetLevel()
	Game.RewardPlayerXP(aiAmount, aiDirect != 0)
	Put(asLog, asTag + " reward " + before + " " + p.GetValue(av) + " " + p.GetLevel())
EndFunction

; Changes the game: places one initially disabled actor of a base at the player, writes its level and,
; with an actor value given (aiAvId not 0), its three numbers of Values, then deletes it.
Function Placed(string asLog, string asTag, string asBasePlugin, int aiBaseId, string asAvPlugin, int aiAvId) global
	Form akBase = Game.GetFormFromFile(aiBaseId, asBasePlugin)
	if !akBase
		Put(asLog, asTag + " placed none")
		return
	endif
	ObjectReference r = Game.GetPlayer().PlaceAtMe(akBase, 1, false, true, true)
	Actor a = r as Actor
	if !a
		if r
			r.Delete()
		endif
		Put(asLog, asTag + " placed none")
		return
	endif
	string text = asTag + " placed " + a.GetLevel()
	ActorValue av = None
	if aiAvId != 0
		av = AvOf(asAvPlugin, aiAvId)
		if av
			text = text + " " + Triple(a, av)
		endif
	endif
	a.Delete()
	Put(asLog, text)
EndFunction

; ---------------------------------------------------------------------------------------------------------
; IT1 (docs/it1.md): inventories, leveled-list draws, the item natives and encumbrance.

; A holder's inventory as text: the number of entries GetInventoryItems gives (-1: no array), then for each
; entry its form's ID (GetFormID, decimal, a load-order ID), GetItemCount of it on the holder and, when akWorn is
; an actor, IsEquipped (0 or 1). An entry that is None is written as 0 0 (0 0 0).
string Function InventoryText(ObjectReference r, Actor akWorn) global
	Form[] forms = r.GetInventoryItems()
	if forms == None
		return "-1"
	endif
	string text = "" + forms.Length
	int i = 0
	while i < forms.Length
		Form f = forms[i]
		if f
			text = text + " " + f.GetFormID() + " " + r.GetItemCount(f)
			if akWorn
				text = text + " " + (akWorn.IsEquipped(f) as int)
			endif
		else
			text = text + " 0 0"
			if akWorn
				text = text + " 0"
			endif
		endif
		i += 1
	endwhile
	return text
EndFunction

; Reads a holder (`player` or plugin + id): `inventory ACTOR WEIGHT VALUE N ID COUNT [EQUIPPED]...`, ACTOR 1 when
; the holder is an actor (then each entry has IsEquipped), WEIGHT GetInventoryWeight, VALUE GetInventoryValue.
Function Inventory(string asLog, string asTag, string asRefPlugin, int aiRefId) global
	ObjectReference r = RefOf(asRefPlugin, aiRefId)
	if !r
		Put(asLog, asTag + " inventory none")
		return
	endif
	Actor a = r as Actor
	Put(asLog, asTag + " inventory " + ((a != None) as int) + " " + r.GetInventoryWeight() + " " + r.GetInventoryValue() + " " + InventoryText(r, a))
EndFunction

; Reads a placed holder found by its base and the position its record gives (GetFormFromFile gave no reference
; for the save place's temporary references in IT1's pilot): `found FORMID X Y Z` (the reference found within 100
; units, or `found none`), then the `inventory` line as Inventory writes it.
Function InventoryNear(string asLog, string asTag, string asPlugin, int aiBaseId, int aiX, int aiY, int aiZ) global
	Form base = Game.GetFormFromFile(aiBaseId, asPlugin)
	ObjectReference r = None
	if base
		r = Game.FindClosestReferenceOfType(base, aiX as float, aiY as float, aiZ as float, 100.0)
	endif
	if !r
		Put(asLog, asTag + " found none")
		return
	endif
	Put(asLog, asTag + " found " + r.GetFormID() + " " + r.GetPositionX() + " " + r.GetPositionY() + " " + r.GetPositionZ())
	Actor a = r as Actor
	Put(asLog, asTag + " inventory " + ((a != None) as int) + " " + r.GetInventoryWeight() + " " + r.GetInventoryValue() + " " + InventoryText(r, a))
EndFunction

; Changes the game: places one actor of the base aiBaseId at the player (enabled), waits one second, writes
; `found FORMID X Y Z` and the `inventory` line as Inventory writes it, and deletes the actor (`found none` when
; nothing was placed).
Function InventoryPlaced(string asLog, string asTag, string asPlugin, int aiBaseId) global
	Form base = Game.GetFormFromFile(aiBaseId, asPlugin)
	ObjectReference r = None
	if base
		r = Game.GetPlayer().PlaceAtMe(base, 1, false, false, false)
	endif
	if !r
		Put(asLog, asTag + " found none")
		return
	endif
	Utility.Wait(1.0)
	Put(asLog, asTag + " found " + r.GetFormID() + " " + r.GetPositionX() + " " + r.GetPositionY() + " " + r.GetPositionZ())
	Actor a = r as Actor
	Put(asLog, asTag + " inventory " + ((a != None) as int) + " " + r.GetInventoryWeight() + " " + r.GetInventoryValue() + " " + InventoryText(r, a))
	r.Delete()
EndFunction

; Reads one item on a holder: `holds COUNT EQUIPPED`, EQUIPPED -1 when the holder is not an actor.
Function Holds(string asLog, string asTag, string asRefPlugin, int aiRefId, string asItemPlugin, int aiItemId) global
	ObjectReference r = RefOf(asRefPlugin, aiRefId)
	Form f = Game.GetFormFromFile(aiItemId, asItemPlugin)
	if !(r && f)
		Put(asLog, asTag + " holds none")
		return
	endif
	Actor a = r as Actor
	int worn = -1
	if a
		worn = a.IsEquipped(f) as int
	endif
	Put(asLog, asTag + " holds " + r.GetItemCount(f) + " " + worn)
EndFunction

; Changes the game: aiDraws draws of a leveled list. One container of the base aiHolderId is placed, initially
; disabled, at the player and emptied; each draw counts the forms left in the holder (LEFT, the length of
; GetInventoryItems; 0 when the last emptying worked), adds the list (AddItem, aiCount), writes
; `draw I LEFT VALUE INVENTORY` (VALUE GetInventoryValue, INVENTORY as InventoryText) and empties the holder again
; (RemoveAllItems, nothing transferred). `drawstart LEVEL TIME INVENTORY` and `drawend N LEVEL TIME INVENTORY` give
; the player's level and the real time before and after; the holder is deleted at the end.
Function Draws(string asLog, string asTag, string asPlugin, int aiHolderId, int aiListId, int aiCount, int aiDraws) global
	Form base = Game.GetFormFromFile(aiHolderId, asPlugin)
	Form list = Game.GetFormFromFile(aiListId, asPlugin)
	Actor p = Game.GetPlayer()
	if !(base && list)
		Put(asLog, asTag + " drawstart none")
		return
	endif
	ObjectReference h = p.PlaceAtMe(base, 1, false, true, false)
	if !h
		Put(asLog, asTag + " drawstart none")
		return
	endif
	h.RemoveAllItems(None, false)
	Put(asLog, asTag + " drawstart " + p.GetLevel() + " " + Utility.GetCurrentRealTime() + " " + InventoryText(h, None))
	int i = 0
	while i < aiDraws
		int left = -1
		Form[] before = h.GetInventoryItems()
		if before
			left = before.Length
		endif
		h.AddItem(list, aiCount, true)
		Put(asLog, asTag + " draw " + i + " " + left + " " + h.GetInventoryValue() + " " + InventoryText(h, None))
		h.RemoveAllItems(None, false)
		i += 1
	endwhile
	Put(asLog, asTag + " drawend " + aiDraws + " " + p.GetLevel() + " " + Utility.GetCurrentRealTime() + " " + InventoryText(h, None))
	h.Delete()
EndFunction

; Changes the game: aiDraws containers of the base aiContainerId placed one at a time at the player, initially
; disabled; each writes `draw I 0 VALUE INVENTORY` as Draws does and is deleted. The container's own records give
; its contents (the path a container's start takes). `drawstart LEVEL TIME 0` and `drawend N LEVEL TIME 0`.
Function Spawns(string asLog, string asTag, string asPlugin, int aiContainerId, int aiDraws) global
	Form base = Game.GetFormFromFile(aiContainerId, asPlugin)
	Actor p = Game.GetPlayer()
	if !base
		Put(asLog, asTag + " drawstart none")
		return
	endif
	Put(asLog, asTag + " drawstart " + p.GetLevel() + " " + Utility.GetCurrentRealTime() + " 0")
	int i = 0
	while i < aiDraws
		ObjectReference c = p.PlaceAtMe(base, 1, false, true, false)
		if c
			Put(asLog, asTag + " draw " + i + " 0 " + c.GetInventoryValue() + " " + InventoryText(c, None))
			c.Delete()
		else
			Put(asLog, asTag + " draw " + i + " none")
		endif
		i += 1
	endwhile
	Put(asLog, asTag + " drawend " + aiDraws + " " + p.GetLevel() + " " + Utility.GetCurrentRealTime() + " 0")
EndFunction

; The natives protocol's read: counts on the player and the placed holder, IsEquipped on the player, and the
; container of a tracked reference (its form ID; 0: none; -2: no reference tracked).
string Function NativeRead(Actor p, ObjectReference c, Form misc, Form a, Form b, Form u, Form wa, Form wb, ObjectReference r) global
	int where = -2
	if r
		ObjectReference k = r.GetContainer()
		where = 0
		if k
			where = k.GetFormID()
		endif
	endif
	int pm = -1
	int cm = -1
	if misc
		pm = p.GetItemCount(misc)
		if c
			cm = c.GetItemCount(misc)
		endif
	endif
	return "" + pm + " " + cm + " " + p.GetItemCount(a) + " " + (p.IsEquipped(a) as int) + " " + p.GetItemCount(b) + " " + (p.IsEquipped(b) as int) + " " + p.GetItemCount(u) + " " + (p.IsEquipped(u) as int) + " " + p.GetItemCount(wa) + " " + (p.IsEquipped(wa) as int) + " " + p.GetItemCount(wb) + " " + (p.IsEquipped(wb) as int) + " " + where
EndFunction

Function NativeStep(string asLog, string asTag, int aiStep, Actor p, ObjectReference c, Form misc, Form a, Form b, Form u, Form wa, Form wb, ObjectReference r) global
	string now = NativeRead(p, c, misc, a, b, u, wa, wb, r)
	Utility.Wait(1.0)
	Put(asLog, asTag + " native " + aiStep + " " + now + " " + NativeRead(p, c, misc, a, b, u, wa, wb, r))
EndFunction

; Changes the game: the item natives' protocol (docs/it1.md), in two calls (a call with ten arguments never ran in
; IT1's pilot). One line per step `native STEP READ READ`, the read right after the step and one second later
; (NativeRead's 13 numbers each). NativesItems: steps 0 to 11 with a container of aiHolderId placed (enabled) at the
; player and a persistent reference of the misc item; NativesEquip: a start read (step 100), steps 12 to 25, its
; misc counts -1 (not read) and no tracked reference (-2). Each removes what it added.
Function NativesItems(string asLog, string asTag, string asPlugin, int aiHolderId, int aiMiscId) global
	Actor p = Game.GetPlayer()
	Form base = Game.GetFormFromFile(aiHolderId, asPlugin)
	Form misc = Game.GetFormFromFile(aiMiscId, asPlugin)
	if !(base && misc)
		Put(asLog, asTag + " native none")
		return
	endif
	ObjectReference c = p.PlaceAtMe(base, 1, false, false, false)
	if !c
		Put(asLog, asTag + " native none")
		return
	endif
	c.RemoveAllItems(None, false)
	Form a = misc
	ObjectReference r = None
	NativeStep(asLog, asTag, 0, p, c, misc, a, a, a, a, a, r)
	c.AddItem(misc, 5, true)
	NativeStep(asLog, asTag, 1, p, c, misc, a, a, a, a, a, r)
	c.RemoveItem(misc, 2, true, None)
	NativeStep(asLog, asTag, 2, p, c, misc, a, a, a, a, a, r)
	c.RemoveItem(misc, 2, true, p)
	NativeStep(asLog, asTag, 3, p, c, misc, a, a, a, a, a, r)
	c.AddItem(misc, 3, true)
	NativeStep(asLog, asTag, 4, p, c, misc, a, a, a, a, a, r)
	c.RemoveAllItems(p, false)
	NativeStep(asLog, asTag, 5, p, c, misc, a, a, a, a, a, r)
	p.RemoveItem(misc, 100, true, None)
	NativeStep(asLog, asTag, 6, p, c, misc, a, a, a, a, a, r)
	r = p.PlaceAtMe(misc, 1, true, false, false)
	NativeStep(asLog, asTag, 7, p, c, misc, a, a, a, a, a, r)
	c.AddItem(r, 1, true)
	NativeStep(asLog, asTag, 8, p, c, misc, a, a, a, a, a, r)
	r.Drop(true)
	NativeStep(asLog, asTag, 9, p, c, misc, a, a, a, a, a, r)
	p.AddItem(r, 1, true)
	NativeStep(asLog, asTag, 10, p, c, misc, a, a, a, a, a, r)
	p.DropObject(misc, 1)
	NativeStep(asLog, asTag, 11, p, c, misc, a, a, a, a, a, r)
	p.RemoveItem(misc, 100, true, None)
	c.Delete()
EndFunction

Function NativesEquip(string asLog, string asTag, string asPlugin, int aiArmourA, int aiArmourB, int aiArmourUnheld, int aiWeaponA, int aiWeaponB) global
	Actor p = Game.GetPlayer()
	Form a = Game.GetFormFromFile(aiArmourA, asPlugin)
	Form b = Game.GetFormFromFile(aiArmourB, asPlugin)
	Form u = Game.GetFormFromFile(aiArmourUnheld, asPlugin)
	Form wa = Game.GetFormFromFile(aiWeaponA, asPlugin)
	Form wb = Game.GetFormFromFile(aiWeaponB, asPlugin)
	if !(a && b && u && wa && wb)
		Put(asLog, asTag + " native none")
		return
	endif
	ObjectReference c = None
	Form misc = None
	ObjectReference r = None
	NativeStep(asLog, asTag, 100, p, c, misc, a, b, u, wa, wb, r)
	p.AddItem(a, 1, true)
	NativeStep(asLog, asTag, 12, p, c, misc, a, b, u, wa, wb, r)
	p.EquipItem(a, false, true)
	NativeStep(asLog, asTag, 13, p, c, misc, a, b, u, wa, wb, r)
	p.AddItem(b, 1, true)
	NativeStep(asLog, asTag, 14, p, c, misc, a, b, u, wa, wb, r)
	p.EquipItem(b, false, true)
	NativeStep(asLog, asTag, 15, p, c, misc, a, b, u, wa, wb, r)
	p.UnequipItem(b, false, true)
	NativeStep(asLog, asTag, 16, p, c, misc, a, b, u, wa, wb, r)
	p.EquipItem(u, false, true)
	NativeStep(asLog, asTag, 17, p, c, misc, a, b, u, wa, wb, r)
	p.AddItem(wa, 1, true)
	NativeStep(asLog, asTag, 18, p, c, misc, a, b, u, wa, wb, r)
	p.EquipItem(wa, false, true)
	NativeStep(asLog, asTag, 19, p, c, misc, a, b, u, wa, wb, r)
	p.AddItem(wb, 1, true)
	NativeStep(asLog, asTag, 20, p, c, misc, a, b, u, wa, wb, r)
	p.EquipItem(wb, false, true)
	NativeStep(asLog, asTag, 21, p, c, misc, a, b, u, wa, wb, r)
	p.DropObject(u, 1)
	NativeStep(asLog, asTag, 22, p, c, misc, a, b, u, wa, wb, r)
	p.RemoveItem(b, 1, true, None)
	NativeStep(asLog, asTag, 23, p, c, misc, a, b, u, wa, wb, r)
	p.RemoveItem(wb, 1, true, None)
	NativeStep(asLog, asTag, 24, p, c, misc, a, b, u, wa, wb, r)
	p.RemoveItem(a, 100, true, None)
	p.RemoveItem(b, 100, true, None)
	p.RemoveItem(u, 100, true, None)
	p.RemoveItem(wa, 100, true, None)
	p.RemoveItem(wb, 100, true, None)
	NativeStep(asLog, asTag, 25, p, c, misc, a, b, u, wa, wb, r)
EndFunction

; The player's encumbrance read: GetInventoryWeight, the carry weight actor value and IsOverEncumbered.
string Function Burden(Actor p, ActorValue cw) global
	return "" + p.GetInventoryWeight() + " " + p.GetValue(cw) + " " + (p.IsOverEncumbered() as int)
EndFunction

; Changes the game: adds (or removes) whole units of the item aiItemId so that the player's inventory weight comes
; as close as it can to the carry weight actor value (aiCarryAvId) plus aiOffset, then writes
; `fill WEIGHT UNITS BEFORE AFTER LATER` (the item's weight, units added (negative: removed), and Burden before, right
; after and one second later).
Function FillTo(string asLog, string asTag, string asPlugin, int aiItemId, int aiCarryAvId, int aiOffset) global
	Actor p = Game.GetPlayer()
	Form item = Game.GetFormFromFile(aiItemId, asPlugin)
	ActorValue cw = AvOf(asPlugin, aiCarryAvId)
	if !(item && cw)
		Put(asLog, asTag + " fill none")
		return
	endif
	float w = item.GetWeight()
	if w <= 0.0
		Put(asLog, asTag + " fill none")
		return
	endif
	string before = Burden(p, cw)
	float need = p.GetValue(cw) + (aiOffset as float) - p.GetInventoryWeight()
	int units = 0
	if need >= 0.0
		units = ((need / w) + 0.5) as int
		if units > 0
			p.AddItem(item, units, true)
		endif
	else
		units = -(((-need / w) + 0.5) as int)
		if units < 0
			p.RemoveItem(item, -units, true, None)
		endif
	endif
	string after = Burden(p, cw)
	Utility.Wait(1.0)
	Put(asLog, asTag + " fill " + w + " " + units + " " + before + " " + after + " " + Burden(p, cw))
EndFunction

; ---------------------------------------------------------------------------------------------------------
; C1 (docs/c1.md): the Papyrus natives with the meaning of the condition functions the engine models.

; The subject of a C1 read: `player`; (asSubject `ref`) the reference aiId of asPlugin itself (GetFormFromFile); or
; (asSubject `near`) the reference closest to the player, within 4000 units, whose base is aiId of asPlugin
; (Game.FindClosestReferenceOfType at the player's position).
Actor Function Subject(string asSubject, string asPlugin, int aiId) global
	Actor p = Game.GetPlayer()
	if asSubject == "player"
		return p
	endif
	if asSubject == "ref"
		return Game.GetFormFromFile(aiId, asPlugin) as Actor
	endif
	Form base = Game.GetFormFromFile(aiId, asPlugin)
	if !base
		return None
	endif
	return Game.FindClosestReferenceOfType(base, p.GetPositionX(), p.GetPositionY(), p.GetPositionZ(), 4000.0) as Actor
EndFunction

; One read of a subject (Subject) against the form aiFormId of asPlugin, one line `ask SUBJECT VALUE...` (SUBJECT the
; subject's form ID, decimal) or `ask none` (no subject, or no form of the kind the read needs):
;   faction   IsInFaction GetFactionRank
;   setrank   (changes the game) SetFactionRank(faction, 2), then IsInFaction GetFactionRank
;   sex       GetActorBase().GetSex()                      (the form is not read)
;   perk      HasPerk
;   keyword   the reference's HasKeyword, then its base's (Form.HasKeyword)
;   cell      GetParentCell() == the form (0 or 1), then GetParentCell()'s form ID (0: none)
;   location  IsInLocation, then GetCurrentLocation()'s form ID (0: none)
;   dead      IsDead                                       (the form is not read)
;   kill      (changes the game) IsDead, Kill(None), one second, IsDead
;   where     GetParentCell()'s form ID (0: none), X Y Z, IsDead, IsDisabled   (the form is not read)
Function Ask(string asLog, string asTag, string asSubject, string asPlugin, int aiSubjectId, string asWhat, int aiFormId) global
	Actor a = Subject(asSubject, asPlugin, aiSubjectId)
	if !a
		Put(asLog, asTag + " ask none")
		return
	endif
	string head = asTag + " ask " + a.GetFormID()
	Form f = None
	if aiFormId != 0
		f = Game.GetFormFromFile(aiFormId, asPlugin)
	endif
	if asWhat == "faction" && (f as Faction)
		Put(asLog, head + " " + (a.IsInFaction(f as Faction) as int) + " " + a.GetFactionRank(f as Faction))
	elseif asWhat == "setrank" && (f as Faction)
		a.SetFactionRank(f as Faction, 2)
		Put(asLog, head + " " + (a.IsInFaction(f as Faction) as int) + " " + a.GetFactionRank(f as Faction))
	elseif asWhat == "sex"
		Put(asLog, head + " " + a.GetActorBase().GetSex())
	elseif asWhat == "perk" && (f as Perk)
		Put(asLog, head + " " + (a.HasPerk(f as Perk) as int))
	elseif asWhat == "keyword" && (f as Keyword)
		Put(asLog, head + " " + (a.HasKeyword(f as Keyword) as int) + " " + ((a.GetActorBase() as Form).HasKeyword(f as Keyword) as int))
	elseif asWhat == "cell" && (f as Cell)
		Cell c = a.GetParentCell()
		int cellId = 0
		if c
			cellId = c.GetFormID()
		endif
		Put(asLog, head + " " + ((c == (f as Cell)) as int) + " " + cellId)
	elseif asWhat == "location" && (f as Location)
		Location l = a.GetCurrentLocation()
		int locId = 0
		if l
			locId = l.GetFormID()
		endif
		Put(asLog, head + " " + (a.IsInLocation(f as Location) as int) + " " + locId)
	elseif asWhat == "dead"
		Put(asLog, head + " " + (a.IsDead() as int))
	elseif asWhat == "where"
		Cell w = a.GetParentCell()
		int whereId = 0
		if w
			whereId = w.GetFormID()
		endif
		Put(asLog, head + " " + whereId + " " + a.GetPositionX() + " " + a.GetPositionY() + " " + a.GetPositionZ() + " " + (a.IsDead() as int) + " " + (a.IsDisabled() as int))
	elseif asWhat == "kill"
		int deadBefore = a.IsDead() as int
		a.Kill(None)
		Utility.Wait(1.0)
		Put(asLog, head + " " + deadBefore + " " + (a.IsDead() as int))
	else
		Put(asLog, asTag + " ask none")
	endif
EndFunction

; Changes the game: sets the global aiId of asPlugin to aiValue (SetValue); `setglobal BEFORE AFTER`.
Function SetGlobal(string asLog, string asTag, string asPlugin, int aiId, int aiValue) global
	GlobalVariable g = Game.GetFormFromFile(aiId, asPlugin) as GlobalVariable
	if !g
		Put(asLog, asTag + " setglobal none")
		return
	endif
	float before = g.GetValue()
	g.SetValue(aiValue as float)
	Put(asLog, asTag + " setglobal " + before + " " + g.GetValue())
EndFunction

; Every reference with the keyword aiKeywordId of asPlugin within afRadius units of the player
; (FindAllReferencesWithKeyword), one line each: `seen FORMID BASEID CELLID DEAD DISABLED X Y Z` (DEAD -1 when
; the reference is not an actor), then `scan N` (`scan none` without the keyword).
Function Scan(string asLog, string asTag, string asPlugin, int aiKeywordId, int aiRadius) global
	Keyword k = Game.GetFormFromFile(aiKeywordId, asPlugin) as Keyword
	if !k
		Put(asLog, asTag + " scan none")
		return
	endif
	ObjectReference[] found = Game.GetPlayer().FindAllReferencesWithKeyword(k, aiRadius as float)
	int n = 0
	if found
		n = found.Length
	endif
	int i = 0
	while i < n
		ObjectReference r = found[i]
		int cellId = 0
		Cell c = r.GetParentCell()
		if c
			cellId = c.GetFormID()
		endif
		int dead = -1
		Actor a = r as Actor
		if a
			dead = a.IsDead() as int
		endif
		Put(asLog, asTag + " seen " + r.GetFormID() + " " + r.GetBaseObject().GetFormID() + " " + cellId + " " + dead + " " + (r.IsDisabled() as int) + " " + r.GetPositionX() + " " + r.GetPositionY() + " " + r.GetPositionZ())
		i += 1
	endwhile
	Put(asLog, asTag + " scan " + n)
EndFunction

; ---------------------------------------------------------------------------------------------------------
; AL1 (docs/al1.md): what the game puts in quest aliases, and leveled-list draws read with their value and weight.

; A reference as text: its form ID, its base's form ID, its parent cell's form ID (0: none), IsDisabled, Is3DLoaded
; and its position; `0` for none.
string Function RefText(ObjectReference r) global
	if !r
		return "0"
	endif
	int cellId = 0
	Cell c = r.GetParentCell()
	if c
		cellId = c.GetFormID()
	endif
	int baseId = 0
	Form b = r.GetBaseObject()
	if b
		baseId = b.GetFormID()
	endif
	return "" + r.GetFormID() + " " + baseId + " " + cellId + " " + (r.IsDisabled() as int) + " " + (r.Is3DLoaded() as int) + " " + r.GetPositionX() + " " + r.GetPositionY() + " " + r.GetPositionZ()
EndFunction

; One reference by its form ID: `ref REF...` (RefText; `ref 0` when the form is not a reference).
Function RefInfo(string asLog, string asTag, string asPlugin, int aiId) global
	Put(asLog, asTag + " ref " + RefText(Game.GetFormFromFile(aiId, asPlugin) as ObjectReference))
EndFunction

; The quest's IsRunning and GetStage as text.
string Function QuestText(Quest q) global
	return "" + (q.IsRunning() as int) + " " + q.GetStage()
EndFunction

; One reference alias (aiAliasId of the quest aiQuestId of asPlugin): `aliasref RUNNING STAGE REF...` (RefText of
; GetReference), `aliasref RUNNING STAGE -1` when the quest has no reference alias of that ID, `aliasref none` without
; the quest.
Function AliasRef(string asLog, string asTag, string asPlugin, int aiQuestId, int aiAliasId) global
	Quest q = QuestOf(asPlugin, aiQuestId)
	if !q
		Put(asLog, asTag + " aliasref none")
		return
	endif
	ReferenceAlias ra = q.GetAlias(aiAliasId) as ReferenceAlias
	if !ra
		Put(asLog, asTag + " aliasref " + QuestText(q) + " -1")
		return
	endif
	Put(asLog, asTag + " aliasref " + QuestText(q) + " " + RefText(ra.GetReference()))
EndFunction

; One collection alias: `collection RUNNING STAGE COUNT` (GetCount; -1 when the quest has no collection alias of that
; ID), then one line `member I REF...` per index from 0 (GetAt, RefText; at most 200), then `collectionend COUNT`.
; `collection none` without the quest.
Function AliasCollection(string asLog, string asTag, string asPlugin, int aiQuestId, int aiAliasId) global
	Quest q = QuestOf(asPlugin, aiQuestId)
	if !q
		Put(asLog, asTag + " collection none")
		return
	endif
	RefCollectionAlias ca = q.GetAlias(aiAliasId) as RefCollectionAlias
	if !ca
		Put(asLog, asTag + " collection " + QuestText(q) + " -1")
		return
	endif
	int n = ca.GetCount()
	Put(asLog, asTag + " collection " + QuestText(q) + " " + n)
	int i = 0
	while i < n && i < 200
		Put(asLog, asTag + " member " + i + " " + RefText(ca.GetAt(i)))
		i += 1
	endwhile
	Put(asLog, asTag + " collectionend " + ca.GetCount())
EndFunction

; Changes the game: starts the quest (Start); with aiRestart 1 a running quest is stopped first (Stop, then up to ten
; seconds for it to stop). `start RUNNING_BEFORE STOPPED STARTED RUNNING_AFTER STAGE` (STOPPED -1: not asked or not
; running; STARTED Start's return value), `start none` without the quest. Then, in the same call (before the quest's
; own scripts can move anything), one line `startref ID REF...` per reference alias aiFirstAlias to
; aiFirstAlias + aiAliases - 1 (RefText of GetReference; `startref ID -1` when it is not a reference alias).
Function StartQuest(string asLog, string asTag, string asPlugin, int aiQuestId, int aiRestart, int aiFirstAlias, int aiAliases) global
	Quest q = QuestOf(asPlugin, aiQuestId)
	if !q
		Put(asLog, asTag + " start none")
		return
	endif
	int before = q.IsRunning() as int
	int stopped = -1
	if aiRestart != 0 && before == 1
		q.Stop()
		int k = 0
		while q.IsRunning() && k < 20
			Utility.Wait(0.5)
			k += 1
		endwhile
		stopped = (!q.IsRunning()) as int
	endif
	int started = q.Start() as int
	string line = asTag + " start " + before + " " + stopped + " " + started + " " + QuestText(q)
	string[] refs = new string[0]
	int a = aiFirstAlias
	while a < aiFirstAlias + aiAliases && a < aiFirstAlias + 10
		ReferenceAlias ra = q.GetAlias(a) as ReferenceAlias
		if ra
			refs.Add(asTag + " startref " + a + " " + RefText(ra.GetReference()))
		else
			refs.Add(asTag + " startref " + a + " -1")
		endif
		a += 1
	endwhile
	Put(asLog, line)
	int i = 0
	while i < refs.Length
		Put(asLog, refs[i])
		i += 1
	endwhile
EndFunction

; The clocks: `clock REAL GAME` (seconds since the game launched; game days passed).
Function Clock(string asLog, string asTag) global
	Put(asLog, asTag + " clock " + Utility.GetCurrentRealTime() + " " + Utility.GetCurrentGameTime())
EndFunction

; Changes the game: aiDraws draws of the leveled list aiListId of asListPlugin into one container of the base
; aiHolderId of asHolderPlugin, placed initially disabled at the player and emptied, as Draws does; each draw writes
; `vdraw I VALUE WEIGHT AMMOVALUE AMMOCOUNT NA AMMOIDS... INVENTORY`: GetInventoryValue, GetInventoryWeight, the sum
; of count x GetGoldValue and the sum of counts over the forms that are ammunition (a cast to Ammo), the number of
; those forms and their form IDs, and InventoryText.
; `vdrawstart LEVEL TIME LEFT` and `vdrawend N LEVEL TIME`; the holder is deleted at the end.
Function DrawsValue(string asLog, string asTag, string asHolderPlugin, int aiHolderId, string asListPlugin, int aiListId, int aiDraws) global
	Form base = Game.GetFormFromFile(aiHolderId, asHolderPlugin)
	Form list = Game.GetFormFromFile(aiListId, asListPlugin)
	Actor p = Game.GetPlayer()
	if !(base && list)
		Put(asLog, asTag + " vdrawstart none")
		return
	endif
	ObjectReference h = p.PlaceAtMe(base, 1, false, true, false)
	if !h
		Put(asLog, asTag + " vdrawstart none")
		return
	endif
	h.RemoveAllItems(None, false)
	Put(asLog, asTag + " vdrawstart " + p.GetLevel() + " " + Utility.GetCurrentRealTime() + " " + InventoryText(h, None))
	int i = 0
	while i < aiDraws
		h.AddItem(list, 1, true)
		Form[] forms = h.GetInventoryItems()
		int ammoValue = 0
		int ammoCount = 0
		int ammoForms = 0
		string ammoIds = ""
		if forms
			int j = 0
			while j < forms.Length
				Form f = forms[j]
				if f && (f as Ammo)
					int c = h.GetItemCount(f)
					ammoCount += c
					ammoValue += c * f.GetGoldValue()
					ammoForms += 1
					ammoIds = ammoIds + " " + f.GetFormID()
				endif
				j += 1
			endwhile
		endif
		Put(asLog, asTag + " vdraw " + i + " " + h.GetInventoryValue() + " " + h.GetInventoryWeight() + " " + ammoValue + " " + ammoCount + " " + ammoForms + ammoIds + " " + InventoryText(h, None))
		h.RemoveAllItems(None, false)
		i += 1
	endwhile
	Put(asLog, asTag + " vdrawend " + aiDraws + " " + p.GetLevel() + " " + Utility.GetCurrentRealTime())
	h.Delete()
EndFunction

; ---------------------------------------------------------------------------------------------------------
; DM1 (docs/dm1.md): hits counted one by one, losses, death and the derived values of placed actors. The hit and death
; events are received by our second script, papyrus/osp_hits.psc, attached to the player by the console
; (`player.aps osp_hits`); these functions reach it through Hits() and name actors by its slots (0 the player) and
; actor values by its indexes (set by HitsAv from the private input). `X none` when the instance, the slot, the actor
; value or the form is missing.

osp_hits Function Hits() global
	return Game.GetPlayer() as osp_hits
EndFunction

; The value of the instance's actor value aiIndex on a, or `na`.
string Function AvText(Actor a, osp_hits h, int aiIndex) global
	ActorValue av = h.Av(aiIndex)
	if a && av
		return "" + a.GetValue(av)
	endif
	return "na"
EndFunction

; Starts the attached instance for this run (its log, empty slots, the player in slot 0): `hitsarm 1`, or `hitsarm none`
; when the script is not attached to the player.
Function HitsArm(string asLog, string asTag) global
	osp_hits h = Hits()
	if !h
		Put(asLog, asTag + " hitsarm none")
		return
	endif
	h.Arm(asLog)
	Put(asLog, asTag + " hitsarm " + (h.Armed() as int))
EndFunction

; Sets the instance's actor value aiIndex to the actor value aiId of asPlugin: `hitsav INDEX 1`.
Function HitsAv(string asLog, string asTag, int aiIndex, string asPlugin, int aiId) global
	osp_hits h = Hits()
	ActorValue av = AvOf(asPlugin, aiId)
	if !(h && av)
		Put(asLog, asTag + " hitsav none")
		return
	endif
	h.SetAv(aiIndex, av)
	Put(asLog, asTag + " hitsav " + aiIndex + " " + ((h.Av(aiIndex) == av) as int))
EndFunction

; An actor's state: `SLOT DEAD BLEEDING ESSENTIAL HEALTH BASE KILLERSLOT KILLERID REF...` (RefText).
string Function StateText(osp_hits h, int aiSlot, Actor a) global
	Actor k = a.GetKiller()
	int kid = 0
	if k
		kid = k.GetFormID()
	endif
	return "" + aiSlot + " " + (a.IsDead() as int) + " " + (a.IsBleedingOut() as int) + " " + (a.IsEssential() as int) + " " + AvText(a, h, 0) + " " + a.GetBaseValue(h.Av(0)) + " " + h.SlotOf(k) + " " + kid + " " + RefText(a)
EndFunction

; Holds in slot aiSlot the actor closest to the player (within 4000 units) whose base is aiBaseId of asPlugin, as
; placed by the console: `adopt STATE...` (StateText).
Function Adopt(string asLog, string asTag, int aiSlot, string asPlugin, int aiBaseId) global
	osp_hits h = Hits()
	Form base = Game.GetFormFromFile(aiBaseId, asPlugin)
	Actor p = Game.GetPlayer()
	if !(h && base && h.Av(0))
		Put(asLog, asTag + " adopt none")
		return
	endif
	Actor a = Game.FindClosestReferenceOfType(base, p.GetPositionX(), p.GetPositionY(), p.GetPositionZ(), 4000.0) as Actor
	if !(a && h.Hold(aiSlot, a))
		Put(asLog, asTag + " adopt none")
		return
	endif
	Put(asLog, asTag + " adopt " + StateText(h, aiSlot, a))
EndFunction

; Holds in slot aiSlot the actor reference aiRefId of asPlugin; with aiBring 1 it is moved first to 300 units from
; the player (MoveTo) and a second passes: `adoptref STATE...` (state before the move, then after).
Function AdoptRef(string asLog, string asTag, int aiSlot, string asPlugin, int aiRefId, int aiBring) global
	osp_hits h = Hits()
	Actor a = Game.GetFormFromFile(aiRefId, asPlugin) as Actor
	if !(h && a && h.Av(0))
		Put(asLog, asTag + " adoptref none")
		return
	endif
	Put(asLog, asTag + " adoptref " + StateText(h, -1, a))
	Bring(a, aiBring)
	h.Hold(aiSlot, a)
	Put(asLog, asTag + " adoptref " + StateText(h, aiSlot, a))
EndFunction

Function Bring(Actor a, int aiBring) global
	if aiBring != 0
		a.MoveTo(Game.GetPlayer(), 0.0, 300.0, 0.0, false)
		Utility.Wait(1.0)
	endif
EndFunction

; Holds in slot aiSlot the reference that the reference alias aiAliasId of the quest aiQuestId of asPlugin holds, as
; Adopt does; with aiBring 1 it is moved to the player first: `adoptalias RUNNING STAGE STATE...` before and after
; the move, `adoptalias RUNNING STAGE -1` when the alias is empty or not a reference alias.
Function AdoptAlias(string asLog, string asTag, int aiSlot, string asPlugin, int aiQuestId, int aiAliasId, int aiBring) global
	osp_hits h = Hits()
	Quest q = QuestOf(asPlugin, aiQuestId)
	if !(h && q && h.Av(0))
		Put(asLog, asTag + " adoptalias none")
		return
	endif
	ReferenceAlias ra = q.GetAlias(aiAliasId) as ReferenceAlias
	Actor a = None
	if ra
		a = ra.GetReference() as Actor
	endif
	if !a
		Put(asLog, asTag + " adoptalias " + QuestText(q) + " -1")
		return
	endif
	Put(asLog, asTag + " adoptalias " + QuestText(q) + " " + StateText(h, -1, a))
	Bring(a, aiBring)
	h.Hold(aiSlot, a)
	Put(asLog, asTag + " adoptalias " + QuestText(q) + " " + StateText(h, aiSlot, a))
EndFunction

; Changes the game: places one enabled actor of the base aiBaseId of asPlugin at the player and holds it in slot aiSlot;
; aiStrip 1 removes its items; aiHealth > 0 sets its health base to that and restores it: `spawn LEVEL STATE...`.
Function Spawn(string asLog, string asTag, int aiSlot, string asPlugin, int aiBaseId, int aiHealth, int aiStrip) global
	osp_hits h = Hits()
	Form base = Game.GetFormFromFile(aiBaseId, asPlugin)
	if !(h && base && h.Av(0))
		Put(asLog, asTag + " spawn none")
		return
	endif
	Actor a = Game.GetPlayer().PlaceAtMe(base, 1, false, false, false) as Actor
	if !(a && h.Hold(aiSlot, a))
		Put(asLog, asTag + " spawn none")
		return
	endif
	if aiStrip != 0
		a.RemoveAllItems(None, false)
	endif
	if aiHealth > 0
		a.SetValue(h.Av(0), aiHealth as float)
		a.RestoreValue(h.Av(0), 1000000.0)
	endif
	Put(asLog, asTag + " spawn " + a.GetLevel() + " " + StateText(h, aiSlot, a))
EndFunction

; Changes the game: empties the inventory of the actor in slot aiSlot (not the player), gives it the weapon aiWeaponId
; of asPlugin and, with aiAmmoId not 0, 500 of that ammunition, and equips the weapon; if it is not equipped half a
; second later, equips it once more and waits a second (version 2): `gear EQUIPPED AMMOCOUNT TRIES WEAPONID`, WEAPONID
; the form ID of the weapon the actor holds then (GetEquippedWeapon(0); 0: none).
Function Gear(string asLog, string asTag, int aiSlot, string asPlugin, int aiWeaponId, int aiAmmoId) global
	osp_hits h = Hits()
	Actor a = None
	if h && aiSlot > 0
		a = h.Slot(aiSlot)
	endif
	Form w = Game.GetFormFromFile(aiWeaponId, asPlugin)
	if !(a && w)
		Put(asLog, asTag + " gear none")
		return
	endif
	a.RemoveAllItems(None, false)
	a.AddItem(w, 1, true)
	Form am = None
	if aiAmmoId != 0
		am = Game.GetFormFromFile(aiAmmoId, asPlugin)
		if am
			a.AddItem(am, 500, true)
		endif
	endif
	a.EquipItem(w, false, true)
	Utility.Wait(0.5)
	int tries = 1
	if !a.IsEquipped(w)
		a.EquipItem(w, false, true)
		Utility.Wait(1.0)
		tries = 2
	endif
	int count = -1
	if am
		count = a.GetItemCount(am)
	endif
	Put(asLog, asTag + " gear " + (a.IsEquipped(w) as int) + " " + count + " " + tries + " " + h.IdOf(a.GetEquippedWeapon(0)))
EndFunction

; Changes the game: the actor in slot aiSlot starts combat with the one in aiTarget (StartCombat, preferred target):
; `fight 1 DISTANCE INCOMBAT TARGETSLOT WEAPONID`. Version 2 (after the first pilot, where the attacker stood about
; 290 units away for five minutes and never hit): the actor is first moved onto the target (MoveTo, no offset, as E2's
; console `moveto player`); a second later its distance to the target, whether it is in combat, its combat target's
; slot (-1: none or not a slot) and the form ID of its equipped weapon (0: none).
Function Fight(string asLog, string asTag, int aiSlot, int aiTarget) global
	osp_hits h = Hits()
	Actor a = None
	Actor t = None
	if h
		a = h.Slot(aiSlot)
		t = h.Slot(aiTarget)
	endif
	if !(a && t)
		Put(asLog, asTag + " fight none")
		return
	endif
	a.MoveTo(t, 0.0, 0.0, 0.0, false)
	a.StartCombat(t, true)
	Utility.Wait(1.0)
	Put(asLog, asTag + " fight 1 " + a.GetDistance(t) + " " + (a.IsInCombat() as int) + " " + h.SlotOf(a.GetCombatTarget()) + " " + h.IdOf(a.GetEquippedWeapon(0)))
EndFunction

; Changes the game: the player puts on (aiWear 1: AddItem and EquipItem) or takes off and drops from the inventory
; (aiWear 0: UnequipItem and RemoveItem) the armour aiArmourId of asPlugin; half a second later the read:
; `wear EQUIPPED DR_BEFORE DR_AFTER ER_BEFORE ER_AFTER` (actor values 12 and 13).
Function Wear(string asLog, string asTag, string asPlugin, int aiArmourId, int aiWear) global
	osp_hits h = Hits()
	Form f = Game.GetFormFromFile(aiArmourId, asPlugin)
	Actor p = Game.GetPlayer()
	if !(h && f)
		Put(asLog, asTag + " wear none")
		return
	endif
	string dr = AvText(p, h, 12)
	string er = AvText(p, h, 13)
	if aiWear != 0
		p.AddItem(f, 1, true)
		p.EquipItem(f, false, true)
	else
		p.UnequipItem(f, false, true)
		p.RemoveItem(f, p.GetItemCount(f), true, None)
	endif
	Utility.Wait(0.5)
	Put(asLog, asTag + " wear " + (p.IsEquipped(f) as int) + " " + dr + " " + AvText(p, h, 12) + " " + er + " " + AvText(p, h, 13))
EndFunction

; Changes the game: sets the base of the actor value aiIndex of the actor in slot aiSlot to aiValue (SetValue), and
; for health (index 0) restores it: `setv BEFORE AFTER BASE METHOD`. Version 3 (the second pilot's SetValue of a
; placed actor's physical resistance left it at 0): when the value read after SetValue is not aiValue, ModValue by
; the difference; METHOD 1 when SetValue held, 2 when ModValue was used and held, 3 when neither held.
Function Setv(string asLog, string asTag, int aiSlot, int aiIndex, int aiValue) global
	osp_hits h = Hits()
	Actor a = None
	ActorValue av = None
	if h
		a = h.Slot(aiSlot)
		av = h.Av(aiIndex)
	endif
	if !(a && av)
		Put(asLog, asTag + " setv none")
		return
	endif
	float before = a.GetValue(av)
	a.SetValue(av, aiValue as float)
	if aiIndex == 0
		a.RestoreValue(av, 1000000.0)
	endif
	int method = 1
	float now = a.GetValue(av)
	if aiIndex != 0 && (now - (aiValue as float) > 0.01 || (aiValue as float) - now > 0.01)
		a.ModValue(av, (aiValue as float) - now)
		method = 2
		now = a.GetValue(av)
		if now - (aiValue as float) > 0.01 || (aiValue as float) - now > 0.01
			method = 3
		endif
	endif
	Put(asLog, asTag + " setv " + before + " " + a.GetValue(av) + " " + a.GetBaseValue(av) + " " + method)
EndFunction

; Restores the actor's health by afAmount and the six body conditions (indexes 1 to 6) fully.
Function Mend(Actor a, osp_hits h, float afAmount) global
	a.RestoreValue(h.Av(0), afAmount)
	int i = 1
	while i <= 6
		if h.Av(i)
			a.RestoreValue(h.Av(i), 1000.0)
		endif
		i += 1
	endwhile
EndFunction

; Watches the health of the actor in slot aiSlot for aiSeconds of game time, reading it after every Utility.Wait(0.01):
;   `watch T0 HEALTH BASE MAXIMUM DR ER PR RR RADS DIST1` (MAXIMUM = HEALTH / GetValuePercentage; actor values 12
;       to 16; DIST1 the distance to the actor in slot 1, -1 when none: version 2)
;   `drop N T BEFORE AFTER` for every read lower than the one before it
;   `restore T BEFORE AFTER` when the health falls under half its maximum: RestoreValue by exactly the loss since the
;       maximum, and the six body conditions fully
;   `watchend POLLS DROPS T HEALTH RADS DEAD DIST1`; a hit during a restore (the read after it lower than the
;       read before) is also written as a drop (version 2)
; It stops early when the actor is dead.
Function Watch(string asLog, string asTag, int aiSlot, int aiSeconds) global
	osp_hits h = Hits()
	Actor a = None
	ActorValue hv = None
	if h
		a = h.Slot(aiSlot)
		hv = h.Av(0)
	endif
	if !(a && hv)
		Put(asLog, asTag + " watch none")
		return
	endif
	float now = Utility.GetCurrentRealTime()
	float last = a.GetValue(hv)
	float pct = a.GetValuePercentage(hv)
	float maximum = last
	if pct > 0.0
		maximum = last / pct
	endif
	Put(asLog, asTag + " watch " + now + " " + last + " " + a.GetBaseValue(hv) + " " + maximum + " " + AvText(a, h, 12) + " " + AvText(a, h, 13) + " " + AvText(a, h, 14) + " " + AvText(a, h, 15) + " " + AvText(a, h, 16) + " " + Apart(a, h.Slot(1)))
	float stop = now + (aiSeconds as float)
	int polls = 0
	int drops = 0
	while now < stop && !a.IsDead()
		Utility.Wait(0.01)
		float v = a.GetValue(hv)
		now = Utility.GetCurrentRealTime()
		polls += 1
		if v < last - 0.00001
			drops += 1
			Put(asLog, asTag + " drop " + drops + " " + now + " " + last + " " + v)
		endif
		last = v
		if v < maximum * 0.5
			Mend(a, h, maximum - v)
			float after = a.GetValue(hv)
			Put(asLog, asTag + " restore " + Utility.GetCurrentRealTime() + " " + v + " " + after)
			if after < v - 0.00001
				; a hit landed during the restore (version 2: the first pilot lost such hits)
				drops += 1
				Put(asLog, asTag + " drop " + drops + " " + Utility.GetCurrentRealTime() + " " + v + " " + after)
			endif
			last = after
		endif
	endwhile
	Put(asLog, asTag + " watchend " + polls + " " + drops + " " + now + " " + a.GetValue(hv) + " " + AvText(a, h, 16) + " " + (a.IsDead() as int) + " " + Apart(a, h.Slot(1)))
EndFunction

; The distance between two actors (-1: one is missing).
float Function Apart(Actor akA, Actor akB) global
	if akA && akB
		return akA.GetDistance(akB)
	endif
	return -1.0
EndFunction

; Changes the game: the player fires the weapon aiWeaponId of asPlugin (Weapon.Fire, with the ammunition aiAmmoId, of
; which the player is given twice the shots) aiShots times; before each shot the actor in slot aiSlot is moved to 256
; units from the player along +y (MoveTo; the run turns the player to face +y first) and half a second passes; one
; second after each shot: `shot I T BEFORE AFTER` (its health), then `shotend N`.
Function FireAt(string asLog, string asTag, string asPlugin, int aiWeaponId, int aiAmmoId, int aiShots, int aiSlot) global
	osp_hits h = Hits()
	Weapon w = Game.GetFormFromFile(aiWeaponId, asPlugin) as Weapon
	Ammo am = None
	if aiAmmoId != 0
		am = Game.GetFormFromFile(aiAmmoId, asPlugin) as Ammo
	endif
	Actor v = None
	if h
		v = h.Slot(aiSlot)
	endif
	Actor p = Game.GetPlayer()
	if !(v && w && h.Av(0))
		Put(asLog, asTag + " shot none")
		return
	endif
	if am
		p.AddItem(am, aiShots * 2, true)
	endif
	int i = 0
	while i < aiShots
		v.MoveTo(p, 0.0, 256.0, 0.0, false)
		Utility.Wait(0.5)
		float before = v.GetValue(h.Av(0))
		float t = Utility.GetCurrentRealTime()
		w.Fire(p, am)
		Utility.Wait(1.0)
		Put(asLog, asTag + " shot " + i + " " + t + " " + before + " " + v.GetValue(h.Av(0)))
		i += 1
	endwhile
	Put(asLog, asTag + " shotend " + aiShots)
EndFunction

; The state of the actor in slot aiSlot: `status STATE...` (StateText).
Function Status(string asLog, string asTag, int aiSlot) global
	osp_hits h = Hits()
	Actor a = None
	if h
		a = h.Slot(aiSlot)
	endif
	if !(a && h.Av(0))
		Put(asLog, asTag + " status none")
		return
	endif
	Put(asLog, asTag + " status " + StateText(h, aiSlot, a))
EndFunction

; The state at 0, 1 and 3 seconds after a change: `NAMEat S STATE...`.
Function After(string asLog, string asTag, string asName, osp_hits h, int aiSlot, Actor a) global
	Put(asLog, asTag + " " + asName + "at 0 " + StateText(h, aiSlot, a))
	Utility.Wait(1.0)
	Put(asLog, asTag + " " + asName + "at 1 " + StateText(h, aiSlot, a))
	Utility.Wait(2.0)
	Put(asLog, asTag + " " + asName + "at 3 " + StateText(h, aiSlot, a))
EndFunction

; Changes the game: damages the health of the actor in slot aiSlot by its value plus 10 (DamageValue):
; `hurt T BEFORE AFTER`, then the state at 0, 1 and 3 seconds (`hurtat`).
Function Hurt(string asLog, string asTag, int aiSlot) global
	osp_hits h = Hits()
	Actor a = None
	if h
		a = h.Slot(aiSlot)
	endif
	if !(a && h.Av(0))
		Put(asLog, asTag + " hurt none")
		return
	endif
	float before = a.GetValue(h.Av(0))
	float t = Utility.GetCurrentRealTime()
	a.DamageValue(h.Av(0), before + 10.0)
	Put(asLog, asTag + " hurt " + t + " " + before + " " + a.GetValue(h.Av(0)))
	After(asLog, asTag, "hurt", h, aiSlot, a)
EndFunction

; Changes the game: Kill on the actor in slot aiSlot with the actor in slot aiKiller as the killer (-1: None):
; `kill T DEAD_BEFORE`, then the state at 0, 1 and 3 seconds (`killat`).
Function KillSlot(string asLog, string asTag, int aiSlot, int aiKiller) global
	osp_hits h = Hits()
	Actor a = None
	Actor k = None
	if h
		a = h.Slot(aiSlot)
		k = h.Slot(aiKiller)
	endif
	if !(a && h.Av(0)) || (aiKiller >= 0 && !k)
		Put(asLog, asTag + " kill none")
		return
	endif
	float t = Utility.GetCurrentRealTime()
	int before = a.IsDead() as int
	a.Kill(k)
	Put(asLog, asTag + " kill " + t + " " + before)
	After(asLog, asTag, "kill", h, aiSlot, a)
EndFunction

; Changes the game: disables and deletes the actor in slot aiSlot (not the player) and empties the slot: `removed 1`.
Function Remove(string asLog, string asTag, int aiSlot) global
	osp_hits h = Hits()
	Actor a = None
	if h && aiSlot > 0
		a = h.Slot(aiSlot)
	endif
	if !a
		Put(asLog, asTag + " removed none")
		return
	endif
	h.Release(aiSlot)
	a.Disable(false)
	a.Delete()
	Put(asLog, asTag + " removed 1")
EndFunction

; Changes the game: places one enabled actor of the base aiBaseId of asPlugin at the player, waits a second, then
; `stats LEVEL` and the three numbers of Values for health, action points and carry weight (indexes 0, 7, 8) and
; GetValue of strength, endurance and agility (9, 10, 11); the actor is deleted.
Function StatsOf(string asLog, string asTag, string asPlugin, int aiBaseId) global
	osp_hits h = Hits()
	Form base = Game.GetFormFromFile(aiBaseId, asPlugin)
	if !(h && base && h.Av(0) && h.Av(7) && h.Av(8))
		Put(asLog, asTag + " stats none")
		return
	endif
	Actor a = Game.GetPlayer().PlaceAtMe(base, 1, false, false, false) as Actor
	if !a
		Put(asLog, asTag + " stats none")
		return
	endif
	Utility.Wait(1.0)
	Put(asLog, asTag + " stats " + a.GetLevel() + " " + Triple(a, h.Av(0)) + " " + Triple(a, h.Av(7)) + " " + Triple(a, h.Av(8)) + " " + AvText(a, h, 9) + " " + AvText(a, h, 10) + " " + AvText(a, h, 11))
	a.Disable(false)
	a.Delete()
EndFunction

; A placed actor by its form ID: `deadref DEAD DISABLED LOADED REF...` (RefText), `deadref none` when the form is not
; an actor reference.
Function DeadRef(string asLog, string asTag, string asPlugin, int aiRefId) global
	Actor a = Game.GetFormFromFile(aiRefId, asPlugin) as Actor
	if !a
		Put(asLog, asTag + " deadref none")
		return
	endif
	Put(asLog, asTag + " deadref " + (a.IsDead() as int) + " " + (a.IsDisabled() as int) + " " + (a.Is3DLoaded() as int) + " " + RefText(a))
EndFunction

; ---------------------------------------------------------------------------------------------------------
; AM1 (docs/am1.md): the ammunition that comes with a weapon given to the player or to a placed actor, and the start
; inventories of placed actors.

; Changes the game: aiDraws gifts of the form aiFormId (aiCount each, AddItem) to one holder: the player when
; aiHolderId is 0, else one actor of the base aiHolderId placed (enabled) at the player for the whole call and deleted
; at the end. One second after the holder is chosen, `gstart LEVEL TIME INVENTORY` (InventoryText, no IsEquipped);
; after each gift `give I INVENTORY`, and then every form whose count rose above its start count (0 for a form not
; held at the start) is removed down to it (RemoveItem, nothing transferred); `gend N LEVEL TIME`. `gstart none` when
; the holder or the form is missing, `gstart over N` (and nothing given) when the holder starts with more than 256
; forms (two arrays of 128 keep the start counts).
Function GiveRead(string asLog, string asTag, string asPlugin, int aiHolderId, int aiFormId, int aiCount, int aiDraws) global
	Actor p = Game.GetPlayer()
	Form f = Game.GetFormFromFile(aiFormId, asPlugin)
	ObjectReference h = p
	bool placed = false
	if aiHolderId != 0
		h = None
		Form base = Game.GetFormFromFile(aiHolderId, asPlugin)
		if base
			h = p.PlaceAtMe(base, 1, false, false, false)
			placed = true
		endif
	endif
	if !(h && f)
		if placed && h
			h.Delete()
		endif
		Put(asLog, asTag + " gstart none")
		return
	endif
	Utility.Wait(1.0)
	Form[] start = h.GetInventoryItems()
	int[] counts = new int[128]
	int[] counts2 = new int[128]
	int n = 0
	if start
		n = start.Length
	endif
	if n > 256
		if placed
			h.Delete()
		endif
		Put(asLog, asTag + " gstart over " + n)
		return
	endif
	int j = 0
	while j < n
		if start[j]
			if j < 128
				counts[j] = h.GetItemCount(start[j])
			else
				counts2[j - 128] = h.GetItemCount(start[j])
			endif
		endif
		j += 1
	endwhile
	int level = 0
	Actor ha = h as Actor
	if ha
		level = ha.GetLevel()
	endif
	Put(asLog, asTag + " gstart " + level + " " + Utility.GetCurrentRealTime() + " " + InventoryText(h, None))
	int i = 0
	while i < aiDraws
		h.AddItem(f, aiCount, true)
		Put(asLog, asTag + " give " + i + " " + InventoryText(h, None))
		Form[] now = h.GetInventoryItems()
		if now
			int k = 0
			while k < now.Length
				Form g = now[k]
				if g
					int target = 0
					int at = -1
					if start
						at = start.Find(g)
					endif
					if at >= 0 && at < 128
						target = counts[at]
					elseif at >= 128
						target = counts2[at - 128]
					endif
					int held = h.GetItemCount(g)
					if held > target
						h.RemoveItem(g, held - target, true, None)
					endif
				endif
				k += 1
			endwhile
		endif
		i += 1
	endwhile
	Put(asLog, asTag + " gend " + aiDraws + " " + level + " " + Utility.GetCurrentRealTime())
	if placed
		h.Delete()
	endif
EndFunction

; Changes the game: aiCount actors of the base aiBaseId placed (enabled) at the player one at a time; each writes
; `pnow I INVENTORY` at once and `pdraw I LEVEL INVENTORY` one second later (InventoryText, no IsEquipped), and is
; deleted. `pstart LEVEL TIME` and `pend N LEVEL TIME` give the player's level and the real time; `pdraw I none` when
; nothing was placed, `pstart none` without the base.
Function PlacedMany(string asLog, string asTag, string asPlugin, int aiBaseId, int aiCount) global
	Actor p = Game.GetPlayer()
	Form base = Game.GetFormFromFile(aiBaseId, asPlugin)
	if !base
		Put(asLog, asTag + " pstart none")
		return
	endif
	Put(asLog, asTag + " pstart " + p.GetLevel() + " " + Utility.GetCurrentRealTime())
	int i = 0
	while i < aiCount
		ObjectReference r = p.PlaceAtMe(base, 1, false, false, false)
		if r
			Put(asLog, asTag + " pnow " + i + " " + InventoryText(r, None))
			Utility.Wait(1.0)
			int level = 0
			Actor a = r as Actor
			if a
				level = a.GetLevel()
			endif
			Put(asLog, asTag + " pdraw " + i + " " + level + " " + InventoryText(r, None))
			r.Delete()
		else
			Put(asLog, asTag + " pdraw " + i + " none")
		endif
		i += 1
	endwhile
	Put(asLog, asTag + " pend " + aiCount + " " + p.GetLevel() + " " + Utility.GetCurrentRealTime())
EndFunction

; ---------------------------------------------------------------------------------------------------------
; EF1 (docs/ef1.md): effects of the game's own items and spells on the player (or an actor in a slot of our second
; script). The actor values read are the instance's (set by HitsAv from the private input), named by index; aiMask
; picks them (bit i for index i, 0 to 19) and its bits from 20 up name the slot (0 the player). `X none` when the
; instance, the slot or a form is missing.

; The actor values of aMask on a: ` I:VALUE:BASE:PERCENTAGE` for each (`I:na` when the index holds none).
string Function EfRead(Actor a, osp_hits h, int aiMask) global
	string s = ""
	int i = 0
	int bit = 1
	while i < 20
		if (aiMask / bit) % 2 == 1
			ActorValue av = h.Av(i)
			if av
				s = s + " " + i + ":" + a.GetValue(av) + ":" + a.GetBaseValue(av) + ":" + a.GetValuePercentage(av)
			else
				s = s + " " + i + ":na"
			endif
		endif
		i += 1
		bit *= 2
	endwhile
	return s
EndFunction

; Two reads of membership: `me 0|1` (HasMagicEffect of x), `xs 0|1` (HasSpell of x), `xp 0|1` (HasPerk of x) or
; `x -1` (x none or of another kind), then `fs 0|1` (HasSpell of f) or `fs -1` (f not a spell).
string Function EfHas(Actor a, Form f, Form x) global
	string s = "x -1"
	MagicEffect me = x as MagicEffect
	Spell xs = x as Spell
	Perk xp = x as Perk
	if me
		s = "me " + (a.HasMagicEffect(me) as int)
	elseif xs
		s = "xs " + (a.HasSpell(xs) as int)
	elseif xp
		s = "xp " + (a.HasPerk(xp) as int)
	endif
	Spell fs = f as Spell
	if fs
		return s + " fs " + (a.HasSpell(fs) as int)
	endif
	return s + " fs -1"
EndFunction

; Changes the game: one action on a, `WHAT RESULT...`:
;   1 consume g: AddItem 1 (silent), EquipItem (silent): `1 COUNT_BEFORE COUNT_AFTER_ADD COUNT_AFTER_EQUIP`
;   2 cast g (a spell) from a at a: `2 1`;  3 AddSpell g: `3 RETURN`;  5 RemoveSpell g: `5 RETURN`;
;   6 AddPerk x: `6 HASPERK_AFTER`;  7 RemovePerk x: `7 HASPERK_AFTER`;  8 DispelSpell g: `8 RETURN`;
;   9 Kill (no killer): `9 DEAD_AFTER`;  anything else: `0`.  `WHAT none` when the form is not of the kind.
string Function EfAct(Actor a, int aiWhat, Form g, Form x) global
	Spell s = g as Spell
	Perk p = x as Perk
	if aiWhat == 1
		if !g
			return "1 none"
		endif
		int c0 = a.GetItemCount(g)
		a.AddItem(g, 1, true)
		int c1 = a.GetItemCount(g)
		a.EquipItem(g, false, true)
		return "1 " + c0 + " " + c1 + " " + a.GetItemCount(g)
	elseif aiWhat == 2 || aiWhat == 3 || aiWhat == 5 || aiWhat == 8
		if !s
			return "" + aiWhat + " none"
		endif
		if aiWhat == 2
			s.Cast(a, a)
			return "2 1"
		elseif aiWhat == 3
			return "3 " + (a.AddSpell(s, false) as int)
		elseif aiWhat == 5
			return "5 " + (a.RemoveSpell(s) as int)
		endif
		return "8 " + (a.DispelSpell(s) as int)
	elseif aiWhat == 6 || aiWhat == 7
		if !p
			return "" + aiWhat + " none"
		endif
		if aiWhat == 6
			a.AddPerk(p, false)
		else
			a.RemovePerk(p)
		endif
		return "" + aiWhat + " " + (a.HasPerk(p) as int)
	elseif aiWhat == 9
		a.Kill(None)
		return "9 " + (a.IsDead() as int)
	endif
	return "0"
EndFunction

; Changes the game (EfAct): tracks an effect for aiSeconds of real time. aiHow = FIRST + 10 x SECOND + 100 x TENTHS
; (+ 1000000: the second action acts on the extra form): the first action at once on the form aiFormId, the second
; (0: none) TENTHS tenths of a second after the start. aiExtraId (0: none) is the extra form, read by EfHas and taken
; by the perk actions. Writes
;   `trkbegin T0 HAS | AVS` before the first action (EfHas, EfRead), `act N T RESULT` after each action (T from T0),
;   `trk TA TB HAS | AVS` after every Utility.Wait(0.05) whose reads differ from the last line's, and at least every
;       half second (TA before the reads, TB after them, from T0),
;   `trkend LINES T COUNT DEAD` (COUNT the item count of the form, DEAD of the actor).
Function EfTrack(string asLog, string asTag, string asPlugin, int aiFormId, int aiHow, int aiSeconds, int aiExtraId, int aiMask) global
	osp_hits h = Hits()
	Actor a = None
	if h
		a = h.Slot(aiMask / 1048576)
	endif
	int mask = aiMask % 1048576
	Form f = None
	if aiFormId > 0
		f = Game.GetFormFromFile(aiFormId, asPlugin)
	endif
	Form x = None
	if aiExtraId > 0
		x = Game.GetFormFromFile(aiExtraId, asPlugin)
	endif
	if !a || (aiFormId > 0 && !f) || (aiExtraId > 0 && !x)
		Put(asLog, asTag + " trk none")
		return
	endif
	int first = aiHow % 10
	int second = (aiHow / 10) % 10
	float t2 = (((aiHow / 100) % 10000) as float) / 10.0
	Form g2 = f
	if aiHow >= 1000000
		g2 = x
	endif
	float t0 = Utility.GetCurrentRealTime()
	string last = EfRead(a, h, mask)
	string has = EfHas(a, f, x)
	Put(asLog, asTag + " trkbegin " + t0 + " " + has + " |" + last)
	string act = EfAct(a, first, f, x)
	float t = Utility.GetCurrentRealTime()
	Put(asLog, asTag + " act 1 " + (t - t0) + " " + act)
	bool done2 = second == 0
	float stop = t0 + (aiSeconds as float)
	float lastPut = t
	int lines = 0
	while t < stop
		Utility.Wait(0.05)
		t = Utility.GetCurrentRealTime()
		if !done2 && t - t0 >= t2
			string act2 = EfAct(a, second, g2, x)
			Put(asLog, asTag + " act 2 " + (Utility.GetCurrentRealTime() - t0) + " " + act2)
			done2 = true
			t = Utility.GetCurrentRealTime()
		endif
		string now = EfRead(a, h, mask)
		string hasNow = EfHas(a, f, x)
		float tb = Utility.GetCurrentRealTime()
		if now != last || hasNow != has || tb - lastPut >= 0.5
			Put(asLog, asTag + " trk " + (t - t0) + " " + (tb - t0) + " " + hasNow + " |" + now)
			last = now
			has = hasNow
			lastPut = tb
			lines += 1
		endif
	endwhile
	int count = 0
	if f
		count = a.GetItemCount(f)
	endif
	Put(asLog, asTag + " trkend " + lines + " " + (Utility.GetCurrentRealTime() - t0) + " " + count + " " + (a.IsDead() as int))
EndFunction

; The spells of an actor: the player (aiBaseId 0) or one actor placed initially disabled from the base aiBaseId of
; asPlugin at the player. HasSpell of each of the spells aiS1 to aiS4 of asPlugin (0: none, written -1) at once and one
; second later: `spells REFID 0 H1 H2 H3 H4` and `spells REFID 1 H1 H2 H3 H4`; the placed actor is deleted after.
; Changes the game: an actor placed (disabled) and deleted.
Function EfSpells(string asLog, string asTag, string asPlugin, int aiBaseId, int aiS1, int aiS2, int aiS3, int aiS4) global
	Actor a = Game.GetPlayer()
	if aiBaseId > 0
		Form base = Game.GetFormFromFile(aiBaseId, asPlugin)
		a = None
		if base
			a = Game.GetPlayer().PlaceAtMe(base, 1, false, true, false) as Actor
		endif
	endif
	if !a
		Put(asLog, asTag + " spells none")
		return
	endif
	int[] ids = new int[4]
	ids[0] = aiS1
	ids[1] = aiS2
	ids[2] = aiS3
	ids[3] = aiS4
	int pass = 0
	while pass < 2
		string s = ""
		int i = 0
		while i < 4
			int v = -1
			if ids[i] > 0
				Form sp = Game.GetFormFromFile(ids[i], asPlugin)
				if sp
					v = a.HasSpell(sp) as int
				else
					v = -2
				endif
			endif
			s = s + " " + v
			i += 1
		endwhile
		Put(asLog, asTag + " spells " + a.GetFormID() + " " + pass + s)
		if pass == 0
			Utility.Wait(1.0)
		endif
		pass += 1
	endwhile
	if aiBaseId > 0
		a.Delete()
	endif
EndFunction

; Changes the game: aiDoses doses of the ingestible aiItemId of asPlugin consumed by the player (AddItem 1 silent,
; EquipItem silent), one every 1.5 seconds; the addiction spell aiSpellId is read by HasSpell one second after each
; dose. aiMode 1 (fresh): before each dose, the addiction spell is removed if held and the actor value aiAvIndex of the
; instance restored by 10000. aiMode 2 (repeated): the spell is removed only after it was read held; the actor value
; is never restored. `dose I HELD AV_BEFORE AV_AFTER COUNT T` per dose (HELD 0 or 1 a second after it; AV_BEFORE
; after the fresh reset, AV_AFTER with HELD; COUNT the item count after the dose), `doseend DOSES HELDS T`.
Function EfAddict(string asLog, string asTag, string asPlugin, int aiItemId, int aiAvIndex, int aiSpellId, int aiDoses, int aiMode) global
	osp_hits h = Hits()
	Actor p = Game.GetPlayer()
	Form item = Game.GetFormFromFile(aiItemId, asPlugin)
	Spell s = Game.GetFormFromFile(aiSpellId, asPlugin) as Spell
	ActorValue av = None
	if h
		av = h.Av(aiAvIndex)
	endif
	if !(item && s && av)
		Put(asLog, asTag + " dose none")
		return
	endif
	int i = 0
	int helds = 0
	while i < aiDoses
		if aiMode == 1
			if p.HasSpell(s)
				p.RemoveSpell(s)
			endif
			p.RestoreValue(av, 10000.0)
		endif
		float before = p.GetValue(av)
		p.AddItem(item, 1, true)
		p.EquipItem(item, false, true)
		Utility.Wait(1.0)
		int held = p.HasSpell(s) as int
		Put(asLog, asTag + " dose " + i + " " + held + " " + before + " " + p.GetValue(av) + " " + p.GetItemCount(item) + " " + Utility.GetCurrentRealTime())
		if held == 1
			helds += 1
			if aiMode == 2
				p.RemoveSpell(s)
			endif
		endif
		Utility.Wait(0.5)
		i += 1
	endwhile
	Put(asLog, asTag + " doseend " + aiDoses + " " + helds + " " + Utility.GetCurrentRealTime())
EndFunction

; EF1 design 2 (docs/ef1.md, part B). Changes the game: doses of the ingestible aiItemId of asPlugin consumed by the
; player (AddItem 1 silent, EquipItem silent), each read one second later; the cure aiCureId (an ingestible of
; asPlugin, 0: none) consumed the same way where the mode says. aiPlan = MODE + 10 * N + 100000 * ODDS +
; 10000000 * COUNT, ODDS and COUNT the instance's actor value slots of the odds and of the addiction count.
;   MODE 1 (fresh): N doses, the cure before each; if the odds after the cure differ from the first cure's, ModValue
;     sets them back (written).
;   MODE 2 (plain): N doses, nothing cured, nothing removed.
;   MODE 3 (cycles): N cycles, each the cure, then doses until one is seen (below) or 12 doses.
; A dose is seen when HasSpell of aiSpellId, HasMagicEffect of aiMgefId (a magic effect of asPlugin, 0: none) or the
; count's rise reads it. Lines: `cure C ODDS_BEFORE ODDS_AFTER ODDS_SET HS HM COUNT T` after each cure (C the cycle
; or the dose), `dose C I HS HM COUNT_BEFORE COUNT_AFTER ODDS_BEFORE ODDS_AFTER T` per dose (HS, HM 0 or 1, HM -1
; without a magic effect), `doseend N SEEN T`.
Function EfDose(string asLog, string asTag, string asPlugin, int aiItemId, int aiCureId, int aiSpellId, int aiMgefId, int aiPlan) global
	osp_hits h = Hits()
	Actor p = Game.GetPlayer()
	Form item = Game.GetFormFromFile(aiItemId, asPlugin)
	Form cure = None
	if aiCureId > 0
		cure = Game.GetFormFromFile(aiCureId, asPlugin)
	endif
	Spell s = Game.GetFormFromFile(aiSpellId, asPlugin) as Spell
	MagicEffect m = None
	if aiMgefId > 0
		m = Game.GetFormFromFile(aiMgefId, asPlugin) as MagicEffect
	endif
	int mode = aiPlan % 10
	int n = (aiPlan / 10) % 10000
	ActorValue odds = None
	ActorValue count = None
	if h
		odds = h.Av((aiPlan / 100000) % 100)
		count = h.Av((aiPlan / 10000000) % 100)
	endif
	if !(item && s && odds && count) || (aiCureId > 0 && !cure) || (aiMgefId > 0 && !m) || mode < 1 || mode > 3
		Put(asLog, asTag + " dose none")
		return
	endif
	float first = 0.0
	bool haveFirst = false
	int seen = 0
	int c = 0
	while c < n
		if (mode == 1 || mode == 3) && cure
			float o0 = p.GetValue(odds)
			p.AddItem(cure, 1, true)
			p.EquipItem(cure, false, true)
			Utility.Wait(0.5)
			float o1 = p.GetValue(odds)
			if !haveFirst
				first = o1
				haveFirst = true
			elseif mode == 1 && (o1 - first > 0.001 || first - o1 > 0.001)
				p.ModValue(odds, first - o1)
			endif
			int hm0 = -1
			if m
				hm0 = p.HasMagicEffect(m) as int
			endif
			Put(asLog, asTag + " cure " + c + " " + o0 + " " + o1 + " " + p.GetValue(odds) + " " + (p.HasSpell(s) as int) + " " + hm0 + " " + p.GetValue(count) + " " + Utility.GetCurrentRealTime())
		endif
		int i = 0
		int last = 1
		if mode == 3
			last = 12
		endif
		bool stop = false
		while i < last && !stop
			float c0 = p.GetValue(count)
			float b = p.GetValue(odds)
			p.AddItem(item, 1, true)
			p.EquipItem(item, false, true)
			Utility.Wait(1.0)
			int hs = p.HasSpell(s) as int
			int hm = -1
			if m
				hm = p.HasMagicEffect(m) as int
			endif
			float c1 = p.GetValue(count)
			Put(asLog, asTag + " dose " + c + " " + i + " " + hs + " " + hm + " " + c0 + " " + c1 + " " + b + " " + p.GetValue(odds) + " " + Utility.GetCurrentRealTime())
			if hs == 1 || hm == 1 || c1 > c0 + 0.5
				seen += 1
				if mode == 3
					stop = true
				endif
			endif
			Utility.Wait(0.3)
			i += 1
		endwhile
		c += 1
	endwhile
	Put(asLog, asTag + " doseend " + n + " " + seen + " " + Utility.GetCurrentRealTime())
EndFunction

; ---------------------------------------------------------------------------------------------- the test profile
; The test profile (docs/test-profile.md, docs/tp.md): reads and drives of OUR test plugin's records only (the
; harness passes the test plugin's file name; the plugin holds our own globals, quests, references and an activator).
; It adds Quest.SetStage and Reset, ObjectReference.Activate and casts to Activator and Cell; the session is never
; saved. Changes the game: StageSet, QuestRound, QuestReset, QuestStop, ActivateRef.

; The kind of the form aiId of asPlugin, by the casts that hold: `formkind ID KIND` with KIND one of quest, global,
; keyword, activator, cell, reference, form (none of those), or `formkind ID none` (no form).
Function FormKind(string asLog, string asTag, string asPlugin, int aiId) global
	Form f = Game.GetFormFromFile(aiId, asPlugin)
	string kind = "none"
	if f
		kind = "form"
		if f as Quest
			kind = "quest"
		elseif f as GlobalVariable
			kind = "global"
		elseif f as Keyword
			kind = "keyword"
		elseif f as Activator
			kind = "activator"
		elseif f as Cell
			kind = "cell"
		elseif f as ObjectReference
			kind = "reference"
		endif
	endif
	Put(asLog, asTag + " formkind " + aiId + " " + kind)
EndFunction

; Sets stage aiStage of the quest: `stageset BEFORE DONE_BEFORE RUNNING_BEFORE RESULT AFTER DONE_AFTER RUNNING_AFTER T`
; (stage, the stage's done flag and the running flag before and after the call; RESULT is SetStage's; T the real time
; after it), or `stageset none`. The quest's fragments write their own lines (papyrus/test/) while it runs.
Function StageSet(string asLog, string asTag, string asPlugin, int aiId, int aiStage) global
	Quest q = QuestOf(asPlugin, aiId)
	if !q
		Put(asLog, asTag + " stageset none")
		return
	endif
	string before = q.GetStage() + " " + (q.GetStageDone(aiStage) as int) + " " + (q.IsRunning() as int)
	Put(asLog, asTag + " stagecall " + aiStage)
	bool set = q.SetStage(aiStage)
	Put(asLog, asTag + " stageset " + before + " " + (set as int) + " " + q.GetStage() + " " + (q.GetStageDone(aiStage) as int) + " " + (q.IsRunning() as int) + " " + Utility.GetCurrentRealTime())
EndFunction

; One round of a stage on a fresh quest: Reset, Start when the quest is not running then, aiCount globals of asPlugin
; from aiFirstGlobal on set to the decimal digits of aiDigits (the first global the highest digit), then
; SetStage(aiStage). Lines:
;     round STAGE_BEFORE DONE_BEFORE STAGE_RESET DONE_RESET RUNNING_RESET STARTED G1 G2 G3
;         (STARTED: Start's result, -1 when the quest ran after Reset; the globals as set, `-` past aiCount)
;     stageset ... (as StageSet)
; A round whose DONE_RESET is 1 did not start from a fresh quest (docs/tp1-protocol.md voids it).
Function QuestRound(string asLog, string asTag, string asPlugin, int aiId, int aiStage, int aiFirstGlobal, int aiCount, int aiDigits) global
	Quest q = QuestOf(asPlugin, aiId)
	if !q
		Put(asLog, asTag + " round none")
		return
	endif
	string before = q.GetStage() + " " + (q.GetStageDone(aiStage) as int)
	q.Reset()
	string reset = q.GetStage() + " " + (q.GetStageDone(aiStage) as int) + " " + (q.IsRunning() as int)
	int started = -1
	if !q.IsRunning()
		started = q.Start() as int
	endif
	reset += " " + started
	string values = ""
	int i = 0
	while i < 3
		if i < aiCount
			int power = 1
			int k = aiCount - 1 - i
			while k > 0
				power = power * 10
				k -= 1
			endwhile
			int digit = (aiDigits / power) % 10
			GlobalVariable g = Game.GetFormFromFile(aiFirstGlobal + i, asPlugin) as GlobalVariable
			if g
				g.SetValue(digit as float)
				values += " " + g.GetValue()
			else
				values += " none"
			endif
		else
			values += " -"
		endif
		i += 1
	endwhile
	Put(asLog, asTag + " round " + before + " " + reset + values)
	StageSet(asLog, asTag, asPlugin, aiId, aiStage)
EndFunction

; Reset, then with aiStart 1 Start when the quest is not running: `questreset STAGE_BEFORE RUNNING_BEFORE STAGE_AFTER
; RUNNING_AFTER STARTED` (STARTED: Start's result, -1 when not asked or the quest ran), or `questreset none`.
Function QuestReset(string asLog, string asTag, string asPlugin, int aiId, int aiStart) global
	Quest q = QuestOf(asPlugin, aiId)
	if !q
		Put(asLog, asTag + " questreset none")
		return
	endif
	string before = q.GetStage() + " " + (q.IsRunning() as int)
	q.Reset()
	string after = q.GetStage() + " " + (q.IsRunning() as int)
	int started = -1
	if aiStart != 0 && !q.IsRunning()
		started = q.Start() as int
	endif
	Put(asLog, asTag + " questreset " + before + " " + after + " " + started)
EndFunction

; Stop alone: `queststop RUNNING_BEFORE RUNNING_AFTER STAGE_AFTER`, or `queststop none`.
Function QuestStop(string asLog, string asTag, string asPlugin, int aiId) global
	Quest q = QuestOf(asPlugin, aiId)
	if !q
		Put(asLog, asTag + " queststop none")
		return
	endif
	int running = q.IsRunning() as int
	q.Stop()
	Put(asLog, asTag + " queststop " + running + " " + (q.IsRunning() as int) + " " + q.GetStage())
EndFunction

; The player activates the reference aiId of asPlugin: `activate RESULT T`, or `activate none`. The reference's own
; script and an alias's write their lines when the event runs.
Function ActivateRef(string asLog, string asTag, string asPlugin, int aiId) global
	ObjectReference r = Game.GetFormFromFile(aiId, asPlugin) as ObjectReference
	if !r
		Put(asLog, asTag + " activate none")
		return
	endif
	bool done = r.Activate(Game.GetPlayer(), false)
	Put(asLog, asTag + " activate " + (done as int) + " " + Utility.GetCurrentRealTime())
EndFunction

; TP2 (docs/tp2-protocol.md). One objective of a quest of ours: aiAction 1 SetObjectiveDisplayed, 2
; SetObjectiveCompleted, 3 SetObjectiveFailed, each with aiValue (0 or 1; display without force), 0 none; then
; `objective INDEX DISPLAYED COMPLETED FAILED` after it, or `objective none`. Changes the game (actions 1 to 3).
Function Objective(string asLog, string asTag, string asPlugin, int aiId, int aiIndex, int aiAction, int aiValue) global
	Quest q = Game.GetFormFromFile(aiId, asPlugin) as Quest
	if !q
		Put(asLog, asTag + " objective none")
		return
	endif
	bool v = aiValue != 0
	if aiAction == 1
		q.SetObjectiveDisplayed(aiIndex, v, false)
	elseif aiAction == 2
		q.SetObjectiveCompleted(aiIndex, v)
	elseif aiAction == 3
		q.SetObjectiveFailed(aiIndex, v)
	endif
	Put(asLog, asTag + " objective " + aiIndex + " " + (q.IsObjectiveDisplayed(aiIndex) as int) + " " + (q.IsObjectiveCompleted(aiIndex) as int) + " " + (q.IsObjectiveFailed(aiIndex) as int))
EndFunction

; TP2: sets how many of the item aiItemId of asItemPlugin the reference aiRefId of asRefPlugin holds to aiTarget
; (AddItem or RemoveItem of the difference, silent, nothing transferred): `setcount BEFORE AFTER`, or `setcount none`.
; The harness allows it only on the holder and item the quest lab's own condition names. Changes the game.
Function SetCount(string asLog, string asTag, string asRefPlugin, int aiRefId, string asItemPlugin, int aiItemId, int aiTarget) global
	ObjectReference r = Game.GetFormFromFile(aiRefId, asRefPlugin) as ObjectReference
	Form f = Game.GetFormFromFile(aiItemId, asItemPlugin)
	if !(r && f) || aiTarget < 0
		Put(asLog, asTag + " setcount none")
		return
	endif
	int before = r.GetItemCount(f)
	if aiTarget > before
		r.AddItem(f, aiTarget - before, true)
	elseif aiTarget < before
		r.RemoveItem(f, before - aiTarget, true, None)
	endif
	Put(asLog, asTag + " setcount " + before + " " + r.GetItemCount(f))
EndFunction

; The walk gym (docs/tp5-protocol.md). The player's position now, its height after 0.25, 0.5, 1, 1.5, 2, 3 and 4 s of
; game time (Utility.Wait counts no menu time, so the reads after the first start when the console closes), and its
; x and y at the end, with the real seconds the whole read took: `settle X0 Y0 Z0 Z1 .. Z7 X Y SECONDS`.
Function Settle(string asLog, string asTag) global
	Actor p = Game.GetPlayer()
	float began = Utility.GetCurrentRealTime()
	string s = asTag + " settle " + p.GetPositionX() + " " + p.GetPositionY() + " " + p.GetPositionZ()
	int i = 0
	while i < 7
		if i < 2
			Utility.Wait(0.25)
		elseif i < 5
			Utility.Wait(0.5)
		else
			Utility.Wait(1.0)
		endif
		s = s + " " + p.GetPositionZ()
		i += 1
	endwhile
	Put(asLog, s + " " + p.GetPositionX() + " " + p.GetPositionY() + " " + (Utility.GetCurrentRealTime() - began))
EndFunction

; The walk gym: disables (aiEnable 0) or enables (1) the reference aiId of asPlugin, without fading:
; `toggle BEFORE AFTER` (IsDisabled before and after), or `toggle none`. The harness allows it on our references
; only. Changes the game.
Function Toggle(string asLog, string asTag, string asPlugin, int aiId, int aiEnable) global
	ObjectReference r = Game.GetFormFromFile(aiId, asPlugin) as ObjectReference
	if !r
		Put(asLog, asTag + " toggle none")
		return
	endif
	int before = r.IsDisabled() as int
	if aiEnable != 0
		r.Enable(false)
	else
		r.Disable(false)
	endif
	Put(asLog, asTag + " toggle " + before + " " + (r.IsDisabled() as int))
EndFunction

; ---------------------------------------------------------------------------------------------- reads, revision 2
; Probe revision 2 (docs/probe-reads.md): four reads, nothing that changes the game. A reference is named as in RefOf
; (`player` as the plugin name is the player) or, for Combat, `slot` as the plugin name and the slot of our second
; script (DM1's osp_hits, attached to the player; `combat none` without it). The Papyrus natives they call are not the
; condition functions of the same meaning, called by index: docs/probe-reads.md says what each read can and cannot judge.

; A reference's parent cell's form ID (0: none).
int Function CellIdOf(ObjectReference r) global
	Cell c = r.GetParentCell()
	if c
		return c.GetFormID()
	endif
	return 0
EndFunction

; The distance from the first reference to the second (ObjectReference.GetDistance): `distance D CELL_A CELL_B` (each
; reference's parent cell's form ID, 0: none), or `distance none` when one is missing.
Function Distance(string asLog, string asTag, string asPluginA, int aiIdA, string asPluginB, int aiIdB) global
	ObjectReference a = RefOf(asPluginA, aiIdA)
	ObjectReference b = RefOf(asPluginB, aiIdB)
	if !(a && b)
		Put(asLog, asTag + " distance none")
		return
	endif
	Put(asLog, asTag + " distance " + a.GetDistance(b) + " " + CellIdOf(a) + " " + CellIdOf(b))
EndFunction

; An actor's combat state: `combat ID INCOMBAT STATE TARGETID DEAD` (its form ID; IsInCombat; GetCombatState, 0 not
; in combat, 1 in combat, 2 searching; GetCombatTarget's form ID, 0: none, 20 the player; IsDead), or `combat none`.
Function Combat(string asLog, string asTag, string asRefPlugin, int aiRefId) global
	Actor a = None
	if asRefPlugin == "slot"
		osp_hits h = Hits()
		if h
			a = h.Slot(aiRefId)
		endif
	else
		a = RefOf(asRefPlugin, aiRefId) as Actor
	endif
	if !a
		Put(asLog, asTag + " combat none")
		return
	endif
	Actor t = a.GetCombatTarget()
	int targetId = 0
	if t
		targetId = t.GetFormID()
	endif
	Put(asLog, asTag + " combat " + a.GetFormID() + " " + (a.IsInCombat() as int) + " " + a.GetCombatState() + " " + targetId + " " + (a.IsDead() as int))
EndFunction

; A Var as `TYPE VALUE`: the base types by the type check operator `is` (strict for base types; public wiki pages
; Operator_Reference and Cast_Reference): `bool 0|1`, `int N`, `float X`, `string TEXT` (the rest of the line, possibly
; empty or with spaces); then by casts (a cast of a non-object Var to an object gives None, Cast_Reference): `form
; FORMID`, `object TEXT` (a script object that is not a form, e.g. an alias, as the engine prints it); `none` when the
; Var holds None (or the property could not be read); `other TEXT` for anything else (a struct).
string Function VarText(Var v) global
	if v is bool
		return "bool " + ((v as bool) as int)
	elseif v is int
		return "int " + (v as int)
	elseif v is float
		return "float " + (v as float)
	elseif v is string
		return "string " + (v as string)
	endif
	Form f = v as Form
	if f
		return "form " + f.GetFormID()
	endif
	ScriptObject o = v as ScriptObject
	if o
		return "object " + (o as string)
	endif
	if !(v as bool)
		return "none"
	endif
	return "other " + (v as string)
EndFunction

; A property of a script attached to a quest, by name (ScriptObject.CastAs, then GetPropertyValue): the script's name
; is asSpace1:asSpace2:asScript, a namespace part `-` being left out (the console's closed pattern takes no colon).
; `qprop RUNNING STAGE 1 TYPE VALUE` (QuestText; VarText), `qprop RUNNING STAGE 0` when no script of that name is
; attached to the quest (CastAs gave None), `qprop none` without the quest. GetPropertyValue reads a property: an auto
; property's value is its backing variable; a variable that is not a property cannot be named here.
Function QuestProperty(string asLog, string asTag, string asPlugin, int aiQuestId, string asSpace1, string asSpace2, string asScript, string asProperty) global
	Quest q = QuestOf(asPlugin, aiQuestId)
	if !q
		Put(asLog, asTag + " qprop none")
		return
	endif
	string name = asScript
	if asSpace2 != "-"
		name = asSpace2 + ":" + name
	endif
	if asSpace1 != "-"
		name = asSpace1 + ":" + name
	endif
	string head = asTag + " qprop " + QuestText(q)
	ScriptObject s = q.CastAs(name)
	if !s
		Put(asLog, head + " 0")
		return
	endif
	Put(asLog, head + " 1 " + VarText(s.GetPropertyValue(asProperty)))
EndFunction

; A quest's three Papyrus quest reads at one instant: `queststate RUNNING STAGE STAGEDONE` (IsRunning, GetStage,
; GetStageDone of aiStage), or `queststate none`. These are Papyrus natives, not the condition functions 56, 58 and 59.
Function QuestState(string asLog, string asTag, string asPlugin, int aiId, int aiStage) global
	Quest q = QuestOf(asPlugin, aiId)
	if q
		Put(asLog, asTag + " queststate " + (q.IsRunning() as int) + " " + q.GetStage() + " " + (q.GetStageDone(aiStage) as int))
	else
		Put(asLog, asTag + " queststate none")
	endif
EndFunction

; ---------------------------------------------------------------------------------------------- reads, revision 3
; Probe revision 3 (docs/probe-reads.md): four reads that change nothing (HasEffect, LockState, Angle, ScriptState), one
; registration that changes nothing (LockWatch, through our second script) and two calls that change the game
; (LockSet, MoveRef), each for rules the earlier revisions could not reach. A reference is named as in RefOf
; (`player` as the plugin name is the player).

; A reference's rotation and scale: `ID CELL X Y Z AX AY AZ SCALE` (form ID, parent cell's form ID, position, GetAngleX/Y/Z
; in degrees as the engine prints them, GetScale).
string Function PoseText(ObjectReference r) global
	return "" + r.GetFormID() + " " + CellIdOf(r) + " " + r.GetPositionX() + " " + r.GetPositionY() + " " + r.GetPositionZ() + " " + r.GetAngleX() + " " + r.GetAngleY() + " " + r.GetAngleZ() + " " + r.GetScale()
EndFunction

; Whether an actor has a magic effect active (Actor.HasMagicEffect): `haseffect ID HAS DEAD LOADED` (the actor's form
; ID; HasMagicEffect, IsDead and Is3DLoaded, each 0 or 1), or `haseffect none` when the reference is not an actor or the
; form is not a magic effect.
Function HasEffect(string asLog, string asTag, string asRefPlugin, int aiRefId, string asMgefPlugin, int aiMgefId) global
	Actor a = RefOf(asRefPlugin, aiRefId) as Actor
	MagicEffect e = Game.GetFormFromFile(aiMgefId, asMgefPlugin) as MagicEffect
	if !(a && e)
		Put(asLog, asTag + " haseffect none")
		return
	endif
	Put(asLog, asTag + " haseffect " + a.GetFormID() + " " + (a.HasMagicEffect(e) as int) + " " + (a.IsDead() as int) + " " + (a.Is3DLoaded() as int))
EndFunction

; A reference's lock and open state: `lockstate ID LOCKED LEVEL OPEN LOADED` (form ID; IsLocked 0 or 1; GetLockLevel;
; GetOpenState as the engine numbers it; Is3DLoaded), or `lockstate none`.
string Function LockText(ObjectReference r) global
	return "" + r.GetFormID() + " " + (r.IsLocked() as int) + " " + r.GetLockLevel() + " " + r.GetOpenState() + " " + (r.Is3DLoaded() as int)
EndFunction

Function LockState(string asLog, string asTag, string asPlugin, int aiId) global
	ObjectReference r = RefOf(asPlugin, aiId)
	if !r
		Put(asLog, asTag + " lockstate none")
		return
	endif
	Put(asLog, asTag + " lockstate " + LockText(r))
EndFunction

; A reference's pose: `angle PoseText`, or `angle none`.
Function Angle(string asLog, string asTag, string asPlugin, int aiId) global
	ObjectReference r = RefOf(asPlugin, aiId)
	if !r
		Put(asLog, asTag + " angle none")
		return
	endif
	Put(asLog, asTag + " angle " + PoseText(r))
EndFunction

; The state of a script attached to a form, or to one alias of a quest (ScriptObject.CastAs, then GetState): the form
; aiFormId of asPlugin when aiAliasId is negative, else the quest's alias aiAliasId; the script's name as in
; QuestProperty. `sstate 1 STATE` (the state's name, empty when the instance is in the empty state), `sstate 0` when no
; script of that name is attached, `sstate none` without the form or the alias.
Function ScriptState(string asLog, string asTag, string asPlugin, int aiFormId, int aiAliasId, string asSpace1, string asSpace2, string asScript) global
	ScriptObject holder = Game.GetFormFromFile(aiFormId, asPlugin)
	if holder && aiAliasId >= 0
		Quest q = holder as Quest
		holder = None
		if q
			holder = q.GetAlias(aiAliasId)
		endif
	endif
	if !holder
		Put(asLog, asTag + " sstate none")
		return
	endif
	string name = asScript
	if asSpace2 != "-"
		name = asSpace2 + ":" + name
	endif
	if asSpace1 != "-"
		name = asSpace1 + ":" + name
	endif
	ScriptObject s = holder.CastAs(name)
	if !s
		Put(asLog, asTag + " sstate 0")
		return
	endif
	Put(asLog, asTag + " sstate 1 " + s.GetState())
EndFunction

; Registers our second script (attached to the player and armed, as in DM1) for the reference's lock state changes:
; `lockwatch LockText 1` (registered) or `... 0`, `lockwatch none` without the reference or the armed instance. Each
; change the game then sends is written by that script as `ev lock SEQ T REFID LOCKED LEVEL`. Changes nothing.
Function LockWatch(string asLog, string asTag, string asPlugin, int aiId) global
	ObjectReference r = RefOf(asPlugin, aiId)
	osp_hits h = Hits()
	if !(r && h && h.Armed())
		Put(asLog, asTag + " lockwatch none")
		return
	endif
	Put(asLog, asTag + " lockwatch " + LockText(r) + " " + (h.WatchLock(r) as int))
EndFunction

; Locks (aiLock 1) or unlocks (0) a reference by script, not as its owner (ObjectReference.Lock(lock, false)):
; `lockset LockText LockText` (before, then right after), or `lockset none`. The player is refused. Changes the game.
Function LockSet(string asLog, string asTag, string asPlugin, int aiId, int aiLock) global
	ObjectReference r = RefOf(asPlugin, aiId)
	if !r || r == Game.GetPlayer()
		Put(asLog, asTag + " lockset none")
		return
	endif
	string before = LockText(r)
	r.Lock(aiLock != 0, false)
	Put(asLog, asTag + " lockset " + before + " " + LockText(r))
EndFunction

; Moves a reference onto another (ObjectReference.MoveTo, no offset, abMatchRotation aiMatch != 0), then reads its pose
; at once and again after one second of game time running: `moveref PoseText PoseText PoseText MATCH` (before, right
; after, one second later; the target's pose is read by Angle), or `moveref none`. The player is refused as the
; reference moved. Changes the game.
Function MoveRef(string asLog, string asTag, string asPlugin, int aiId, string asTargetPlugin, int aiTargetId, int aiMatch) global
	ObjectReference r = RefOf(asPlugin, aiId)
	ObjectReference t = RefOf(asTargetPlugin, aiTargetId)
	if !(r && t) || r == Game.GetPlayer()
		Put(asLog, asTag + " moveref none")
		return
	endif
	string before = PoseText(r)
	r.MoveTo(t, 0.0, 0.0, 0.0, aiMatch != 0)
	string after = PoseText(r)
	Utility.Wait(1.0)
	Put(asLog, asTag + " moveref " + before + " " + after + " " + PoseText(r) + " " + ((aiMatch != 0) as int))
EndFunction

; Probe revision 4 (docs/probe-reads.md): three reads that change nothing (Activation, Furniture, SitState) and two calls that
; change the game, each in one named way (ActivationSet, KeywordRemove).

; Whether a reference's activation is blocked: `activation ID BLOCKED LOADED` (form ID; IsActivationBlocked 0 or 1;
; Is3DLoaded), or `activation none`.
string Function ActivationText(ObjectReference r) global
	return "" + r.GetFormID() + " " + (r.IsActivationBlocked() as int) + " " + (r.Is3DLoaded() as int)
EndFunction

Function Activation(string asLog, string asTag, string asPlugin, int aiId) global
	ObjectReference r = RefOf(asPlugin, aiId)
	if !r
		Put(asLog, asTag + " activation none")
		return
	endif
	Put(asLog, asTag + " activation " + ActivationText(r))
EndFunction

; Blocks (aiBlock 1) or unblocks (0) a reference's activation by script, its activate text left shown
; (ObjectReference.BlockActivation(block, false)): `activationset ActivationText ActivationText` (before, then right
; after), or `activationset none`. The player is refused. Changes the game.
Function ActivationSet(string asLog, string asTag, string asPlugin, int aiId, int aiBlock) global
	ObjectReference r = RefOf(asPlugin, aiId)
	if !r || r == Game.GetPlayer()
		Put(asLog, asTag + " activationset none")
		return
	endif
	string before = ActivationText(r)
	r.BlockActivation(aiBlock != 0, false)
	Put(asLog, asTag + " activationset " + before + " " + ActivationText(r))
EndFunction

; Whether a furniture reference is in use: `furniture ID INUSE INUSE_UNRESERVED LOADED` (form ID; IsFurnitureInUse with
; reservations counted, then ignored, each 0 or 1; Is3DLoaded), or `furniture none`.
Function Furniture(string asLog, string asTag, string asPlugin, int aiId) global
	ObjectReference r = RefOf(asPlugin, aiId)
	if !r
		Put(asLog, asTag + " furniture none")
		return
	endif
	Put(asLog, asTag + " furniture " + r.GetFormID() + " " + (r.IsFurnitureInUse(false) as int) + " " + (r.IsFurnitureInUse(true) as int) + " " + (r.Is3DLoaded() as int))
EndFunction

; An actor's sit state and the furniture it uses: `sitstate ID STATE FURNITURE` (form ID; GetSitState as the engine
; numbers it; the form ID of GetFurnitureReference, 0 without one), or `sitstate none` (not an actor).
Function SitState(string asLog, string asTag, string asRefPlugin, int aiRefId) global
	Actor a = RefOf(asRefPlugin, aiRefId) as Actor
	if !a
		Put(asLog, asTag + " sitstate none")
		return
	endif
	ObjectReference f = a.GetFurnitureReference()
	int fid = 0
	if f
		fid = f.GetFormID()
	endif
	Put(asLog, asTag + " sitstate " + a.GetFormID() + " " + a.GetSitState() + " " + fid)
EndFunction

; Removes a keyword from a reference at run time (ObjectReference.RemoveKeyword) and reads it back:
; `kwremove ID BEFORE AFTER BASE` (form ID; the reference's HasKeyword before and right after; its base's HasKeyword
; after, Form.HasKeyword; each 0 or 1), or `kwremove none` (no reference, no keyword, or the player). Changes the game.
Function KeywordRemove(string asLog, string asTag, string asRefPlugin, int aiRefId, string asKwPlugin, int aiKwId) global
	ObjectReference r = RefOf(asRefPlugin, aiRefId)
	Keyword k = Game.GetFormFromFile(aiKwId, asKwPlugin) as Keyword
	if !(r && k) || r == Game.GetPlayer()
		Put(asLog, asTag + " kwremove none")
		return
	endif
	int before = r.HasKeyword(k) as int
	r.RemoveKeyword(k)
	Put(asLog, asTag + " kwremove " + r.GetFormID() + " " + before + " " + (r.HasKeyword(k) as int) + " " + ((r.GetBaseObject() as Form).HasKeyword(k) as int))
EndFunction
