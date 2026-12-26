#!/usr/bin/env bash
# Prepares the virtual environment, installs the libraries and starts the app.
# Everything stays in this folder; system packages are installed only if you agree.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

# Install command and package names for this distribution
if command -v apt-get >/dev/null; then
    install="sudo apt-get install -y" python="python3 python3-tk python3-venv" font="fontconfig fonts-noto-cjk"
elif command -v dnf >/dev/null; then
    install="sudo dnf install -y" python="python3 python3-tkinter" font="fontconfig google-noto-sans-cjk-fonts"
elif command -v pacman >/dev/null; then
    install="sudo pacman -S --needed" python="python tk" font="fontconfig noto-fonts-cjk"
elif command -v zypper >/dev/null; then
    install="sudo zypper install -y" python="python3 python3-tk" font="fontconfig noto-sans-cjk-fonts"
else
    install="" python="" font=""
fi

# offer "reason" packages: shows the command and runs it only after a yes
offer() {
    echo "$1"
    if [ -z "$install" ]; then
        echo "Install it with your package manager."
        return 1
    fi
    echo "    $install $2"
    local answer=n
    if [ -t 0 ]; then
        read -r -p "Run this command now? [y/N] " answer
    fi
    case "$answer" in
        [yY]*) $install $2 ;;
        *) return 1 ;;
    esac
}

if ! python3 -c 'import tkinter, ensurepip' 2>/dev/null; then
    offer "Python 3 with tkinter and venv is required." "$python" || exit 1
fi
if ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))'; then
    echo "Python 3.10 or later is required; this system has $(python3 --version)." >&2
    exit 1
fi

# A Python upgrade can break an existing environment: in that case create it again
if ! .venv/bin/python -c 'import pip' 2>/dev/null; then
    echo "Creating the virtual environment..."
    python3 -m venv --clear .venv
fi
if ! cmp -s requirements.txt .venv/requirements.txt; then
    echo "Installing the libraries..."
    .venv/bin/python -m pip install --quiet --disable-pip-version-check -r requirements.txt
    cp requirements.txt .venv/requirements.txt
fi

# Without a Japanese font the original text shows up as empty boxes. Ask only once.
if [ ! -e .venv/font-asked ] && [ -z "$(fc-list :lang=ja family 2>/dev/null)" ]; then
    offer "No Japanese font found: the original text would show up as empty boxes." "$font" \
        || echo "Continuing without it: translations are not affected."
    if [ -t 0 ]; then
        touch .venv/font-asked
    fi
fi

exec .venv/bin/python app.pyw
