# adb_deadline.sh : sourced by the Mario Kart scripts. Every adb call gets a deadline (ADB_TIMEOUT_S, default
# 30 s), so one wedged call cannot stall a soak: in one hour a screencap in mk8_rotate.sh never returned, and the
# recorder ran on while the autopilot sat paused in a menu. perl's alarm survives the exec, and SIGALRM ends
# adb with status 142, which the callers treat as a failed read.
ADB_BIN=${ADB_BIN:-$(command -v adb)}
adb() { perl -e 'alarm shift; exec @ARGV' "${ADB_TIMEOUT_S:-30}" "$ADB_BIN" "$@"; }
