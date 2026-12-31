# Sets up the `dotfiles` command on Windows (PowerShell 5.1 or newer):
#   irm https://raw.githubusercontent.com/tbeidlershenk/dotfiles/main/bootstrap.ps1 | iex
# It clones the repo (or updates the clone), writes launchers to ~\.local\bin, and puts that
# directory on your user PATH. It installs no software and applies no config. Safe to run again.
# DOTFILES_DIR changes where the clone goes; DOTFILES_REPO changes where it comes from.

# A function, so a download cut short runs nothing. Errors use `throw`: `exit` would close the
# window this was pasted into.
function Install-DotfilesCommand {
    $repo = if ($env:DOTFILES_REPO) { $env:DOTFILES_REPO } else { 'https://github.com/tbeidlershenk/dotfiles.git' }
    $dir = if ($env:DOTFILES_DIR) { $env:DOTFILES_DIR } else { Join-Path $HOME 'dev\dotfiles' }
    $bin = Join-Path $HOME '.local\bin'

    if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
        throw 'git not found. Run: winget install --exact --id Git.Git   then open a new window and try again.'
    }
    $python = $null
    foreach ($candidate in 'py', 'python', 'python3') {
        if (Get-Command $candidate -ErrorAction SilentlyContinue) {
            # Skips the Microsoft Store stub, which fails, and old versions. No quotes or "<" in
            # the code: Windows PowerShell mangles them when passing arguments.
            & $candidate -c 'import sys; sys.exit(not sys.version_info[:2] >= (3, 11))' *> $null
            if ($LASTEXITCODE -eq 0) { $python = $candidate; break }
        }
    }
    if (-not $python) {
        throw 'Python 3.11 or newer not found. Run: winget install --exact --id Python.Python.3.13   then open a new window and try again.'
    }

    if (Test-Path (Join-Path $dir '.git')) {
        Write-Host "Updating $dir"
        git -C $dir pull --quiet --ff-only
        if ($LASTEXITCODE -ne 0) { throw "could not update $dir (see above)" }
    } elseif (Test-Path $dir) {
        throw "$dir exists but is not a git clone. Move it, or set DOTFILES_DIR."
    } else {
        Write-Host "Cloning into $dir"
        git clone --quiet $repo $dir
        if ($LASTEXITCODE -ne 0) { throw "could not clone $repo (see above)" }
    }

    New-Item -ItemType Directory -Force $bin | Out-Null
    $script = Join-Path $dir 'dotfiles.py'
    # For PowerShell and cmd.
    $cmd = @"
@echo off
rem Written by the dotfiles bootstrap. Runs the clone with the first Python 3.11+ found.
setlocal
for %%p in (py python python3) do (
  %%p -c "import sys; sys.exit(not sys.version_info[:2] >= (3, 11))" >nul 2>&1 && set "PY=%%p" && goto run
)
echo Error: Python 3.11 or newer not found on PATH. 1>&2
exit /b 127
:run
%PY% "$script" %*
exit /b %errorlevel%
"@
    Set-Content -Path (Join-Path $bin 'dotfiles.cmd') -Value $cmd -Encoding Oem
    # For Git Bash.
    $sh = @"
#!/bin/sh
# Written by the dotfiles bootstrap. Runs the clone with the first Python 3.11+ found.
for py in python3 python py; do
  if "`$py" -c "import sys; sys.exit(sys.version_info < (3, 11))" >/dev/null 2>&1; then
    exec "`$py" "$($script -replace '\\', '/')" "`$@"
  fi
done
echo "Error: Python 3.11 or newer not found on PATH." >&2
exit 127
"@
    [IO.File]::WriteAllText((Join-Path $bin 'dotfiles'), ($sh -replace "`r`n", "`n") + "`n")

    # Through the registry, because reading PATH the usual way expands the %VARIABLES% in it.
    $key = 'HKCU:\Environment'
    $userPath = (Get-Item $key).GetValue('Path', '', 'DoNotExpandEnvironmentNames')
    if (($userPath -split ';') -notcontains $bin) {
        $newPath = (@($userPath -split ';' | Where-Object { $_ }) + $bin) -join ';'
        Set-ItemProperty $key -Name Path -Value $newPath -Type ExpandString
        # Clearing an unset variable changes nothing, but tells running programs to reload PATH.
        [Environment]::SetEnvironmentVariable('DOTFILES_BOOTSTRAP', $null, 'User')
        Write-Host "Added $bin to your user PATH"
    }
    if (($env:Path -split ';') -notcontains $bin) { $env:Path += ";$bin" }
    Write-Host 'Ready, in this window and new ones. Run: dotfiles install'
}

Install-DotfilesCommand
