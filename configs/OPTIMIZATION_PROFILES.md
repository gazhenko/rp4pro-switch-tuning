# Library settings

Eden RP4 np168b · 2026-12-20 · Global driver PanVK 5m

These are the saved RP4 overrides, including frame_pacing_mode=1 for 30 fps and fast_gpu_time for GPU timing.
The global emulation speed limit is 100%. A local speed_limit=200 doubles the limit. Check game speed separately from frame rate.
Global GPU timing is Normal (0). A local Eden default selects Medium (1). High is 2. A dash means no active overrides in this set.
Built-in defaults still apply. The driver used for an older benchmark may differ.
See the [shared optimization tracker](../OPTIMIZATIONS.md) for evidence and limitations.

| Game | Driver | Enabled RP4 overrides |
|---|---|---|
| Super Mario 3D World | PanVK 5m | — |
| Bowser's Fury | PanVK 5m | — |
| Mario Kart 8 Deluxe | PanVK 5m | fast_gpu_time=2 · rp4_defer_clear=true · rp4_guest_priority=true · rp4_guest_spins=16384 · rp4_idle_us=8 · rp4_lazy_clear=true · rp4_lazy_wfi=true · rp4_present_wait=true · rp4_ubo_stream=true · rp4_wfi_noevent=true · rp4_wfi_noquery=true |
| ANIMAL WELL | PanVK 5m | — |
| Celeste | PanVK 5m | — |
| FINAL FANTASY IV | PanVK 5m | — |
| FINAL FANTASY VI | PanVK 5m | — |
| Little Kitty, Big City | Arm + stockpin 2 | — |
| Pokémon Brilliant Diamond | PanVK 5m | rp4_lazy_clear=true · rp4_wfi_noevent=true · rp4_wfi_noquery=true · speed_limit=200 |
| Sea of Stars | PanVK 5m | — |
| Stardew Valley | PanVK 5m | — |
| Super Mario Bros. Wonder | PanVK 5m | fast_gpu_time=1 · rp4_query_nopost=true · rp4_wfi_noevent=true · rp4_wfi_noquery=true · speed_limit=200 |
| The Alto Collection | PanVK 5m | — |
| The Legend of Zelda: Link's Awakening | PanVK 6g-afbc-sc10-h16 | rp4_cubo_stream=true · rp4_defer_clear=true · rp4_lazy_clear=true · rp4_present_wait=true · rp4_wfi_noevent=true · rp4_wfi_noquery=true |
| Tinykin | Arm + stockpin 2 | speed_limit=200 |
| Untitled Goose Game | Arm + stockpin 2 | — |
| FINAL FANTASY I | PanVK 5m | — |
| FINAL FANTASY II | PanVK 5m | — |
| FINAL FANTASY III | PanVK 5m | — |
| FINAL FANTASY V | PanVK 5m | — |
| FINAL FANTASY VII | PanVK 5m | — |
| FINAL FANTASY VIII Remastered | PanVK 5m | — |
| Cat Quest | PanVK 5m | — |
| BLANC | PanVK 5m | — |
| Hades | PanVK 5m | rp4_lazy_clear=true · rp4_lazy_wfi=true |
| Hollow Knight: Silksong | PanVK 5m | — |
| Kirby and the Forgotten Land | PanVK 5m | rp4_wfi_noevent=true |
| Super Mario Odyssey | PanVK 5m | — |
| Metroid Prime Remastered | PanVK 6g-afbc-h16-distinct-ta-p99e | — |
| The Legend of Zelda: Breath of the Wild | PanVK 6g-afbc-h16-distinct-ta-p99e | frame_pacing_mode=1 · rp4_cube_rt=true · rp4_cubo_stream=true · rp4_defer_clear=true · rp4_dl_cached=true · rp4_drawcopy=true · rp4_fence_only=true · rp4_lazy_clear=true · rp4_lazy_wfi=true · rp4_present_wait=true · rp4_ubo_stream=true · rp4_upload_pages=8 · rp4_vsync_pll=true · rp4_wfi_noevent=true · rp4_wfi_noquery=true |
| The Legend of Zelda: Tears of the Kingdom | PanVK 5m | rp4_cubo_stream=true · rp4_defer_clear=true · rp4_lazy_clear=true · rp4_lazy_wfi=true · rp4_ubo_stream=true · rp4_wfi_noevent=true · rp4_wfi_noquery=true |
| Paper Mario: The Origami King | Arm + stockpin 4 | rp4_defer_clear=true · rp4_lazy_clear=true · rp4_lazy_wfi=true · rp4_nce_gpuwrites=true · rp4_wfi_noevent=true · rp4_wfi_noquery=true |
| Pokémon: Let's Go, Pikachu! | PanVK 5m | — |
| Octopath Traveler | PanVK 5m | — |
| Animal Crossing: New Horizons | PanVK 5m | — |
| LEGO Horizon Adventures | PanVK 6g-afbc-h16-distinct | rp4_cubo_stream=true · rp4_defer_clear=true · rp4_lazy_clear=true · rp4_lazy_wfi=true · rp4_ubo_stream=true · rp4_wfi_noevent=true · rp4_wfi_noquery=true |
