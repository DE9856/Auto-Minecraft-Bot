# cubiomes (vendored, trimmed)

From https://github.com/Cubitect/cubiomes, commit `e61f90580cbdd883214a8054670dacae655e59c0`
(2024-11-10, "Renamed MC_1_21_2 to MC_1_21_3"). MIT licence, see `LICENSE`.

Only the files the command page's seed-map program needs (`ui/seedmap/seedmap.c`, built by
`scripts/build_seedmap.py`): `generator`, `biomenoise`, `biomes`, `layers`, `noise`, `rng.h` and
`tables/`. Nothing is changed. To update, copy the same files from a newer commit, rebuild, rerun
`tests/test_ui.py` (it checks the biome ids), and note the commit here.
