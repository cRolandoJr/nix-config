-- Prueba los callbacks de tapa sin manipular pantallas reales.
local file = assert(io.open(arg[1], "r"))
local source = file:read("*a")
file:close()
local start = assert(source:find("-- --- MODO CLAMSHELL", 1, true))
local handlers, applied, connected = {}, {}, 1

hl = {
    bind = function(key, handler) handlers[key] = handler end,
    get_monitors = function()
        local monitors = {}
        for i = 1, connected do monitors[i] = {} end
        return monitors
    end,
    monitor = function(rule) applied[#applied + 1] = rule end,
    dsp = {
        -- La sesión Lua responde "unknown request" al keyword legado.
        exec_cmd = function() return function() end end,
    },
}
assert(loadstring(source:sub(start)))()
handlers["switch:on:Lid Switch"]()
assert(#applied == 0, "cerrar con una pantalla no debe desactivar eDP")
connected = 2
handlers["switch:on:Lid Switch"]()
assert(#applied == 1 and applied[1].output == "eDP-1" and applied[1].disabled == true,
       "cerrar con pantalla externa debe desactivar eDP")
handlers["switch:off:Lid Switch"]()
local last = applied[2]
assert(last and last.output == "eDP-1" and last.disabled == false and last.mode == "1920x1080@144",
       "abrir debe restaurar eDP a 144 Hz")
print("OK: tapa con una y dos pantallas; reapertura")
