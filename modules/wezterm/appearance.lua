-- dotfiles: colors, font, tab bar, and window look. Same on every OS.
local wezterm = require 'wezterm'

local M = {}

M.color_scheme = 'rose-pine'

function M.apply(config)
  config.color_scheme = M.color_scheme
  local scheme = wezterm.color.get_builtin_schemes()[M.color_scheme]

  -- Geist Mono is bundled in ./fonts (SIL OFL, deployed by dotfiles), so no OS install is
  -- needed. The prompt and configs are plain ASCII, so every character comes from it.
  -- (WezTerm still keeps its own built-in fallbacks for text that programs print.)
  config.font_dirs = { wezterm.config_dir .. '/fonts' }
  config.font = wezterm.font 'Geist Mono'
  config.font_size = 12.0
  -- Keep 1.0: a fractional line height (e.g. 1.05) puts the baseline between pixels, and at
  -- 100% display scaling about a third of the glyphs then render 1px lower than their neighbours.
  config.line_height = 1.0

  config.window_padding = { left = 8, right = 8, top = 6, bottom = 6 }
  config.initial_cols = 120
  config.initial_rows = 32
  config.scrollback_lines = 10000
  config.audible_bell = 'Disabled'
  -- No "are you sure?" when closing a window; panes and tabs close without asking too (keys.lua).
  config.window_close_confirmation = 'NeverPrompt'

  -- Retro tab bar: drawn with the terminal font, so it looks identical everywhere.
  config.use_fancy_tab_bar = false
  config.hide_tab_bar_if_only_one_tab = false
  config.tab_bar_at_bottom = false
  config.tab_max_width = 32
  config.show_new_tab_button_in_tab_bar = false

  if scheme then
    config.colors = {
      -- rose-pine's built-in selection_bg equals its background, so mouse selection is
      -- invisible; use its muted grey instead (`colors` overrides the scheme).
      selection_bg = scheme.brights[1],
      selection_fg = scheme.foreground,
      tab_bar = {
        background = scheme.background,
        active_tab = { bg_color = scheme.ansi[5], fg_color = scheme.background, intensity = 'Bold' },
        inactive_tab = { bg_color = scheme.background, fg_color = scheme.brights[1] },
        inactive_tab_hover = { bg_color = scheme.ansi[1], fg_color = scheme.foreground },
      },
    }
  end

  -- Show "LEADER" in the right of the tab bar while the leader key is armed.
  wezterm.on('update-right-status', function(window, _)
    local text = window:leader_is_active() and ' LEADER ' or ''
    window:set_right_status(wezterm.format {
      { Foreground = { Color = scheme and scheme.background or 'black' } },
      { Background = { Color = scheme and scheme.ansi[4] or 'yellow' } },
      { Text = text },
    })
  end)
end

return M
