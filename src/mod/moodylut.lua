-- MoodyLUT: calm, realistic colours and deep nights for Kingdom Come: Deliverance II on OLED displays with HDR.
-- https://github.com/BaCheetah/MoodyLUT
--
-- The colours are a 16^3 colour chart. The game uses the colour charts of the weather, and the pak holds them with the look
-- built in: after every load, fast travel or time skip the look is there by itself (and dreams keep their own chart).
-- The console command r_ColorGradingChartImage (a command, not a cvar: it cannot be read back) puts another chart over them
-- until the next load, fast travel or time skip. The script needs it only to switch the look off and on while playing.
-- The depth of the shadows is set on the game's HDR tone curve (r_HDRTonemapping*WH), relative to the values found when
-- the game starts. A higher ShadowWH alone would also darken the glow of fires, so the toe starts lower and the lights get 10 %.
--
-- Without HDR output (SDR) the shadow depth does not exist (the HDR tone curve is not used) and the HDR charts in the
-- pak would lift the shadows, so the script puts the look's SDR chart (same colours, no HDR repair) over them with every
-- poll. While the look is off (ml_off) it puts a copy of the game's own chart over them instead.
-- The shadow depth the player picks is kept in the save (game script global ml_depth = value x 100, 0 = not set).
-- Console: ml, ml_off, ml_on, ml_shadows. Log tag [MoodyLUT]. MoodyLUT_BASE is put in front by tools/build_mod.py.

MoodyLUT = MoodyLUT or {}
local M = MoodyLUT
local CHART = "r_ColorGradingChartImage"
local HDR = "r_HDROutput"
local SHADOW = "r_HDRTonemappingShadowWH"
local START = "r_HDRTonemappingLinearStartWH"
local CONTRAST = "r_HDRTonemappingContrastWH"
local POLL_MS = 5000
-- { name, step on ShadowWH (vanilla 1.1) }, from light to dark. Numbers: docs/FINDINGS.md section 22.
-- 1.20-1.40: lighter steps for brighter rooms and displays (the same lights-kept curve, modelled 2026-12-21)
M.DEPTHS = { { "1.10", 0 }, { "1.20", 0.15 }, { "1.30", 0.27 }, { "1.40", 0.39 }, { "1.50", 0.51 }, { "1.55", 0.57 },
	{ "1.60", 0.63 }, { "1.65", 0.68 }, { "1.70", 0.74 } }
M.VANILLA_DEPTH, M.BASE_DEPTH = 1, 6
local SAVE_DEPTH = "ml_depth"
local LIGHTS_START, LIGHTS_CONTRAST = 0.08 / 0.22, 1.1
M.base = MoodyLUT_BASE or "photo"
M.sdrLook = MoodyLUT_SDR or (M.base .. "_sdr")
M.depth = M.depth or M.BASE_DEPTH
if M.on == nil then M.on = true end

-- Every line also lands in the in-game console, which cuts long lines off: wrap at 80 columns.
local CONSOLE_COLS = 80
local TAG = "[MoodyLUT] "

