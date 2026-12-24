; looks.ahk - keys for the MoodyLUT dev build (tools/build_mod.py --dev). AutoHotkey v2. Only while the game has the focus.
; F6 = next look, Shift+F6 = look before, F7 = built-in look <-> last other one (first: vanilla), Page Up / Page Down =
; HDR shadows one step lighter / deeper, End = keep the lights while deepening the shadows, or not.
; The game folder comes from the environment variable KCD2_GAME or the first argument.
#Requires AutoHotkey v2.0
#SingleInstance Force

game := A_Args.Length ? A_Args[1] : EnvGet("KCD2_GAME")
if !FileExist(game "\Data\pak.cfg") {
    MsgBox("Game folder not found: set KCD2_GAME or pass it as the first argument.", "looks.ahk")
    ExitApp()
}

gameSeen := false
SetTimer(watchGame, 3000)
watchGame() {   ; the keys end with the game
    global gameSeen
    if ProcessExist("KingdomCome.exe")
        gameSeen := true
    else if gameSeen
        ExitApp()
}

send_(cmd) {
    path := game "\moodylut_in.lua"
    try FileDelete(path ".tmp")
    FileAppend('return { "' A_Now A_MSec '", "' cmd '" }`n', path ".tmp", "UTF-8-RAW")
    loop 25 {       ; the game may have the file open for a moment
        try {
            FileMove(path ".tmp", path, 1)
            return
        }
        Sleep(20)
    }
}

#HotIf WinActive("ahk_exe KingdomCome.exe")
F6::send_("next")
+F6::send_("prev")
F7::send_("ab")
PgUp::send_("lighter")
PgDn::send_("deeper")
End::send_("lights")
#HotIf
