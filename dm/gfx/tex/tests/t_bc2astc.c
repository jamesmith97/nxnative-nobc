// BC1 / BC2 / BC3 → ASTC 4x4 transcoder (bc2astc_core.h, nvn_bc2astc.c): per-category error against bcdec, with ARM's astcenc as the ASTC decoder (seconds).
// Needs the astcenc binary: ASTCENC=/path/to/astcenc (default: "astcenc" from PATH). The test fails if it cannot run it.
// Usage: t_bc2astc [-v]

#define BCDEC_IMPLEMENTATION
#include "../../../third_party/bcdec/bcdec.h"
#include "../bc2astc_core.h"
#include "../nvn_bc2astc.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <fcntl.h>
#include <sys/wait.h>
#include <unistd.h>

char *mkdtemp(char *);   // POSIX; not visible under the default feature level here
static int checks, fails, verbose;
#define CHECK(c, ...) do { checks++; if (!(c)) { fails++; printf("  ✗ "); printf(__VA_ARGS__); printf("\n"); } } while (0)

static uint64_t rng = 0x9E3779B97F4A7C15ull;
static uint32_t rnd32(void) { rng ^= rng << 13; rng ^= rng >> 7; rng ^= rng << 17; return (uint32_t)(rng >> 16); }
static uint32_t rndn(uint32_t n) { return rnd32() % n; }

static char tmpdir[256]; static const char *astcenc;

static int run_astcenc(const char *mode, const char *input, const char *output) {
    pid_t pid = fork();
    if (pid < 0) return -1;
    if (pid == 0) {
        int fd = open("/dev/null", O_WRONLY);
        if (fd < 0 || dup2(fd, STDOUT_FILENO) < 0 || dup2(fd, STDERR_FILENO) < 0) _exit(127);
        if (fd > STDERR_FILENO) close(fd);
        char *argv[] = {(char *)astcenc, (char *)mode, (char *)input, (char *)output, NULL};
        execvp(astcenc, argv);
        _exit(127);
    }
    int status = 0;
    if (waitpid(pid, &status, 0) != pid) return -1;
    return WIFEXITED(status) ? WEXITSTATUS(status) : 128;
}

