"""Builds everything from C with the bundled Zig compiler.

    python build.py                 all targets
    python build.py win web         only these
Targets: win (trainer for this PC), pi5, kaggle (static Linux trainers), web (WebAssembly engine), test (DLL for tests/)

The simulation (engine/) is compiled with -ffp-contract=off so that it gives bit-identical results everywhere.
"""
import concurrent.futures as cf, glob, os, subprocess, sys, time

ROOT = os.path.dirname(os.path.abspath(__file__))
ZIG = os.path.join(ROOT, "tools", "zig", "zig-x86_64-windows-0.17.1", "zig.exe")
ENV = dict(os.environ, ZIG_GLOBAL_CACHE_DIR=os.path.join(ROOT, "tools", "zig-cache"), ZIG_LOCAL_CACHE_DIR=os.path.join(ROOT, "tools", "zig-cache"))
WARN = ["-Wall", "-Wextra", "-Wno-unused-parameter", "-std=gnu11"]
SIM = ["-O3", "-ffp-contract=off", "-fno-fast-math"]
LEARN = ["-O3", "-ffp-contract=fast"]
TARGETS = {
    "win": dict(flags=["-target", "x86_64-windows-gnu", "-mcpu=x86_64_v3"], out="build/hamster.exe", trainer=True, link=[]),
    "pi5": dict(flags=["-target", "aarch64-linux-musl", "-mcpu=cortex_a76"], out="build/hamster-pi5", trainer=True, link=["-static", "-s"]),
    "kaggle": dict(flags=["-target", "x86_64-linux-musl", "-mcpu=x86_64_v3"], out="build/hamster-x64", trainer=True, link=["-static", "-s"]),
    "test": dict(flags=["-target", "x86_64-windows-gnu", "-mcpu=x86_64_v3", "-DHAMSTER_DLL"], out="build/engine_test.dll", trainer=False, link=["-shared"], extra=["tests/engine_shim.c"]),
    "arena": dict(flags=["-target", "x86_64-windows-gnu", "-mcpu=x86_64_v3"], out="build/arena.exe", trainer=True, link=[]),  # the same as win, for use while a training run keeps hamster.exe busy
    "web": dict(flags=["-target", "wasm32-freestanding", "-mcpu=generic+simd128+bulk_memory+nontrapping_fptoint", "-ffreestanding", "-Iengine/libc"], out="web/engine.wasm", trainer=False,
                link=["-nostdlib", "-Wl,--no-entry", "-Wl,--strip-all", "-Wl,-z,stack-size=262144"], extra=["engine/wasm.c"]),
}


def run(cmd):
    r = subprocess.run(cmd, cwd=ROOT, env=ENV, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("FAILED: " + " ".join(cmd[1:]) + "\n" + r.stdout + r.stderr)
    if r.stderr.strip():
        print(r.stderr.strip())


def compile_one(target, src):
    t = TARGETS[target]
    obj = f"build/obj/{target}/{src.replace('/', '_')[:-2]}.o"
    os.makedirs(os.path.join(ROOT, os.path.dirname(obj)), exist_ok=True)
    run([ZIG, "cc", *t["flags"], *WARN, *(LEARN if src.startswith("trainer/") else SIM), "-c", src, "-o", obj])
    return obj


def main(names):
    t0 = time.time()
    engine = [f"engine/{os.path.basename(p)}" for p in sorted(glob.glob(os.path.join(ROOT, "engine", "*.c"))) if not p.endswith("wasm.c")]
    trainer = [f"trainer/{os.path.basename(p)}" for p in sorted(glob.glob(os.path.join(ROOT, "trainer", "*.c")))]
    jobs = {n: engine + (trainer if TARGETS[n]["trainer"] else []) + TARGETS[n].get("extra", []) for n in names}
    with cf.ThreadPoolExecutor(8) as ex:
        objs = {n: [ex.submit(compile_one, n, s) for s in srcs] for n, srcs in jobs.items()}
        objs = {n: [f.result() for f in fs] for n, fs in objs.items()}
        links = {n: ex.submit(run, [ZIG, "cc", *TARGETS[n]["flags"], *TARGETS[n]["link"], *o, "-o", TARGETS[n]["out"]]) for n, o in objs.items()}
        for n, f in links.items():
            f.result()
            print(f"{n:7} {TARGETS[n]['out']}  {os.path.getsize(os.path.join(ROOT, TARGETS[n]['out'])) / 1024:.0f} KB")
    print(f"built in {time.time() - t0:.1f} s")


if __name__ == "__main__":
    os.makedirs(os.path.join(ROOT, "build"), exist_ok=True)
    main(sys.argv[1:] or [t for t in TARGETS if t != "arena"])
