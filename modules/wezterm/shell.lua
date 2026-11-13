-- dotfiles: which shell new tabs run. Git Bash on Windows, bash everywhere else.
-- To pin a different shell on one machine, set config.default_prog in local.lua.
local wezterm = require 'wezterm'

local M = {}

local function is_file(path)
  local f = io.open(path, 'rb')
  if f then
    f:close()
    return true
  end
  return false
end

local function first_existing(candidates)
  for _, path in ipairs(candidates) do
    if path and is_file(path) then
      return path
    end
  end
  return nil
end

local function join(base, rest)
  if not base or base == '' then
    return nil
  end
  return base .. rest
end

function M.git_bash_candidates()
  return {
    join(os.getenv('ProgramFiles'), [[\Git\bin\bash.exe]]),
    [[C:\Program Files\Git\bin\bash.exe]],
    join(os.getenv('LOCALAPPDATA'), [[\Programs\Git\bin\bash.exe]]),
    join(os.getenv('USERPROFILE'), [[\scoop\apps\git\current\bin\bash.exe]]),
  }
end

function M.unix_bash_candidates()
  -- Homebrew bash 5 wins on macOS when installed; /bin/bash (3.2 on macOS) is the fallback.
  return { '/opt/homebrew/bin/bash', '/usr/local/bin/bash', '/bin/bash', '/usr/bin/bash' }
end

function M.apply(config)
  if wezterm.target_triple:find('windows') then
    local bash = first_existing(M.git_bash_candidates())
    if bash then
      config.default_prog = { bash, '-li' }
    else
      wezterm.log_warn('dotfiles: Git Bash not found; run `uv run dotfiles.py doctor`')
    end
  else
    config.default_prog = { first_existing(M.unix_bash_candidates()) or 'bash', '-l' }
  end
end

return M
