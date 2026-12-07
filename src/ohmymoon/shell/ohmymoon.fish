# ohmymoon.fish: moon segment on fish's right prompt.
# Installed by `ohmymoon setup` (via ~/.config/fish/conf.d/ohmymoon.fish).
# Wraps any fish_right_prompt you already have rather than replacing it.

set -g _ohmymoon_dir (dirname (status filename))

function _ohmymoon_segment
    set -q STARSHIP_SHELL; and return  # starship owns the prompt; use its module
    sh $_ohmymoon_dir/segment.sh --ansi
end

if not functions -q _ohmymoon_orig_right_prompt
    if functions -q fish_right_prompt
        functions -c fish_right_prompt _ohmymoon_orig_right_prompt
    else
        function _ohmymoon_orig_right_prompt
        end
    end
    function fish_right_prompt
        _ohmymoon_orig_right_prompt
        _ohmymoon_segment
    end
end
