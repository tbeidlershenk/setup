-- dotfiles: keymap. Prefix CTRL+b, then one unshifted key. WezTerm's per-OS defaults
-- are disabled so every OS gets exactly this table; the only per-OS difference is native
-- copy/paste. Cheat sheet: CLAUDE.md.
local wezterm = require 'wezterm'
local act = wezterm.action

local M = {}

-- CTRL is the physical Control key on every OS, macOS included.
M.leader = { key = 'b', mods = 'CTRL', timeout_milliseconds = 2000 }

local function prefix(key, action)
  return { key = key, mods = 'LEADER', action = action }
end

function M.copy_paste_keys(target_triple)
  if target_triple:find('darwin') then
    return {
      { key = 'c', mods = 'SUPER', action = act.CopyTo 'Clipboard' },
      { key = 'v', mods = 'SUPER', action = act.PasteFrom 'Clipboard' },
    }
  end
  return {
    { key = 'c', mods = 'CTRL|SHIFT', action = act.CopyTo 'Clipboard' },
    { key = 'v', mods = 'CTRL|SHIFT', action = act.PasteFrom 'Clipboard' },
  }
end

local rename_tab = act.PromptInputLine {
  description = 'Rename tab',
  action = wezterm.action_callback(function(window, _, line)
    if line then
      window:active_tab():set_title(line)
    end
  end),
}

function M.apply(config)
  config.disable_default_key_bindings = true
  config.leader = M.leader

  local keys = {
    -- Tabs
    prefix('n', act.SpawnTab 'CurrentPaneDomain'),
    -- x closes the current pane; closing a tab's last pane closes the tab (and the window if
    -- it was the last tab). q closes the whole tab, every pane in it.
    prefix('x', act.CloseCurrentPane { confirm = false }),
    prefix('q', act.CloseCurrentTab { confirm = false }),
    prefix(']', act.ActivateTabRelative(1)),
    prefix('[', act.ActivateTabRelative(-1)),
    prefix(',', rename_tab),
    prefix('t', act.ShowTabNavigator),

    -- Panes
    prefix('s', act.SplitHorizontal { domain = 'CurrentPaneDomain' }), -- side by side
    prefix('-', act.SplitVertical { domain = 'CurrentPaneDomain' }), -- stacked
    prefix('LeftArrow', act.ActivatePaneDirection 'Left'),
    prefix('DownArrow', act.ActivatePaneDirection 'Down'),
    prefix('UpArrow', act.ActivatePaneDirection 'Up'),
    prefix('RightArrow', act.ActivatePaneDirection 'Right'),
    prefix('z', act.TogglePaneZoomState),

    -- Scrollback
    prefix('c', act.ActivateCopyMode),
    prefix('/', act.Search { CaseInSensitiveString = '' }),
    prefix('f', act.QuickSelect),

    -- Other
    prefix('p', act.ActivateCommandPalette),
    prefix('r', act.ReloadConfiguration),
    -- Fuzzy-pick a wezterm.lua ssh_domains entry (defined in the user's own local.lua) and
    -- connect to it, without typing `wezterm connect <name>`.
    prefix('d', act.ShowLauncherArgs { flags = 'FUZZY|DOMAINS' }),
    -- Send CTRL+b through to the app (bash back-one-char, or a nested tmux).
    { key = 'b', mods = 'LEADER|CTRL', action = act.SendKey { key = 'b', mods = 'CTRL' } },

    -- No prefix: font size like a browser, scroll by page.
    { key = '=', mods = 'CTRL', action = act.IncreaseFontSize },
    { key = '-', mods = 'CTRL', action = act.DecreaseFontSize },
    { key = '0', mods = 'CTRL', action = act.ResetFontSize },
    { key = 'PageUp', mods = 'SHIFT', action = act.ScrollByPage(-1) },
    { key = 'PageDown', mods = 'SHIFT', action = act.ScrollByPage(1) },
  }

  -- Resize the current pane: prefix CTRL+arrow.
  for _, dir in ipairs { 'Left', 'Down', 'Up', 'Right' } do
    table.insert(keys, { key = dir .. 'Arrow', mods = 'LEADER|CTRL', action = act.AdjustPaneSize { dir, 5 } })
  end
  -- Tabs by number, 1-based to match the numbers in the tab bar.
  for i = 1, 9 do
    table.insert(keys, prefix(tostring(i), act.ActivateTab(i - 1)))
  end
  for _, k in ipairs(M.copy_paste_keys(wezterm.target_triple)) do
    table.insert(keys, k)
  end
  config.keys = keys
end

return M
