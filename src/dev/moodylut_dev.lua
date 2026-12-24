-- MoodyLUT dev build: appended to moodylut.lua by tools/build_mod.py --dev, never released.
-- More looks to compare (MoodyLUT_LOOKS), shadow steps with and without "lights kept", and keys from outside the game:
-- tools/looks.ahk (F6, F7, Page Up / Down, End) writes <game>\moodylut_in.lua = return { "<id>", "<command>" }, read
-- once a second. Command: mld next | prev | ab | deeper | lighter | lights | off | status | <number or name> | path <chart>
do
	local M = MoodyLUT
	local IN_FILE = "moodylut_in.lua"
	local POLL_MS = 1000
	local PLAIN = { 0, 0.10, 0.20, 0.30, 0.40, 0.45, 0.50, 0.55, 0.60 }      -- steps of DEPTHS without "lights kept"
	M.looks = MoodyLUT_LOOKS or {}
	M.look = M.look or 0        -- 0 = the base look
	M.last = M.last or 1        -- look "ab" compares with; 1 = vanilla
	if M.lights == nil then M.lights = true end

	local function name(i) return i == 0 and M.base or M.looks[i] and M.looks[i][1] or "?" end
	function M.Look() return name(M.look) end

	local curve = M.Curve
	function M.Curve(i)
		if M.lights then return curve(i) end
		return M.shadow0 + PLAIN[i], M.start0, M.contrast0
	end

	function M.ShadowText()
		return M.DEPTHS[M.depth][1] .. (M.depth == M.VANILLA_DEPTH and " vanilla" or M.lights and " lights kept" or " plain")
	end

	function M.SetLook(i)
		if i ~= 0 and not M.looks[i] then return M.log("no look %s", tostring(i)) end
		M.look, M.on = i, true
		if i ~= 0 then M.last = i end
		-- a candidate SDR look (name with "_sdr") becomes the chart shown on SDR output; 0 gives the base's SDR look back
		M.sdrDefault = M.sdrDefault or M.sdrLook
		M.sdrLook = name(i):find("_sdr", 1, true) and name(i) or M.sdrDefault
		M.Apply()
		M.say(i .. " " .. name(i))
	end

	function M.SetDepth(i)
		M.depth, M.on = i, true
		M.Apply()
		M.say(M.ShadowText())
	end

	function M.Command(line)
		local s = tostring(line or ""):gsub('"', ""):gsub("^%s+", ""):gsub("%s+$", "")
		local n = #M.looks
		if s == "next" then return M.SetLook((M.look + 1) % (n + 1)) end
		if s == "prev" then return M.SetLook((M.look - 1) % (n + 1)) end
		if s == "ab" then return M.SetLook(M.look == 0 and M.last or 0) end
		if s == "deeper" then return M.SetDepth(math.min(M.depth + 1, #M.DEPTHS)) end
		if s == "lighter" then return M.SetDepth(math.max(M.depth - 1, 1)) end
		if s == "lights" then
			M.lights = not M.lights
			return M.SetDepth(M.depth == M.VANILLA_DEPTH and M.BASE_DEPTH or M.depth)
		end
		if s == "off" then return M.Off() end
		if s == "" or s == "status" then
			M.Status()
			for i, l in ipairs(M.looks) do M.log("  %d %s: %s", i, l[1], l[2]) end
			return
		end
		local raw = s:match("^path%s+(.+)$")
		if raw then
			M.SetChart(raw)
			return M.log("chart %s", raw)
		end
		if tonumber(s) then return M.SetLook(tonumber(s)) end
		for i, l in ipairs(M.looks) do if l[1] == s then return M.SetLook(i) end end
		if s == M.base then return M.SetLook(0) end
		M.log("unknown: %s", s)
	end

	-- the request or nil; a missing or half-written file is simply no request
	local function inbox()
		local ok, t = pcall(dofile, IN_FILE)
		if ok and type(t) == "table" and t[1] then return tostring(t[1]), t[2] end
	end

	function M.PollKeys()
		local id, cmd = inbox()
		if id and id ~= M.lastId then
			M.lastId = id
			local ok, err = pcall(M.Command, cmd)
			if not ok then M.log("error: %s", tostring(err)) end
		end
		M.ArmKeys()
	end

	function M.ArmKeys()
		local gen = {}
		M.keyGen = gen          -- never kill the old timer: after a load its id belongs to another mod
		Script.SetTimer(POLL_MS, function() if M.keyGen == gen then M.PollKeys() end end)
	end

	local started = M.OnGameplayStarted
	function M:OnGameplayStarted()
		M.ArmKeys()
		started(M)
	end

	M.lastId = inbox()
	System.AddCCommand("mld", "MoodyLUT.Command('%line')", "MoodyLUT dev: next | prev | ab | deeper | lighter | lights | off | status | <look>")
	M.log("dev build: mld, %d looks to compare", #M.looks)
end
