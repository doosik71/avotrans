import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "examples"
EXE = ".exe" if os.name == "nt" else ""


def avocet_path():
    bundled = ROOT / "avocet" / f"avocet{EXE}"
    if bundled.is_file():
        return bundled
    on_path = shutil.which(f"avocet{EXE}")
    if on_path is None:
        sys.exit("Avocet was not found in avocet/ or on PATH.")
    return Path(on_path).resolve()


def require_result(result, status, fragment=None):
    assert result.returncode == status, (result.args, result.returncode, result.stderr)
    assert result.stdout == b"", (result.args, result.stdout)
    if fragment is None:
        assert result.stderr == b"", (result.args, result.stderr)
    else:
        stderr = result.stderr.decode("utf-8")
        assert fragment in stderr, (result.args, stderr)


def normalize_newlines(data):
    return data.replace(b"\r\n", b"\n")


def run_release_examples(avocet, rustc, executable, work):
    sources = sorted(EXAMPLES.glob("*.rs"))
    assert sources, "No release examples found"
    for source in sources:
        case = work / source.stem
        case.mkdir()
        rust_binary = case / f"rust{EXE}"
        avocet_binary = case / f"translated{EXE}"
        output = case / "translated.avo"
        repeat = case / "repeat.avo"

        for destination in (output, repeat):
            result = subprocess.run(
                [executable, source, "-o", destination], cwd=case, capture_output=True, timeout=20,
            )
            require_result(result, 0)
        converted = output.read_bytes()
        assert converted == repeat.read_bytes(), (source.name, "conversion is not deterministic")
        expected_code = source.with_suffix(".expected.avo")
        if expected_code.is_file():
            assert converted == normalize_newlines(expected_code.read_bytes()), source.name

        subprocess.run([avocet, "check", output], cwd=case, check=True, timeout=60)
        subprocess.run([avocet, "build", output, "-o", avocet_binary], cwd=case, check=True, timeout=60)
        subprocess.run(
            [rustc, "--edition=2021", source, "-o", rust_binary], cwd=case, check=True, timeout=60,
        )
        reference = subprocess.run([rust_binary], cwd=case, capture_output=True, timeout=20)
        translated = subprocess.run([avocet_binary], cwd=case, capture_output=True, timeout=20)
        assert reference.returncode == translated.returncode == 0, (source.name, reference, translated)
        assert reference.stderr == translated.stderr == b"", (source.name, reference, translated)
        expected = normalize_newlines(source.with_suffix(".stdout").read_bytes())
        assert normalize_newlines(reference.stdout) == expected, (source.name, reference.stdout)
        assert normalize_newlines(translated.stdout) == expected, (source.name, translated.stdout)
        print(f"PASS {source.name}")


def run_release_rejections(executable, work):
    # Each case identifies the source and the first diagnostic the CLI must report.
    cases = [
        ("for_loop", "fn main() {\n    for i in 0..3 {}\n}\n", "2:5", "E_UNSUPPORTED", "`for`"),
        ("range", "fn main() {\n    let vals = 0..3;\n}\n", "2:17", "E_UNSUPPORTED", "`..`"),
        ("struct", "struct Point { x: i32 }\nfn main() {}\n", "1:1", "E_UNSUPPORTED", "`struct`"),
        ("enum", "enum Choice { Low, High }\nfn main() {}\n", "1:1", "E_UNSUPPORTED", "`enum`"),
        ("generic", "fn identity<T>(value: T) -> T { value }\nfn main() {}\n",
         "1:12", "E_UNSUPPORTED", "`<`"),
        ("reference", "fn show(value: &i32) {}\nfn main() {}\n", "1:16", "E_UNSUPPORTED", "`&`"),
        ("lifetime", "fn view<'a>(value: &'a i32) -> &'a i32 { value }\nfn main() {}\n",
         "1:8", "E_UNSUPPORTED", "`<`"),
        ("module", "mod helpers {}\nfn main() {}\n", "1:1", "E_UNSUPPORTED", "`mod`"),
        ("external_crate", "extern crate std as outside;\nfn main() {}\n",
         "1:1", "E_UNSUPPORTED", "`extern`"),
        ("unsafe_block", "fn main() {\n    unsafe {}\n}\n", "2:5", "E_UNSUPPORTED", "`unsafe`"),
        ("macro", 'fn main() {\n    eprintln!("other macro");\n}\n', "2:5", "E_UNSUPPORTED", "`eprintln`"),
        ("format", 'fn main() {\n    println!("{:?}", 1);\n}\n', "2:14", "E_UNSUPPORTED", '`"{:?}"`'),
        ("nul_output", 'fn main() {\n    println!("before\\0after");\n}\n',
         "2:14", "E_UNSUPPORTED", '`"before\\\\0after"`'),
        ("valued_if", "fn main() {\n    let x = if true { 1 } else { 2 };\n}\n",
         "2:13", "E_UNSUPPORTED", "`if`"),
        ("overflow", "fn main() {\n    let x: i32 = 2_147_483_648;\n}\n",
         "2:18", "E_TYPE", "`2_147_483_648`"),
        ("unclosed_block", "fn main() {\n", "2:1", "E_SYNTAX", "<end of file>"),
    ]
    for name, text, position, code, fragment in cases:
        source = work / f"{name}.rs"
        output = source.with_suffix(".avo")
        source.write_bytes(text.encode("utf-8"))
        result = subprocess.run(
            [executable, source.name, "-o", output.name], cwd=work, capture_output=True, timeout=20,
        )
        require_result(result, 1, f"{source.name}:{position}: [{code}]")
        assert fragment in result.stderr.decode("utf-8"), (source.name, result.stderr)
        assert not output.exists(), output
    assert not list(work.glob("*.tmp"))
    print(f"PASS {len(cases)} release rejection cases")


