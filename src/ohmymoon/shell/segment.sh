#!/bin/sh
# segment.sh: print the ohmymoon segment, for starship, tmux, fish, or anything
# else that can run a command. Plain text by default; --ansi adds colour.
#
# Reads the state file written by `ohmymoon refresh` (it's valid sh), and
# starts a background refresh when it's stale. Never runs Python itself.

state="${XDG_CACHE_HOME:-$HOME/.cache}/ohmymoon/state"
computed=0 max_age=1800 p_head='' p_age=0 p_sign='' cd_epoch=0 cd_label='' new_epoch=0 color=153
# shellcheck disable=SC1090
[ -r "$state" ] && . "$state"

now=$(date +%s)
if [ $((now - computed)) -gt "$max_age" ] && command -v ohmymoon >/dev/null 2>&1; then
  (ohmymoon refresh >/dev/null 2>&1 &)
fi
[ -n "$p_head" ] || exit 0

out=$p_head
if [ "$p_age" -ne 0 ]; then
  tenths=$(( ((now - new_epoch) * 10 + 43200) / 86400 ))
  out="$out $((tenths / 10)).$((tenths % 10))d"
fi
[ -n "$p_sign" ] && out="$out $p_sign"
if [ "$cd_epoch" -ne 0 ]; then
  dt=$((cd_epoch - now))
  if [ "$dt" -le 0 ]; then out="$out $cd_label now"
  elif [ "$dt" -ge 86400 ]; then out="$out $cd_label in $((dt / 86400))d$((dt % 86400 / 3600))h"
  else out="$out $cd_label in $((dt / 3600))h$((dt % 3600 / 60))m"
  fi
fi

if [ "${1-}" = "--ansi" ]; then
  printf '\033[38;5;%sm%s\033[0m\n' "$color" "$out"
else
  printf '%s\n' "$out"
fi
