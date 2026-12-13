/* seedmap: a seed's predicted Overworld (biome and approximate surface height), from cubiomes.
 *
 *   seedmap <version> <seed> <x4> <z4> <w> <h>
 *
 * The area is in 4-block cells (Minecraft's biome resolution): cell (x4, z4) covers blocks
 * x4*4 .. x4*4+3. For each cell, row by row (z, then x), it writes two little-endian int16 values
 * to stdout: the biome id (cubiomes' ids, which are the game's numeric ids) and the approximate
 * surface height in blocks. The height comes from the terrain's "depth" climate value
 * (cubiomes' mapApproxHeight for 1.18+); the biome is sampled at that height, because biomes are 3D
 * since 1.18 and the biome at sea level under a mountain is a cave biome.
 *
 * Built by scripts/build_seedmap.py. Only the Overworld, only versions 1.18 and later.
 */
#include "generator.h"
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

static int version(const char *s)
{
    static const struct { const char *name; int mc; } known[] = {
        {"1.18", MC_1_18}, {"1.18.2", MC_1_18_2}, {"1.19", MC_1_19}, {"1.19.2", MC_1_19_2},
        {"1.19.4", MC_1_19_4}, {"1.20", MC_1_20}, {"1.20.6", MC_1_20_6}, {"1.21", MC_1_21_1},
        {"1.21.1", MC_1_21_1},
    };
    for (size_t i = 0; i < sizeof known / sizeof *known; i++)
        if (strcmp(s, known[i].name) == 0)
            return known[i].mc;
    return -1;
}

int main(int argc, char **argv)
{
    if (argc != 7) {
        fprintf(stderr, "usage: seedmap <version> <seed> <x4> <z4> <w> <h>\n");
        return 2;
    }
    int mc = version(argv[1]);
    if (mc < 0) {
        fprintf(stderr, "seedmap: unsupported version %s (1.18 to 1.21.1)\n", argv[1]);
        return 2;
    }
    uint64_t seed = (uint64_t) strtoll(argv[2], NULL, 10);
    int x4 = atoi(argv[3]), z4 = atoi(argv[4]), w = atoi(argv[5]), h = atoi(argv[6]);
    if (w <= 0 || h <= 0 || w > 4096 || h > 4096 || (long) w * h > 1L << 20) {
        fprintf(stderr, "seedmap: area too large\n");
        return 2;
    }
#ifdef _WIN32
    _setmode(_fileno(stdout), _O_BINARY);
#endif
    Generator g;
    setupGenerator(&g, mc, 0);
    applySeed(&g, DIM_OVERWORLD, seed);

    int16_t *out = malloc(sizeof(int16_t) * 2 * (size_t) w * h);
    if (!out)
        return 1;
    for (int j = 0; j < h; j++) {
        for (int i = 0; i < w; i++) {
            int64_t np[6];
            sampleBiomeNoise(&g.bn, np, x4 + i, 0, z4 + j, NULL, SAMPLE_NO_BIOME);   /* climate only */
            float y = np[NP_DEPTH] / 76.0f;                     /* as mapApproxHeight */
            int yb = (int) y;
            int y4 = (yb >= 0 ? yb : yb - 3) / 4;               /* floor division: block y -> biome cell */
            int id = sampleBiomeNoise(&g.bn, NULL, x4 + i, y4, z4 + j, NULL, 0);
            size_t k = 2 * ((size_t) j * w + i);
            out[k] = (int16_t) id;
            out[k + 1] = (int16_t) (y < -64 ? -64 : y > 320 ? 320 : y);
        }
    }
    fwrite(out, sizeof(int16_t), 2 * (size_t) w * h, stdout);
    free(out);
    return 0;
}