def run_tests(avocet, executable, work):
    source = Path("한글 폴더", "한글 입력.rs")
    result = source.with_name("한글 결과.avo")
    absent = source.with_name("생성되면 안 되는 결과.avo")
    (work / source.parent).mkdir()
    (work / source).write_bytes(
        b'fn main() { println!("{}", sum(100)); }\n'
        b'fn sum(n: i64) -> i64 {\n'
        b'    let mut i = 1; let mut total = 0;\n'
        b'    while i <= n { total += i; i += 1; }\n'
        b'    total\n}\n'
    )

    def cli(*args):
        return subprocess.run([executable, *args], cwd=work, capture_output=True, timeout=20)

    require_result(cli(), 2, "[E_ARGS]")
    require_result(cli(source, "-o"), 2, "[E_ARGS]")
    require_result(cli(source, "-o", ""), 2, "[E_ARGS]")
    require_result(cli(source, "-o", result), 0)
    subprocess.run([avocet, "check", result], cwd=work, check=True)
    generated = subprocess.run([avocet, "run", result], cwd=work, check=True, capture_output=True)
    assert generated.stdout.splitlines() == [b"5050"], generated.stdout
    sum_code = (work / result).read_bytes()
    require_result(cli(source, "-o", "root-result.avo"), 0)
    assert (work / "root-result.avo").read_bytes() == sum_code

    sentinel = b"existing output\r\n"
    (work / result).write_bytes(sentinel)
    require_result(cli(source, "-o", result), 1, "[E_OUTPUT_EXISTS]")
    assert (work / result).read_bytes() == sentinel

    require_result(cli(source.with_name("없는 입력.rs"), "-o", absent), 1, "[E_IO]")
    assert not (work / absent).exists()
    require_result(cli(source, "-o", Path("없는 폴더", "결과.avo")), 1, "[E_IO]")
    assert not (work / "없는 폴더").exists()

    malformed = source.with_name("잘못된 입력.rs")
    diagnostics = [
        (b"\xff", "[E_IO]"),
        ("fn main() {\r\n    let 한 = 1; for i in 0..한 {}\r\n}\r\n".encode(),
         f"{malformed}:2:16: [E_UNSUPPORTED] unsupported Rust syntax: for at `for`"),
        ("fn main() {\r\n    let 한 = 1;\r\n".encode(),
         f"{malformed}:3:1: [E_SYNTAX]"),
        ("fn main() {\r\n    let 한: bool = 1;\r\n}\r\n".encode(),
         f"{malformed}:2:19: [E_TYPE]"),
    ]
    for contents, diagnostic in diagnostics:
        (work / malformed).write_bytes(contents)
        require_result(cli(malformed, "-o", absent), 1, diagnostic)
        assert not (work / absent).exists()
        assert (work / result).read_bytes() == sentinel

    # The output name is invalid, but its parent can hold the reserved temporary file.
    before = set((work / source.parent).iterdir())
    require_result(cli(source, "-o", source.with_name("x" * 512 + ".avo")), 1, "[E_IO]")
    assert set((work / source.parent).iterdir()) == before

    if os.name != "nt":
        # A dangling symlink passes the existence check and must survive publication.
        (work / absent).symlink_to("missing.avo")
        require_result(cli(source, "-o", absent), 1, "[E_OUTPUT_EXISTS]")
        assert (work / absent).readlink() == Path("missing.avo")
        assert not (work / absent.parent / "missing.avo").exists()

    race_result = source.with_name("동시 실행.avo")
    alternate = source.with_name("다른 입력.rs")
    (work / alternate).write_bytes(b'fn main() { println!("second"); }\n')
    require_result(cli(alternate, "-o", "alternate-result.avo"), 0)
    choices = [(source, sum_code), (alternate, (work / "alternate-result.avo").read_bytes())]
    processes = []
    winners = []
    try:
        for contender, expected_code in choices * 4:
            process = subprocess.Popen(
                [executable, contender, "-o", race_result],
                cwd=work, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            )
            processes.append((process, expected_code))
        for process, expected_code in processes:
            stdout, stderr = process.communicate(timeout=20)
            completed = subprocess.CompletedProcess(process.args, process.returncode, stdout, stderr)
            if process.returncode == 0:
                require_result(completed, 0)
                winners.append(expected_code)
            else:
                require_result(completed, 1, "[E_OUTPUT_EXISTS]")
    finally:
        for process, _ in processes:
            if process.poll() is None:
                process.kill()
            process.communicate()
    assert len(winners) == 1
    assert (work / race_result).read_bytes() == winners[0]
    assert (work / result).read_bytes() == sentinel
    assert not list(work.rglob("*.tmp"))