local function emit(text)
	for raw in (tostring(text) .. "\n"):gmatch("(.-)\n") do
		local line = raw
		local indent = line:match("^ *"):sub(1, 8)
		local width = CONSOLE_COLS - #TAG
		while #line > width do
			local cut
			for i = width + 1, math.max(math.floor(width / 2), #indent + 3), -1 do
				if line:sub(i, i) == " " then cut = i; break end
			end
			cut = cut or width
			System.LogAlways(TAG .. (line:sub(1, cut):gsub(" +$", "")))
			line = indent .. "  " .. (line:sub(cut + 1):gsub("^ +", ""))
		end
		System.LogAlways(TAG .. line)
	end
end

local function log(fmt, ...)
	local ok, msg = pcall(string.format, fmt, ...)
	emit(ok and msg or tostring(fmt))
end
M.log = log

-- SendInfoText looks every word up as a text key: no-break spaces and a digit in front stop that.
function M.say(s, seconds)
	for _ = 1, 4 do pcall(Game.HideInfoText) end
	pcall(Game.SendInfoText, (s:gsub(" ", "\194\160")), false, nil, seconds or 2)
end

-- GetCVar returns nothing at all for an unknown name, which tostring() refuses: the local makes it nil
local function get(cvar)
	local _, v = pcall(System.GetCVar, cvar)
	return v
end

-- only for the log: not known yet what it says while HDR is off in Windows
local function hdrSupported()
	local _, v = pcall(function() return System.IsHDRSupported() end)
	return v
end

function M.Hdr() return (tonumber(get(HDR)) or 0) ~= 0 end

function M.SetChart(path)
	local ok, err = pcall(System.ExecuteCommand, CHART .. " " .. path)
	if not ok then log("%s: %s", CHART, tostring(err)) end
end

function M.ChartOf(look) return "Textures/colorcharts/ml_" .. look .. "_cch.dds" end

-- shadow, start, contrast of a depth step (the dev build replaces this)
function M.Curve(i)
	if i == M.VANILLA_DEPTH then return M.shadow0, M.start0, M.contrast0 end
	return M.shadow0 + M.DEPTHS[i][2], M.start0 * LIGHTS_START, M.contrast0 * LIGHTS_CONTRAST
end

function M.SetCurve(i)
	local shadow, start, contrast = M.Curve(i)
	pcall(System.SetCVar, SHADOW, shadow)
	pcall(System.SetCVar, START, start)
	pcall(System.SetCVar, CONTRAST, contrast)
end

function M.LogCurve()
	log("  shadow %s start %s contrast %s", tostring(get(SHADOW)), tostring(get(START)), tostring(get(CONTRAST)))
end

function M.ShadowText() return M.DEPTHS[M.depth][1] end

-- the depth in the save: the value, not the list index, so later lists still find it
function M.SaveDepth()
	pcall(function() Variables.SetGlobal(SAVE_DEPTH, math.floor(tonumber(M.DEPTHS[M.depth][1]) * 100 + 0.5)) end)
end

function M.LoadDepth()
	local ok, v = pcall(function() return Variables.GetGlobal(SAVE_DEPTH) end)
	v = ok and tonumber(v) or 0
	if v <= 0 then return false end
	for k, d in ipairs(M.DEPTHS) do
		if math.floor(tonumber(d[1]) * 100 + 0.5) == math.floor(v + 0.5) then M.depth = k; return true end
	end
	return false
end
function M.Look() return M.base end

-- Puts the look on or takes it off. loaded: right after loading a save, where the pak's charts already show the look
-- (a chart set here would cover the one of a dream).
function M.Apply(loaded)
	M.hdr = M.Hdr()
	M.active = M.on and M.hdr
	if M.active then
		if not loaded or M.Look() ~= M.base then M.SetChart(M.ChartOf(M.Look())) end
		M.SetCurve(M.depth)
		log("look %s", M.Look())
		log("shadows %s", M.ShadowText())
		M.LogCurve()
	elseif M.on then
		M.SetChart(M.ChartOf(M.sdrLook))
		M.SetCurve(M.VANILLA_DEPTH)
		log("look %s (SDR: colours only)", M.sdrLook)
		log("shadows vanilla: the depth needs HDR output")
	else
		M.SetChart(M.ChartOf("vanilla"))
		M.SetCurve(M.VANILLA_DEPTH)
		log("look off: ml_off")
		log("shadows vanilla")
	end
end

function M.Warn()
	log("SDR: the colours are on, the shadow depth needs HDR output")
	M.say("100 % colours on SDR: the shadow depth of MoodyLUT needs HDR", 6)
end

function M.On() M.on = true; M.Apply(); if not M.hdr then M.Warn() end end
function M.Off() M.on = false; M.Apply() end

-- step: lighter | deeper | <value of the list>
function M.Shadows(line)
	local s = tostring(line or ""):gsub('"', ""):gsub("%s+", "")
	local i
	if s == "lighter" then i = math.max(M.depth - 1, 1)
	elseif s == "deeper" then i = math.min(M.depth + 1, #M.DEPTHS)
	else for k, d in ipairs(M.DEPTHS) do if tonumber(s) and tonumber(s) == tonumber(d[1]) then i = k end end end
	if not i then
		local names = {}
		for k, d in ipairs(M.DEPTHS) do names[k] = d[1] end
		log("shadows %s", M.ShadowText())
		return log("usage: ml_shadows lighter | deeper | <value>\n  values: %s\n  1.10 = as in the game, %s = MoodyLUT",
			table.concat(names, " "), M.DEPTHS[M.BASE_DEPTH][1])
	end
	M.depth = i
	M.SaveDepth()
	if M.active then M.SetCurve(i) end
	log("shadows %s%s", M.ShadowText(), M.active and "" or (M.on and " (SDR: no effect, kept for HDR)" or " (while the look is off: no effect)"))
	if M.active then M.LogCurve() end
end

function M.Status()
	log("status: %s", M.active and "on" or M.on and "on, SDR: colours only" or "off (ml_off)")
	log("  colours %s, shadows %s", M.active and M.Look() or M.on and M.sdrLook or "vanilla", M.ShadowText())
	M.LogCurve()
	log("  HDR: setting %s, supported %s", tostring(get(HDR)), tostring(hdrSupported()))
	log("  ml_on | ml_off | ml_shadows")
end

function M.Poll()
	M.polls = (M.polls or 0) + 1
	local ok, err = pcall(function()
		if M.Hdr() ~= M.hdr then
			M.Apply()
			M.warned = nil
		end
		if M.on and not M.hdr and not M.warned then
			M.warned = true
			M.Warn()
		end
		-- every time: a fast travel or time skip brings the pak's charts back, and watching the clock misses the moment
		-- (it runs ahead of them while waiting). No measurable frame time.
		if not M.active then M.SetChart(M.ChartOf(M.on and M.sdrLook or "vanilla")) end
	end)
	if not ok and err ~= M.lastErr then
		M.lastErr = err
		log("error: %s", tostring(err))
	end
	M.Arm()
end

-- A timer belongs to one load (M.gen) and does nothing once that is over. It is never killed: timer ids start again at 1
-- on a load, so an old id can be the new timer of another mod.
local function later(ms, fn)
	local gen = M.gen
	Script.SetTimer(ms, function() if gen == M.gen then fn() end end)
end

function M.Arm() later(POLL_MS, M.Poll) end

-- timers die when a save is loaded, and the game takes the weather's charts again
function M:OnGameplayStarted()
	if not M.LoadDepth() then M.depth = M.BASE_DEPTH end
	M.gen, M.polls = (M.gen or 0) + 1, 0
	M.Arm()
	-- another mod may have killed the new poll by its number (two looks: the first one can be hit as well)
	for _, ms in ipairs({ 8000, 13000 }) do
		later(ms, function()
			if M.polls > 0 then return end
			log("timer lost, started again")
			M.gen = M.gen + 1
			M.Arm()
		end)
	end
	M.Apply(true)
end

M.shadow0 = M.shadow0 or tonumber(get(SHADOW)) or 1.1
M.start0 = M.start0 or tonumber(get(START)) or 0.22
M.contrast0 = M.contrast0 or tonumber(get(CONTRAST)) or 1
pcall(UIAction.RegisterEventSystemListener, M, "System", "OnGameplayStarted", "OnGameplayStarted")
System.AddCCommand("ml", "MoodyLUT.Status()", "MoodyLUT: what is on")
System.AddCCommand("ml_on", "MoodyLUT.On()", "MoodyLUT: switch the look on (SDR: colours only)")
System.AddCCommand("ml_off", "MoodyLUT.Off()", "MoodyLUT: show the vanilla picture")
System.AddCCommand("ml_shadows", "MoodyLUT.Shadows('%line')", "MoodyLUT: depth of the shadows: lighter | deeper | <value>")
log("loaded: base look %s, shadows %s", M.base, M.ShadowText())
log("  found: shadow %s start %s contrast %s", tostring(M.shadow0), tostring(M.start0), tostring(M.contrast0))
