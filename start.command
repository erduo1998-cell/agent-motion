#!/bin/sh
PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
export PATH
cd "$(dirname "$0")" || exit 1
python3 -B install.py --from-dir downloads "$@"
result=$?
if [ -t 0 ]; then printf '\n按回车关闭。'; read -r answer; fi
exit "$result"