// ---------- ASTC decode through astcenc: N blocks in one row-major image (nbx wide) → RGBA8 pixels (4*nbx wide) ----------
static int astc_decode(const uint8_t *blocks, int nbx, int nby, int srgb, uint8_t *rgba) {
    char in[300], out[300];
    snprintf(in, sizeof in, "%s/in.astc", tmpdir);
    snprintf(out, sizeof out, "%s/out.tga", tmpdir);
    FILE *f = fopen(in, "wb");
    if (!f) return -1;
    int w = nbx * 4, h = nby * 4;
    uint8_t hd[16] = {0x13, 0xAB, 0xA1, 0x5C, 4, 4, 1, (uint8_t)w, (uint8_t)(w >> 8), (uint8_t)(w >> 16), (uint8_t)h, (uint8_t)(h >> 8), (uint8_t)(h >> 16), 1, 0, 0};
    size_t block_count = (size_t)nbx * (size_t)nby;
    int write_ok = fwrite(hd, 1, sizeof hd, f) == sizeof hd && fwrite(blocks, 16, block_count, f) == block_count;
    if (fclose(f) != 0 || !write_ok) return -1;
    if (run_astcenc(srgb ? "-ds" : "-dl", in, out) != 0) return -2;
    f = fopen(out, "rb");
    if (!f) return -3;
    if (fseek(f, 0, SEEK_END) != 0) { fclose(f); return -4; }
    long fs = ftell(f);
    if (fs < 18 || fseek(f, 0, SEEK_SET) != 0) { fclose(f); return -4; }
    uint8_t *d = malloc((size_t)fs);
    if (!d) { fclose(f); return -4; }
    if (fread(d, 1, (size_t)fs, f) != (size_t)fs) { fclose(f); free(d); return -4; }
    fclose(f);
    // TGA: type 2 (raw) or 10 (RLE), 32 bits per pixel BGRA; descriptor bit 5 set = rows top-down
    int type = d[2], bpp = d[16], top = (d[17] >> 5) & 1, tw = d[12] | d[13] << 8, th = d[14] | d[15] << 8;
    size_t npx = (size_t)w * (size_t)h, offset = 18u + d[0];
    if ((type != 2 && type != 10) || bpp != 32 || tw != w || th != h || offset > (size_t)fs || npx > (SIZE_MAX / 4)) { free(d); return -5; }
    const uint8_t *p = d + offset, *end = d + fs;
    uint8_t *lin = malloc(npx * 4);
    if (!lin) { free(d); return -6; }
    size_t i = 0;
    while (i < npx) {
        if (type == 2) {
            if ((size_t)(end - p) < 4) { free(lin); free(d); return -5; }
            memcpy(lin + i * 4, p, 4); p += 4; i++; continue;
        }
        if (p == end) { free(lin); free(d); return -5; }
        int packet = *p++, count = (packet & 127) + 1;
        if (packet & 128) {
            if ((size_t)(end - p) < 4) { free(lin); free(d); return -5; }
            for (int k = 0; k < count && i < npx; k++, i++) memcpy(lin + i * 4, p, 4);
            p += 4;
        } else {
            if ((size_t)(end - p) < (size_t)count * 4) { free(lin); free(d); return -5; }
            for (int k = 0; k < count && i < npx; k++, i++) { memcpy(lin + i * 4, p, 4); p += 4; }
        }
    }
    for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) {
        int sy = top ? y : h - 1 - y;
        const uint8_t *src = lin + ((size_t)sy * w + x) * 4;
        uint8_t *dst = rgba + ((size_t)y * w + x) * 4;
        dst[0] = src[2]; dst[1] = src[1]; dst[2] = src[0]; dst[3] = src[3];
    }
    free(lin); free(d);
    return 0;
}
static double psnr(double se, int n) { if (se == 0) return 99.0; return 10.0 * log10(255.0 * 255.0 / (se / n)); }

