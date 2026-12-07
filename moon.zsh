# moon.zsh: p10k segment for the `moon` script.
# Source this AFTER ~/.p10k.zsh in ~/.zshrc.
#
# The prompt never runs Python: it reads ~/.cache/moon/state (written by
# `moon --cache`), works out age and countdown live from stored timestamps,
# and kicks a background refresh when the file is older than MOON_MAX_AGE.

zmodload zsh/datetime  # $EPOCHSECONDS, no fork

typeset -g MOON_STATE=${XDG_CACHE_HOME:-$HOME/.cache}/moon/state
typeset -g MOON_MAX_AGE=1800   # seconds; sign and % lit refresh this often
typeset -g MOON_COLOR=153      # 256-colour index; `spectrum_ls` to browse

function prompt_moon() {
  local -A m
  local k v
  if [[ -r $MOON_STATE ]]; then
    while IFS='=' read -r k v; do m[$k]=$v; done < $MOON_STATE
  fi

  local now=$EPOCHSECONDS
  if (( now - ${m[computed]:-0} > MOON_MAX_AGE && now - ${_moon_kicked:-0} > 60 )); then
    typeset -g _moon_kicked=$now
    command -v moon >/dev/null && moon --cache &>/dev/null &!
  fi
  [[ -n ${m[emoji]} ]] || return 0  # first run: nothing until the cache exists

  local -F 1 age=$(( (now - m[new_epoch]) / 86400.0 ))
  # Countdown to the NEXT full moon, e.g. "🌕 in 16d10h" (or "🌕 in 5h20m"
  # on the last day). Shows "🌕 now" once it has arrived, until the refresh.
  local dt=$(( m[full_epoch] - now )) full
  if (( dt <= 0 )); then
    full='🌕 now'
  elif (( dt >= 86400 )); then
    full="🌕 in $(( dt / 86400 ))d$(( dt % 86400 / 3600 ))h"
  else
    full="🌕 in $(( dt / 3600 ))h$(( dt % 3600 / 60 ))m"
  fi

  # %% because p10k treats the text as a prompt string
  p10k segment -f $MOON_COLOR \
    -t "${m[emoji]} ${m[illum]}%% ${age}d ${m[sign_glyph]} ${full}"
}

# Lets the segment show up in instant prompt too (it only reads a file).
function instant_prompt_moon() { prompt_moon }

# Make it the rightmost right-prompt segment (flush against the edge).
typeset -ga POWERLEVEL9K_RIGHT_PROMPT_ELEMENTS=(
  ${POWERLEVEL9K_RIGHT_PROMPT_ELEMENTS:#moon} moon
)
typeset -g ZLE_RPROMPT_INDENT=0  # drop zsh's 1-column gap at the right edge
