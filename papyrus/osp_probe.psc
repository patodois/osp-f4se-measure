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
; Utility.GetCurrentGameTime (and a cast to Ammo).
;
; Reads and changes. The JUMP read-outs call only reads. AV1 also calls the four functions marked
; "changes the game" below: they change actor values, the player's XP or place a disabled actor, in a
; session that is never saved. IT1 adds reads of inventories and the changes marked below (items added,
; removed, dropped and equipped; containers placed and deleted), in a session that is never saved. C1 adds the
; condition reads of Ask and the changes marked there (a faction rank set, an actor killed, a global set), in a
; session that is never saved. AL1 adds reads of quest aliases and two changes (a quest started, or stopped and
; started again; leveled-list draws into a placed container), in a session that is never saved.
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