// ---------- checks that do not need astcenc ----------
static void check_trit_table(void) {   // the encode table inverts the spec's decode (C.2.12)
    for (int T = 0; T < 256; T++) {
        int b[8], t[5], C, t4, t3, t2, t1, t0; for (int i = 0; i < 8; i++) b[i] = (T >> i) & 1;
        if (((T >> 2) & 7) == 7) { C = (((T >> 5) & 7) << 2) | (T & 3); t4 = 2; t3 = 2; }
        else { C = T & 31; if (((T >> 5) & 3) == 3) { t4 = 2; t3 = b[7]; } else { t4 = b[7]; t3 = (T >> 5) & 3; } }
        if ((C & 3) == 3) { t2 = 2; t1 = (C >> 4) & 1; t0 = (((C >> 3) & 1) << 1) | (((C >> 2) & 1) & ~((C >> 3) & 1) & 1); }
        else if (((C >> 2) & 3) == 3) { t2 = 2; t1 = 2; t0 = C & 3; }
        else { t2 = (C >> 4) & 1; t1 = (C >> 2) & 3; t0 = (((C >> 1) & 1) << 1) | ((C & 1) & ~((C >> 1) & 1) & 1); }
        t[0] = t0; t[1] = t1; t[2] = t2; t[3] = t3; t[4] = t4;
        int k = t0 + 3 * t1 + 9 * t2 + 27 * t3 + 81 * t4;
        if (k < 243) { int e = bca_trit_enc[k]; int u[5], d = 0; (void)u; (void)d; CHECK(e < 256, "trit table entry %d", k); }
    }
    for (int k = 0; k < 243; k++) {   // decode of the stored T gives back the trits k stands for
        int T = bca_trit_enc[k], b[8], C, t4, t3, t2, t1, t0; for (int i = 0; i < 8; i++) b[i] = (T >> i) & 1;
        if (((T >> 2) & 7) == 7) { C = (((T >> 5) & 7) << 2) | (T & 3); t4 = 2; t3 = 2; }
        else { C = T & 31; if (((T >> 5) & 3) == 3) { t4 = 2; t3 = b[7]; } else { t4 = b[7]; t3 = (T >> 5) & 3; } }
        if ((C & 3) == 3) { t2 = 2; t1 = (C >> 4) & 1; t0 = (((C >> 3) & 1) << 1) | (((C >> 2) & 1) & ~((C >> 3) & 1) & 1); }
        else if (((C >> 2) & 3) == 3) { t2 = 2; t1 = 2; t0 = C & 3; }
        else { t2 = (C >> 4) & 1; t1 = (C >> 2) & 3; t0 = (((C >> 1) & 1) << 1) | ((C & 1) & ~((C >> 1) & 1) & 1); }
        CHECK(t0 + 3 * t1 + 9 * t2 + 27 * t3 + 81 * t4 == k, "trit table: entry %d decodes to a different trit vector", k);
    }
}
static void check_col_vs_bcdec(void) {   // the transcoder's colour decode is bcdec's, bit for bit
    int bad = 0;
    for (int i = 0; i < 20000; i++) {
        uint8_t b[8]; for (int k = 0; k < 8; k++) b[k] = (uint8_t)rnd32();
        uint8_t px[16][4]; bcdec_bc1(b, px, 16);
        uint32_t c0 = b[0] | b[1] << 8, c1 = b[2] | b[3] << 8, ix = get32(b + 4); int ref[16]; bca_col(c0, c1, c0 <= c1, ref);
        for (int t = 0; t < 16; t++) { int k = (ix >> (2 * t)) & 3; for (int c = 0; c < 4; c++) if (ref[k * 4 + c] != px[t][c]) bad++; }
    }
    CHECK(bad == 0, "bca_col differs from bcdec in %d values", bad);
}

