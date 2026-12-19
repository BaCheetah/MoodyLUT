-- MoodyLUT (dev build). The look MoodyLUT_BASE is applied in two ways, because the game has two states (2026-12-19):
--   after a fast travel or time skip it uses the colour charts of the weather: the pak replaces them with the look;
--   after loading a save (and after the command's argument "0") it uses no chart at all: this script sets the look
--   with the console command r_ColorGradingChartImage (a command, not a cvar: it cannot be read back).
-- A fast travel drops a chart set by the command, then the first way takes over.
-- Other looks can be laid over it to compare. Never send "0": that is no chart, not the weather's chart.
-- The depth of the shadows on HDR output is a separate step on the cvar r_HDRTonemappingShadowWH, relative to the
-- value found at load. ml_off shows the game without both.
-- tools/looks.ahk (F6 / F7 / F8) writes <game>\moodylut_in.lua = return { "<id>", "<command>" }, read once a second.
-- Log tag [MoodyLUT]. MoodyLUT_BASE and the list MoodyLUT_LOOKS are put in front of this file by tools/build_mod.py.

MoodyLUT = MoodyLUT or {}
local M = MoodyLUT
local IN_FILE = "moodylut_in.lua"
local CHART = "r_ColorGradingChartImage"
local SHADOW = "r_HDRTonemappingShadowWH"
local POLL_MS = 1000
local DEPTHS = { { "vanilla", 0 }, { "deeper", 0.1 }, { "deepest", 0.2 }, { "open", -0.1 } }
M.looks = MoodyLUT_LOOKS or {}
M.base = MoodyLUT_BASE or "base"
M.look = M.look or 0        -- 0 = the base look
M.last = M.last or 1        -- look F7 compares with; 1 = vanilla
M.depth = M.depth or 1

-- Every line also lands in the in-game console, which cuts long lines off: wrap at 80 columns (suite rule).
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

-- SendInfoText looks every word up as a text key: no-break spaces and a digit in front stop that.
local function say(s)
	for _ = 1, 4 do pcall(Game.HideInfoText) end
	pcall(Game.SendInfoText, (s:gsub(" ", "\194\160")), false, nil, 2)
end

-- GetCVar returns nothing at all for an unknown name, which tostring() refuses: the local makes it nil
local function get(cvar)
	local _, v = pcall(System.GetCVar, cvar)
	return v
end

local function chart(path)
	local ok, err = pcall(System.ExecuteCommand, CHART .. " " .. path)
	if not ok then log("%s: %s", CHART, tostring(err)) end
end

local function name(i) return i == 0 and M.base or M.looks[i] and M.looks[i][1] or "?" end

function M.SetLook(i, quiet)
	if i ~= 0 and not M.looks[i] then return log("no look %s", tostring(i)) end
	M.look = i
	if i ~= 0 then M.last = i end
	chart("Textures/colorcharts/ml_" .. name(i) .. "_cch.dds")
	log("look %d %s", i, name(i))
	if not quiet then say(i .. " " .. name(i)) end
end

function M.SetDepth(i, quiet)
	M.depth = i
	pcall(System.SetCVar, SHADOW, M.shadow0 + DEPTHS[i][2])
	log("shadows %s", DEPTHS[i][1])
	log("  %s = %s", SHADOW, tostring(get(SHADOW)))
	if not quiet then say("0 shadows " .. DEPTHS[i][1]) end
end

function M.Off()
	M.Command("vanilla")
	M.SetDepth(1, true)
end

function M.Status()
	log("status: look %d %s, shadows %s", M.look, name(M.look), DEPTHS[M.depth][1])
	log("  %s = %s", SHADOW, tostring(get(SHADOW)))
	for i, l in ipairs(M.looks) do log("  %d %s: %s", i, l[1], l[2]) end
end

-- next | prev | ab | depth | off | status | <number or name> | path <chart path, for tests>
function M.Command(line)
	local s = tostring(line or ""):gsub('"', ""):gsub("^%s+", ""):gsub("%s+$", "")
	local n = #M.looks
	if s == "next" then return M.SetLook((M.look + 1) % (n + 1)) end
	if s == "prev" then return M.SetLook((M.look - 1) % (n + 1)) end
	if s == "ab" then return M.SetLook(M.look == 0 and M.last or 0) end
	if s == "depth" then return M.SetDepth(M.depth % #DEPTHS + 1) end
	if s == "off" then return M.Off() end
	if s == "" or s == "status" then return M.Status() end
	local raw = s:match("^path%s+(.+)$")
	if raw then
		chart(raw)
		return log("%s %s", CHART, raw)
	end
	if tonumber(s) then return M.SetLook(tonumber(s)) end
	for i, l in ipairs(M.looks) do if l[1] == s then return M.SetLook(i) end end
	if s == M.base then return M.SetLook(0) end
	log("unknown: %s", s)
	log("usage: ml next | prev | ab | depth | off | status\n  ml <number or name>")
end

-- the request or nil; a missing or half-written file is simply no request
local function inbox()
	local ok, t = pcall(dofile, IN_FILE)
	if ok and type(t) == "table" and t[1] then return tostring(t[1]), t[2] end
end

function M.Poll()
	M.timer = nil
	local id, cmd = inbox()
	if id and id ~= M.lastId then
		M.lastId = id
		local ok, err = pcall(M.Command, cmd)
		if not ok then log("error: %s", tostring(err)) end
	end
	M.Arm()
end

function M.Arm()
	if M.timer then pcall(Script.KillTimer, M.timer) end
	M.timer = Script.SetTimer(POLL_MS, M.Poll)
end

-- timers die when a save is loaded, and the game starts without a chart
function M:OnGameplayStarted()
	M.Arm()
	M.SetLook(M.look, true)
end

M.shadow0 = M.shadow0 or tonumber(get(SHADOW)) or 1.1
M.lastId = inbox()
pcall(UIAction.RegisterEventSystemListener, M, "System", "OnGameplayStarted", "OnGameplayStarted")
System.AddCCommand("ml", "MoodyLUT.Command('%line')", "MoodyLUT: next | prev | ab | depth | off | status | <look>")
System.AddCCommand("ml_off", "MoodyLUT.Off()", "MoodyLUT: show the vanilla picture")
M.Arm()
log("loaded: ml, ml_off, base look %s, %d to compare", M.base, #M.looks)
log("  %s = %s", SHADOW, tostring(M.shadow0))
