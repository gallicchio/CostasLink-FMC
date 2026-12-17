# Source from the review directory. All processing takes place in the clone.
export W="$PWD/work"
export TMPDIR="$W/big/tmp" XDG_CACHE_HOME="$W/big/cache" XDG_CONFIG_HOME="$W/big/config"
export KICAD_CONFIG_HOME="$W/big/config/kicad" MPLCONFIGDIR="$W/big/mpl"
export EM="$HOME/.local/micromamba/envs/em/bin/python" KICAD_APPRUN="$HOME/.local/kicad10/AppDir/AppRun"
export OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 NUMEXPR_NUM_THREADS=2
mkdir -p "$TMPDIR" "$XDG_CACHE_HOME" "$KICAD_CONFIG_HOME" "$MPLCONFIGDIR" || return
cd project || return
set -o pipefail
low() { nice -n 19 ionice -c 3 taskset -c 0-5 "$@"; }
ds() { python3 "$W/source.py" "$@"; }
