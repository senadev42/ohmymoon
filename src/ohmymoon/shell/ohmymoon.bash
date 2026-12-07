# ohmymoon.bash: moon segment at the start of your bash prompt.
# Installed by `ohmymoon setup`; source it from ~/.bashrc after anything else
# that sets PS1. Works with bash 3.2 (macOS's /bin/bash) and newer.
#
# The prompt never runs Python. It reads the state file written by
# `ohmymoon refresh` and starts a background refresh when it's stale.

_ohmymoon_state="${XDG_CACHE_HOME:-$HOME/.cache}/ohmymoon/state"
_ohmymoon_kicked=0
_ohmymoon_seg=

_ohmymoon_precmd() {
  _ohmymoon_seg=
  [ -n "${STARSHIP_SHELL-}" ] && return  # starship owns the prompt; use its module

  local k v now computed=0 max_age=1800 p_head= p_age=0 p_sign= cd_epoch=0 cd_label= \
        new_epoch=0 color=153
  if [ -r "$_ohmymoon_state" ]; then
    while IFS='=' read -r k v; do
      v=${v#\'}; v=${v%\'}
      case $k in
        computed|max_age|p_head|p_age|p_sign|cd_epoch|cd_label|new_epoch|color)
          printf -v "$k" '%s' "$v" ;;
      esac
    done < "$_ohmymoon_state"
  fi

  if [ -n "${EPOCHSECONDS-}" ]; then now=$EPOCHSECONDS              # bash 5
  elif (( BASH_VERSINFO[0] > 4 || (BASH_VERSINFO[0] == 4 && BASH_VERSINFO[1] >= 2) )); then
    printf -v now '%(%s)T' -1                                       # bash 4.2+
  else now=$(date +%s)                                              # bash 3.2
  fi

  if (( now - computed > max_age && now - _ohmymoon_kicked > 60 )); then
    _ohmymoon_kicked=$now
    command -v ohmymoon >/dev/null 2>&1 && (ohmymoon refresh >/dev/null 2>&1 &)
  fi
  [ -n "$p_head" ] || return 0

  local out=$p_head tenths dt
  if (( p_age )); then
    tenths=$(( ((now - new_epoch) * 10 + 43200) / 86400 ))
    out+=" $(( tenths / 10 )).$(( tenths % 10 ))d"
  fi
  [ -n "$p_sign" ] && out+=" $p_sign"
  if (( cd_epoch )); then
    dt=$(( cd_epoch - now ))
    if (( dt <= 0 )); then out+=" $cd_label now"
    elif (( dt >= 86400 )); then out+=" $cd_label in $(( dt / 86400 ))d$(( dt % 86400 / 3600 ))h"
    else out+=" $cd_label in $(( dt / 3600 ))h$(( dt % 3600 / 60 ))m"
    fi
  fi
  # \001 and \002 tell readline the colour codes take no space.
  _ohmymoon_seg=$'\001\e[38;5;'"$color"$'m\002'"$out"$'\001\e[0m\002 '
}

case ";${PROMPT_COMMAND-};" in
  *";_ohmymoon_precmd;"*) ;;
  *) PROMPT_COMMAND="_ohmymoon_precmd${PROMPT_COMMAND:+;$PROMPT_COMMAND}" ;;
esac
case $PS1 in
  *'${_ohmymoon_seg}'*) ;;
  *) PS1='${_ohmymoon_seg}'"$PS1" ;;
esac
