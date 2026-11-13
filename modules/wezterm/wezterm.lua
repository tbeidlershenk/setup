-- dotfiles: managed file, deployed by `dotfiles.py apply`. Edit the source in the repo,
-- then re-run `apply` and reload WezTerm's config (prefix `r`) or restart WezTerm to pick
-- up the change: this file is a plain copy, so editing it in place has no effect on its
-- own and is overwritten by the next `apply`.
-- Per-machine overrides go in ~/.config/wezterm/local.lua (untracked), which may return
-- either a table of config values or a function(config) that changes config in place.
local wezterm = require 'wezterm'

local config = wezterm.config_builder()

require('appearance').apply(config)
require('shell').apply(config)
require('keys').apply(config)

local ok, overrides = pcall(require, 'local')
if ok then
  if type(overrides) == 'function' then
    overrides(config)
  elseif type(overrides) == 'table' then
    for k, v in pairs(overrides) do
      config[k] = v
    end
  end
elseif not tostring(overrides):find("module 'local' not found", 1, true) then
  wezterm.log_error('local.lua failed to load: ' .. tostring(overrides))
end

return config