def run_crate_tests(avocet, rustc, executable, work):
    def write(relative, contents):
        destination = work / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(contents, encoding="utf-8")
        return destination

    def cli(*args):
        return subprocess.run([executable, *args], cwd=work, capture_output=True, timeout=20)

    def compare(reference_binary, translated_package, expected):
        reference = subprocess.run([reference_binary], cwd=work, capture_output=True, timeout=20)
        translated = subprocess.run(
            [avocet, "run", translated_package], cwd=work, capture_output=True, timeout=60,
        )
        assert reference.returncode == translated.returncode == 0, (reference, translated)
        assert normalize_newlines(reference.stdout) == normalize_newlines(translated.stdout) == expected
        assert reference.stderr == translated.stderr == b"", (reference, translated)

    project = Path("한글 크레이트")
    manifest = write(project / "Cargo.toml", """
[package]
name = "sample"
version = "0.1.0"
edition = "2021"
[lib]
name = "math"
path = "core code/lib.rs"
[[bin]]
name = "report"
path = "core code/main.rs"
""")
    library = write(project / "core code/lib.rs", """mod private;
pub mod visible {
    pub fn step(value: i32) -> i32 { value + 2 }
    pub(crate) fn crate_only() -> i32 { 4 }
}
use crate::private as helpers;
pub use helpers::{step as increase};
pub fn direct(value: i32) -> i32 { visible::step(value) + self::visible::crate_only() }
""")
    write(project / "core code/private.rs", """mod deeper;
pub fn step(value: i32) -> i32 { deeper::offset() + value }
fn base() -> i32 { 1 }
""")
    write(project / "core code/private/deeper/mod.rs", """
pub(crate) fn offset() -> i32 { super::base() }
""")
    binary = write(project / "core code/main.rs", """mod private;
mod other {
    pub fn step(value: i32) -> i32 { value + 2 }
}
use private as alias;
fn main() {
    use other::step;
    println!("{}", alias::step(step(39)));
}
""")
    require_result(cli(manifest, "-o", "ambiguous"), 2, "select a Cargo target")
    assert not (work / "ambiguous").exists()
    require_result(cli("--bin", "report", manifest, "-o", "translated report"), 0)
    require_result(cli("--crate", binary, "-o", "translated again"), 0)
    require_result(cli("--bin", "report", manifest, "-o", "reported again"), 0)
    app = work / "translated report"
    assert (app / "src/main.avo").read_bytes() == (work / "translated again/src/main.avo").read_bytes()
    for relative in ("Avocet.toml", "src/main.avo"):
        assert (app / relative).read_bytes() == (work / "reported again" / relative).read_bytes()
    rust_app = work / f"reference-report{EXE}"
    subprocess.run([rustc, "--edition=2021", binary, "-o", rust_app], check=True, timeout=60)
    subprocess.run([avocet, "check", app], check=True, timeout=60)
    compare(rust_app, app, b"42\n")

    require_result(cli("--lib", manifest, "-o", "생성 라이브러리"), 0)
    lib = work / "생성 라이브러리"
    subprocess.run([avocet, "check", lib], check=True, timeout=60)
    rust_lib = work / "libmath.rlib"
    subprocess.run(
        [rustc, "--edition=2021", "--crate-name", "math", "--crate-type", "rlib", library, "-o", rust_lib],
        check=True, timeout=60,
    )
    rust_source = write(
        "caller.rs", 'fn main() { println!("{}", math::direct(35) + math::increase(0) + math::visible::step(0)); }\n',
    )
    rust_caller = work / f"rust-caller{EXE}"
    subprocess.run(
        [rustc, "--edition=2021", rust_source, "--extern", f"math={rust_lib}", "-o", rust_caller],
        check=True, timeout=60,
    )
    write("caller/Avocet.toml", """[package]
name = "caller"
version = "0.1.0"
edition = "2026"
[dependencies]
math = { path = "../생성 라이브러리" }
""")
    caller_source = write("caller/src/main.avo", """
use math
pub fn main() {
    print(math.direct(35) + math.increase(0) + math.visible__step(0))
}
""")
    compare(rust_caller, work / "caller", b"44\n")
    caller_source.write_text(
        "use math\npub fn main() { print(math.visible__crate_only()) }\n", encoding="utf-8",
    )
    private = subprocess.run([avocet, "check", work / "caller"], capture_output=True, timeout=60)
    assert private.returncode != 0 and b"visible__crate_only" in private.stderr + private.stdout, private

    standalone = write("single.rs", "pub fn twice(n: i64) -> i64 { n + n }\n")
    require_result(cli("--lib", standalone, "-o", "standalone"), 0)
    require_result(cli(standalone, "-o", "no-main.avo"), 1, "missing fn main()")
    subprocess.run([avocet, "check", work / "standalone"], check=True, timeout=60)
    aliased_entry = write("entry.rs", 'mod app { pub fn run() { println!("entry"); } }\nuse app::run as main;\n')
    require_result(cli("--crate", aliased_entry, "-o", "aliased-entry"), 0)
    rust_entry = work / f"rust-entry{EXE}"
    subprocess.run([rustc, "--edition=2021", aliased_entry, "-o", rust_entry], check=True, timeout=60)
    compare(rust_entry, work / "aliased-entry", b"entry\n")

    auto_manifest = write("defaults/Cargo.toml", '[package]\nname = "default_lib"\nedition = "2021"\n')
    write("defaults/src/lib.rs", "pub fn value() -> i32 { 4 }\n")
    require_result(cli(auto_manifest, "-o", "detected-package"), 0)
    assert (work / "detected-package/src/lib.avo").exists()
    write("defaults/src/bin/extra.rs", 'fn main() { println!("extra"); }\n')
    require_result(cli("--bin", "extra", auto_manifest, "-o", "auto-bin"), 0)
    assert (work / "auto-bin/src/main.avo").exists()

    # Rejections must identify the source of a declaration or reference.
    bad = write("bad/main.rs", "mod left;\nmod right;\nfn main() { left::read(); }\n")
    left_source = write("bad/left.rs", "pub fn read() { super::right::hidden(); }\n")
    rejected = work / "rejected"
    require_result(cli("--crate", bad, "-o", rejected), 1, "missing module 'right'")
    assert not rejected.exists()
    write("bad/right.rs", "fn hidden() {}\n")
    failed = cli("--crate", bad, "-o", rejected)
    require_result(failed, 1, f"{left_source}:1:31: [E_TYPE]")
    assert "is private" in failed.stderr.decode("utf-8")
    assert not rejected.exists()
    write("bad/right/mod.rs", "pub fn hidden() {}\n")
    require_result(cli("--crate", bad, "-o", rejected), 1, "ambiguous module 'right'")
    assert not rejected.exists()

    imports = write("imports.rs", """mod inner {
    pub(crate) use self::items::visible as internal;
    pub use self::internal as wider;
    mod items { pub fn visible() {} }
}
fn main() {}
""")
    require_result(cli("--crate", imports, "-o", rejected), 1, "broader visibility")
    assert not rejected.exists()
    cycle = write("cyclic.rs", "use first as second;\nuse second as first;\nfn main() {}\n")
    require_result(cli("--crate", cycle, "-o", rejected), 1, "cyclic import")
    assert not rejected.exists()
    (work / "protected").mkdir()
    require_result(cli("--crate", binary, "-o", "protected"), 1, "[E_OUTPUT_EXISTS]")
    assert not list((work / "protected").iterdir())
    if os.name != "nt":
        (work / "dangling").symlink_to("missing-package", target_is_directory=True)
        require_result(cli("--crate", binary, "-o", "dangling"), 1, "could not publish package")
        assert (work / "dangling").readlink() == Path("missing-package")
        assert not (work / "missing-package").exists()
    assert not list(work.rglob("*.tmp*"))
    print("PASS crate conversion and library API")


if __name__ == "__main__":
    avocet = avocet_path()
    rustc = shutil.which(f"rustc{EXE}")
    if rustc is None:
        sys.exit("rustc was not found on PATH.")
    rustc = Path(rustc).absolute()
    with TemporaryDirectory(prefix="avotrans-cli-") as directory:
        work = Path(directory)
        executable = work / f"avotrans{EXE}"
        subprocess.run(
            [sys.executable, ROOT / "tools/build.py", "--avocet", avocet, "-o", executable],
            cwd=ROOT, check=True, timeout=60,
        )
        run_tests(avocet, executable, work)
        print("PASS CLI integration")
        release = work / "release"
        release.mkdir()
        run_release_examples(avocet, rustc, executable, release)
        run_release_rejections(executable, release)
        crates = work / "crates"
        crates.mkdir()
        run_crate_tests(avocet, rustc, executable, crates)
