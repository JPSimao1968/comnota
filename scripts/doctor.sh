#!/usr/bin/env bash
set -e

OS="$(uname -s)"
INSTALLED_SOMETHING=0

echo "Checking prerequisites…"
echo

check_python() {
  if command -v python3.11 >/dev/null 2>&1; then
    echo "✅ python3.11+ found ($(python3.11 --version))"
    return
  fi
  if command -v python3 >/dev/null 2>&1; then
    local v
    v="$(python3 -c 'import sys; print("{}.{}".format(*sys.version_info[:2]))')"
    local major minor
    major="${v%.*}"; minor="${v#*.}"
    if [ "$major" -ge 3 ] && [ "$minor" -ge 11 ]; then
      echo "✅ python3.11+ found (python3 $v)"
      return
    fi
  fi
  echo "ℹ️  no system Python ≥3.11 — uv will download and manage one during make setup"
}

check_bun() {
  if command -v bun >/dev/null 2>&1; then
    echo "✅ bun found ($(bun --version))"
    return
  fi
  echo "⬇️  installing bun..."
  curl -fsSL https://bun.sh/install | bash || { echo "❌ bun install failed"; exit 1; }
  export BUN_INSTALL="$HOME/.bun"
  export PATH="$BUN_INSTALL/bin:$PATH"
  if command -v bun >/dev/null 2>&1; then
    INSTALLED_SOMETHING=1
    echo "✅ bun installed ($(bun --version))"
  else
    echo "❌ bun install completed but bun not on PATH — open a new shell and re-run"
    exit 1
  fi
}

check_git()  { command -v git  >/dev/null 2>&1 && echo "✅ git found"  || { echo "❌ git missing — install with: brew install git (macOS) or sudo apt install git (Linux)"; exit 1; }; }
check_curl() { command -v curl >/dev/null 2>&1 && echo "✅ curl found" || { echo "❌ curl missing — install via your package manager"; exit 1; }; }
check_make() {
  if command -v make >/dev/null 2>&1; then
    echo "✅ make found"
  else
    if [ "$OS" = "Darwin" ]; then
      echo "❌ make missing — install with: xcode-select --install"
    else
      echo "❌ make missing — install with: sudo apt install -y build-essential"
    fi
    exit 1
  fi
}
check_unzip() {
  if [ "$OS" != "Linux" ]; then
    return
  fi
  if command -v unzip >/dev/null 2>&1; then
    echo "✅ unzip found"
  else
    echo "❌ unzip missing (required by bun installer) — install with: sudo apt install -y unzip"
    exit 1
  fi
}

check_uv() {
  if command -v uv >/dev/null 2>&1; then
    echo "✅ uv found ($(uv --version))"
    return
  fi
  echo "⬇️  installing uv..."
  curl -LsSf https://astral.sh/uv/install.sh | sh || { echo "❌ uv install failed"; exit 1; }
  # Source cargo/uv env so the binary is available in current shell
  if [ -f "$HOME/.cargo/env" ]; then
    # shellcheck source=/dev/null
    . "$HOME/.cargo/env"
  fi
  export PATH="$HOME/.local/bin:$PATH"
  if command -v uv >/dev/null 2>&1; then
    INSTALLED_SOMETHING=1
    echo "✅ uv installed ($(uv --version))"
  else
    echo "❌ uv install completed but uv not on PATH — open a new shell and re-run"
    exit 1
  fi
}

check_python
check_git
check_curl
check_unzip
check_bun
check_uv
check_make

echo
echo "—————————————————————————————————————"
echo "✅ all prerequisites satisfied"
if [ "$INSTALLED_SOMETHING" -eq 1 ]; then
  echo "ℹ️  some tools were just installed — you may need to open a new shell for them to be on PATH"
fi
