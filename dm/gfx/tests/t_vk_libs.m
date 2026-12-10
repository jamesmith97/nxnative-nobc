// A Vulkan game's shaders in several libraries (vk_shaders.metallib, vk_shaders.1.metallib, ...: vk_shaders.py links at most DM_VK_LIB_SHADERS to a library, because one link of 3,359 Godot
// shaders took 28 GB of memory): the layer loads every library of the folder and makes each function from the library that holds it (lib_of), also one with specialization constants.
//   · five tiny libraries are built with the Metal compiler, two functions in each of the first four and one in the last, and loaded through DM_MSL_DIR as the host does
//   · every function is found in its own library, the first library is g_lib, a name no library has resolves to nothing, and a gap in the numbering ends the search
#include "../vk/hle_vk.m"
#include <sys/stat.h>
#include <fcntl.h>
#include <sys/wait.h>
#include <unistd.h>
int dm_guest_as_contains(uintptr_t address) { (void)address; return 0; }
void *front_metal_layer(void) { return NULL; }
module_t *module_of(const void *p) { (void)p; return NULL; }
module_t *g_mod; int g_nmod;
void svc_thread_dump(void) {}
uint64_t now_ns(void) { return clock_gettime_nsec_np(CLOCK_UPTIME_RAW); }
void dm_vi_layer_crop(int c[4]) { c[0] = c[1] = c[2] = c[3] = 0; }
int dm_opmode(void) { return 1; }
static int checks, fails;
#define CHECK(c, ...) do { checks++; if (!(c)) { fails++; fprintf(stderr, "FAIL: " __VA_ARGS__); fputc('\n', stderr); } } while (0)

static int run(char *const argv[], const char *cwd, int quiet) {
    pid_t pid = fork();
    if (pid < 0) return -1;
    if (pid == 0) {
        if (cwd && chdir(cwd) != 0) _exit(127);
        if (quiet) {
            int fd = open("/dev/null", O_WRONLY);
            if (fd < 0 || dup2(fd, STDOUT_FILENO) < 0 || dup2(fd, STDERR_FILENO) < 0) _exit(127);
            if (fd > STDERR_FILENO) close(fd);
        }
        execvp(argv[0], argv);
        _exit(127);
    }
    int status = 0;
    if (waitpid(pid, &status, 0) != pid) return -1;
    return WIFEXITED(status) ? WEXITSTATUS(status) : 128;
}

int main(void) {
    char dir[] = "/tmp/t_vk_libs.XXXXXX"; if (!mkdtemp(dir)) { fprintf(stderr, "no temporary folder\n"); return 1; }
    char vk[1100]; snprintf(vk, sizeof vk, "%s/vk", dir); mkdir(vk, 0755);
    // library i holds vk_k<2i> and vk_k<2i+1> (the last one only vk_k8); the files go to <dir>/vk, a gap after number 4 (vk_shaders.6.metallib exists, .5 does not)
    for (int i = 0; i < 5; i++) {
        char src[1200]; snprintf(src, sizeof src, "%s/l%d.metal", dir, i); FILE *f = fopen(src, "w");
        if (!f) { perror("create Metal source"); return 1; }
        fprintf(f, "#include <metal_stdlib>\nusing namespace metal;\n");
        for (int k = 2 * i; k < 2 * i + 2 && k < 9; k++) fprintf(f, "vertex float4 vk_k%d(uint v [[vertex_id]]) { return float4(float(v + %d)); }\n", k, k);
        fclose(f);
        char nm[40]; if (i) snprintf(nm, sizeof nm, "vk_shaders.%d.metallib", i); else snprintf(nm, sizeof nm, "vk_shaders.metallib");
        char metal_src[32], metal_air[32], metal_lib[80];
        snprintf(metal_src, sizeof metal_src, "l%d.metal", i);
        snprintf(metal_air, sizeof metal_air, "l%d.air", i);
        snprintf(metal_lib, sizeof metal_lib, "vk/%s", nm);
        char *compile[] = {"xcrun", "-sdk", "macosx", "metal", "-c", metal_src, "-o", metal_air, NULL};
        char *link[] = {"xcrun", "-sdk", "macosx", "metallib", metal_air, "-o", metal_lib, NULL};
        int rc = run(compile, dir, 1);
        if (rc == 0) rc = run(link, dir, 1);
        CHECK(rc == 0, "library %d is built", i);
    }
    char *copy[] = {"cp", "vk_shaders.4.metallib", "vk_shaders.6.metallib", NULL};
    CHECK(run(copy, vk, 0) == 0, "library beyond the gap is copied");
    char table[1200]; snprintf(table, sizeof table, "%s/vk/vk_shaders.tsv", dir);
    FILE *tf = fopen(table, "w");
    CHECK(tf != NULL, "shader table is created");
    if (tf) { fputs("# test table\n", tf); fclose(tf); }
    setenv("DM_MSL_DIR", dir, 1);
    @autoreleasepool {
        dev_init();
        CHECK(g_lib != nil && g_nlibs == 5, "five libraries are loaded, the one past the gap is not (got %d)", g_nlibs);
        CHECK(g_fnlib.count == 9, "nine functions are known (got %lu)", (unsigned long)g_fnlib.count);
        for (int k = 0; k < 9; k++) {
            NSString *n = [NSString stringWithFormat:@"vk_k%d", k];
            id<MTLLibrary> l = lib_of(n);
            CHECK(l != nil && [l newFunctionWithName:n] != nil, "%s is made from the library that holds it", n.UTF8String);
            CHECK((k < 2) == (l == g_lib), "%s %s the first library", n.UTF8String, k < 2 ? "is in" : "is not in");
        }
        CHECK([lib_of(@"vk_k0") newFunctionWithName:@"vk_k8"] == nil, "a function is not found in another library");
        CHECK([lib_of(@"vk_nothing") newFunctionWithName:@"vk_nothing"] == nil, "a name no library has resolves to nothing");
    }
    char *remove[] = {"rm", "-rf", dir, NULL};
    CHECK(run(remove, NULL, 1) == 0, "temporary folder is removed");
    fprintf(stderr, "t_vk_libs: %d checks, %d failed\n", checks, fails);
    return fails != 0;
}