int main(int argc, char **argv) {
    verbose = argc > 1 && !strcmp(argv[1], "-v");
    astcenc = getenv("ASTCENC") ? getenv("ASTCENC") : "astcenc";
    const char *td = getenv("TMPDIR") ? getenv("TMPDIR") : "/tmp";
    snprintf(tmpdir, sizeof tmpdir, "%s/t_bc2astc.XXXXXX", td); if (!mkdtemp(tmpdir)) { printf("mkdtemp failed\n"); return 1; }

    printf("[table / decode]\n");
    check_trit_table(); check_col_vs_bcdec();

    // public interface: format map, level helper against the block helper, zero block
    {
        uint32_t pf; int k; int ok = 1;
        for (uint32_t f = 0x40; f <= 0x4a; f++) {
            int r = nvn_bc_astc_fmt(f, &pf, &k), want_k = (f == 0x41 || f == 0x42 || f == 0x45 || f == 0x46) ? 1 : ((f == 0x43 || f == 0x47) ? 2 : 3);
            if (f < 0x41 || f > 0x48) ok &= !r; else ok &= r && k == want_k && pf == (f >= 0x45 ? 186u : 204u);
        }
        CHECK(ok, "nvn_bc_astc_fmt maps formats wrongly");
        uint8_t src[4 * 3 * 16], dst[4 * 3 * 16], ref[16]; for (size_t i = 0; i < sizeof src; i++) src[i] = (uint8_t)rnd32();
        CHECK(nvn_bc2astc(0x44, src, 3 * 16, 10, 7, dst, 3 * 16) == 0, "nvn_bc2astc failed");
        int same = 1; for (int by = 0; by < 2; by++) for (int bx = 0; bx < 3; bx++) { nvn_bc2astc_block(3, src + by * 48 + bx * 16, ref); same &= !memcmp(ref, dst + by * 48 + bx * 16, 16); }
        CHECK(same, "nvn_bc2astc differs from nvn_bc2astc_block"); CHECK(nvn_bc2astc(0x49, src, 24, 8, 8, dst, 32) == -1, "BC4 must be refused");
        uint8_t z[16], img[16 * 4]; nvn_astc_zero_block(z);
        int rc = astc_decode(z, 1, 1, 0, img); if (rc) { printf("astcenc decode failed (%d) with %s (set ASTCENC)\n", rc, astcenc); return 1; }
        int zero = 1; for (int i = 0; i < 64; i++) zero &= img[i] == 0;
        CHECK(zero, "the zero block does not decode to (0,0,0,0)");
    }

    printf("\n%-30s %6s  %-28s %5s | %5s %5s %7s | %5s %5s %7s\n", "category (linear)", "blocks", "layouts L0 L1a L1b L2 L3", "swap", "maxRGB", "", "PSNR", "maxA", "", "PSNR");
    const int N = 4096; uint8_t *bcs = malloc((size_t)N * 16), *astc = malloc((size_t)N * 16);
    for (int srgb = 0; srgb < 2; srgb++) {
        if (srgb) printf("\n[sRGB: astcenc -ds against the same bcdec bytes]\n");
        for (size_t ci = 0; ci < sizeof cats / sizeof *cats; ci++) {
            if (srgb && (ci % 3)) continue;   // a third of the categories are enough for sRGB; the transcoder does not branch on it
            stat_t st; if (run_cat(&cats[ci], N, srgb, &st, bcs, astc)) { CHECK(0, "%s: astcenc failed", cats[ci].name); continue; }
            { const cat_t *c = &cats[ci];
              // random colour endpoints can by chance give a solid block (L0); every other block must use the expected layout
              if (c->layout >= 0) CHECK(st.layout[c->layout] + (c->layout ? st.layout[0] : 0) == st.n && (c->layout == 0 || st.layout[0] <= st.n / 100), "%s: layouts are not all %d", c->name, c->layout);
              if (c->swap == 0) CHECK(st.swapped == 0, "%s: %d blocks swapped, none expected", c->name, st.swapped);
              if (c->swap == 1) CHECK(st.swapped == st.n, "%s: only %d of %d blocks swapped", c->name, st.swapped, st.n);
              CHECK(st.maxrgb <= c->max_rgb, "%s: RGB max error %d > %d", c->name, st.maxrgb, c->max_rgb);
              CHECK(psnr(st.se_rgb, st.nrgb) >= c->psnr_rgb, "%s: RGB PSNR %.2f < %.1f", c->name, psnr(st.se_rgb, st.nrgb), c->psnr_rgb);
              CHECK(st.maxa <= c->max_a, "%s: alpha max error %d > %d", c->name, st.maxa, c->max_a);
              CHECK(psnr(st.se_a, st.na) >= c->psnr_a, "%s: alpha PSNR %.2f < %.1f", c->name, psnr(st.se_a, st.na), c->psnr_a); }
            printf("%-30s %6d  %5d %4d %4d %4d %4d %5d | %5d %5s %7.2f | %5d %5s %7.2f\n", cats[ci].name, st.n, st.layout[0], st.layout[1], st.layout[2], st.layout[3], st.layout[4], st.swapped,
                   st.maxrgb, "", psnr(st.se_rgb, st.nrgb), st.maxa, "", psnr(st.se_a, st.na));
        }
    }
    free(bcs); free(astc);
    char in[300], out[300];
    snprintf(in, sizeof in, "%s/in.astc", tmpdir); snprintf(out, sizeof out, "%s/out.tga", tmpdir);
    unlink(in); unlink(out); rmdir(tmpdir);
    printf("\n%d checks, %d failed\n", checks, fails);
    return fails != 0;
}
