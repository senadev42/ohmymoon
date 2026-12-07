# ohmymoon.zsh: moon segment for zsh. Works with powerlevel10k, or adds itself
# to RPROMPT in plain zsh. Installed by `ohmymoon setup`; source it from
# ~/.zshrc after your theme (and after ~/.p10k.zsh).
#
# The prompt never runs Python. It reads the state file written by
# `ohmymoon refresh`, works out the age and countdown live from timestamps,
# and starts a background refresh when the file is older than max_age.

zmodload zsh/datetime  # $EPOCHSECONDS, no fork

typeset -g _ohmymoon_state=${XDG_CACHE_HOME:-$HOME/.cache}/ohmymoon/state
typeset -gi _ohmymoon_kicked=0

# Sets reply=(text colour). Empty reply means nothing to show yet.
function _ohmymoon_render() {
  reply=()
  local -A m
  local k v
  if [[ -r $_ohmymoon_state ]]; then
    while IFS='=' read -r k v; do v=${v#\'}; m[$k]=${v%\'}; done < $_ohmymoon_state
  fi

  local -i now=$EPOCHSECONDS
  if (( now - ${m[computed]:-0} > ${m[max_age]:-1800} && now - _ohmymoon_kicked > 60 )); then
    _ohmymoon_kicked=$now
    (( $+commands[ohmymoon] )) && ohmymoon refresh &>/dev/null &!
  fi
  [[ -n ${m[p_head]} ]] || return 0  # first run: nothing until the state exists

  local -a parts=("${m[p_head]}")
  if (( ${m[p_age]:-0} )); then
    local -i tenths=$(( ((now - ${m[new_epoch]:-0}) * 10 + 43200) / 86400 ))
    parts+=("$(( tenths / 10 )).$(( tenths % 10 ))d")
  fi
  [[ -n ${m[p_sign]} ]] && parts+=("${m[p_sign]}")
  if (( ${m[cd_epoch]:-0} )); then
    local -i dt=$(( ${m[cd_epoch]} - now ))
    if (( dt <= 0 )); then
      parts+=("${m[cd_label]} now")
    elif (( dt >= 86400 )); then
      parts+=("${m[cd_label]} in $(( dt / 86400 ))d$(( dt % 86400 / 3600 ))h")
    else
      parts+=("${m[cd_label]} in $(( dt / 3600 ))h$(( dt % 3600 / 60 ))m")
    fi
  fi
  reply=("${(j: :)parts}" "${m[color]:-153}")
}

if (( $+functions[p10k] )) || [[ -n $POWERLEVEL9K_RIGHT_PROMPT_ELEMENTS ]]; then
  # powerlevel10k: a regular segment, placed rightmost on the right prompt.
  function prompt_ohmymoon() {
    _ohmymoon_render
    (( $#reply )) || return 0
    p10k segment -f $reply[2] -t "${reply[1]//\%/%%}"  # %% because p10k expands % escapes
  }
  # Show in instant prompt too (it only reads a file).
  function instant_prompt_ohmymoon() { prompt_ohmymoon }
  typeset -ga POWERLEVEL9K_RIGHT_PROMPT_ELEMENTS=(
    ${POWERLEVEL9K_RIGHT_PROMPT_ELEMENTS:#ohmymoon} ohmymoon
  )
  typeset -g ZLE_RPROMPT_INDENT=0  # drop zsh's 1-column gap at the right edge
else
  # Plain zsh: refresh a variable before each prompt and show it in RPROMPT.
  typeset -g _ohmymoon_seg=
  function _ohmymoon_precmd() {
    _ohmymoon_seg=
    [[ -n $STARSHIP_SHELL ]] && return  # starship owns the prompt; use its module
    _ohmymoon_render
    (( $#reply )) && _ohmymoon_seg="%F{$reply[2]}${reply[1]//\%/%%}%f"
  }
  autoload -Uz add-zsh-hook
  add-zsh-hook precmd _ohmymoon_precmd
  setopt prompt_subst
  [[ $RPROMPT == *'${_ohmymoon_seg}'* ]] || RPROMPT+='${_ohmymoon_seg}'
fi
