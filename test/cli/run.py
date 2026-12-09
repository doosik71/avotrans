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


if __name__ == "__main__":
    avocet = avocet_path()
    rustc = shutil.which(f"rustc{EXE}")
    if rustc is None:
        sys.exit("rustc was not found on PATH.")
    rustc = Path(rustc).absolute()
    with TemporaryDirectory(prefix="avotrans-cli-") as directory:
        work = Path(directory)
        executable = work / f"avotrans{EXE}"
        subprocess.run([avocet, "build", "-o", executable], cwd=ROOT, check=True, timeout=60)
        run_tests(avocet, executable, work)
        print("PASS CLI integration")
        release = work / "release"
        release.mkdir()
        run_release_examples(avocet, rustc, executable, release)
        run_release_rejections(executable, release)
