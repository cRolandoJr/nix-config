-- Cada ventana conserva su propia disposición mientras está en la esquina.
local previous = {}
local window = hl.dsp.window

hl.on("window.close", function(win)
	previous[win.stable_id] = nil
end)

return function()
	local win = hl.get_active_window()
	if not win then return end
	local state = previous[win.stable_id]
	if state then
		hl.dispatch(window.pin({ window = win, action = "off" }))
		if win.workspace.name ~= state.workspace then
			hl.dispatch(window.move({ window = win, workspace = state.workspace, follow = true }))
		end
		if state.floating then
			hl.dispatch(window.resize({ window = win, x = state.size.x, y = state.size.y }))
			hl.dispatch(window.move({ window = win, x = state.at.x, y = state.at.y }))
		else
			hl.dispatch(window.float({ window = win, action = "off" }))
		end
		if state.pinned then hl.dispatch(window.pin({ window = win, action = "on" })) end
		if state.fullscreen ~= 0 or state.client ~= 0 then
			hl.dispatch(window.fullscreen_state({ window = win, action = "set", internal = state.fullscreen, client = state.client }))
		end
		previous[win.stable_id] = nil
		return
	end

	state = { workspace = win.workspace.name, floating = win.floating, pinned = win.pinned,
		fullscreen = win.fullscreen, client = win.fullscreen_client }
	if state.fullscreen ~= 0 or state.client ~= 0 then
		hl.dispatch(window.fullscreen_state({ window = win, action = "set", internal = 0, client = 0 }))
	end
	state.at, state.size = win.at, win.size
	previous[win.stable_id] = state

	local mon = win.monitor
	local width = math.floor((mon.width / mon.scale - mon.reserved.left - mon.reserved.right) / 4)
	if not win.floating then hl.dispatch(window.float({ window = win, action = "on" })) end
	hl.dispatch(window.resize({ window = win, x = width, y = math.floor(width * 9 / 16) }))
	hl.dispatch(window.move({ window = win,
		x = mon.x + math.floor(mon.width / mon.scale) - mon.reserved.right - win.size.x - 12,
		y = mon.y + math.floor(mon.height / mon.scale) - mon.reserved.bottom - win.size.y - 12,
	}))
	hl.dispatch(window.pin({ window = win, action = "on" }))
end
