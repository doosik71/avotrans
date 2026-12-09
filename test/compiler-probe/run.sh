#!/usr/bin/env bash
set -euo pipefail
shopt -s nullglob dotglob

probe_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
repository=$(cd -- "$probe_dir/../.." && pwd -P)

fail() {
    printf '%s\n' "$*" >&2
    exit 1
}

find_tool() {
    local program
    program=$(type -P -- "$1") || fail "$1 was not found on PATH."
    if [[ $program != /* ]]; then
        program=$PWD/$program
    fi
    printf '%s\n' "$program"
}

if [[ -x $repository/avocet/avocet ]]; then
    avocet=$repository/avocet/avocet
else
    avocet=$(find_tool avocet)
fi
rustc=$(find_tool rustc)
cc=$(find_tool cc)
ar=$(find_tool ar)

mkdir -p -- "$repository/target/compiler-probe-runs"
run_root=$(mktemp -d -- "$repository/target/compiler-probe-runs/XXXXXXXXXX")
printf 'Artifacts: %s\n' "$run_root"
cd -- "$run_root"

capture_probe() {
    local name=$1
    shift
    "$@" >"$name.stdout" 2>"$name.stderr"
}

run_probe() {
    local name=$1 expected_exit=$2 status=0
    shift 2
    capture_probe "$name" "$@" || status=$?
    if [[ $expected_exit == nonzero ]]; then
        if (( status != 0 )); then
            return
        fi
    elif (( status == expected_exit )); then
        return
    fi

    printf '%s returned %s, expected %s.\n' "$name" "$status" "$expected_exit" >&2
    cat -- "$name.stdout" "$name.stderr" >&2
    exit 1
}

assert_content() {
    local file=$1 expected=$2
    if ! printf '%s' "$expected" | cmp -s -- - "$file"; then
        printf '%s differed.\nExpected: [%s]\nActual: [' "$file" "$expected" >&2
        cat -- "$file" >&2
        printf ']\n' >&2
        exit 1
    fi
}

assert_diagnostic() {
    local name=$1 expected
    shift
    for expected in "$@"; do
        if grep -Fq -- "$expected" "$name.stdout" "$name.stderr"; then
            return
        fi
    done
    printf '%s did not report any of the expected diagnostics (%s).\n' "$name" "$*" >&2
    cat -- "$name.stdout" "$name.stderr" >&2
    exit 1
}

assert_no_temps() {
    local directory=$1
    local temporary_files=("$directory"/*.tmp)
    if (( ${#temporary_files[@]} != 0 )); then
        fail "Temporary files remain in $directory."
    fi
}

run_probe avocet-version 0 "$avocet" --version
run_probe rustc-version 0 "$rustc" --version
cat -- avocet-version.stdout rustc-version.stdout

run_probe rust-build 0 "$rustc" --edition=2021 "$probe_dir/semantics/semantics.rs" -o rust
run_probe avocet-build 0 "$avocet" build "$probe_dir/semantics/semantics.avo" -o semantics
run_probe rust-output 0 ./rust
run_probe avocet-output 0 ./semantics
cmp -- rust-output.stdout avocet-output.stdout || fail 'Rust and Avocet stdout differed.'
if capture_probe direct-minimum "$avocet" build "$probe_dir/semantics/min_i64_direct.avo" -o direct-minimum; then
    run_probe direct-minimum-output 0 ./direct-minimum
    assert_content direct-minimum-output.stdout $'-9223372036854775808\n'
else
    assert_diagnostic direct-minimum '9223372036854775808'
fi
run_probe zero-escape-build 0 "$avocet" build "$probe_dir/semantics/zero_escape.avo" -o zero-escape
run_probe zero-escape 0 ./zero-escape
if ! printf 'a\000b\n' | cmp -s -- - zero-escape.stdout; then
    assert_content zero-escape.stdout $'a\\x00b\n'
fi
printf 'PASS semantics\n'

source_path='한글 입력.rs'
output_path='한글 출력.avo'
temporary_path='한글 임시.tmp'
printf '가\r\n나\n끝' >"$source_path"
for case_name in fs-new fs-existing; do
    if [[ $case_name == fs-existing ]]; then
        printf 'sentinel' >"$output_path"
    fi
    run_probe "$case_name" 0 "$avocet" run "$probe_dir/fs/fs.avo"
    assert_content "$case_name.stdout" $'true\nwrite ok\nrename ok\nfalse\ntrue\ntrue\n'
    cmp -- "$source_path" "$output_path" || fail "$case_name output bytes differed."
    [[ ! -e $temporary_path && ! -L $temporary_path ]] || fail "Temporary path remains after $case_name."
done
printf 'PASS filesystem\n'

run_probe single-module nonzero "$avocet" run "$probe_dir/modules/single/modules.avo"
assert_diagnostic single-module "Undefined symbol 'helper'" "Module 'helper' cannot be resolved in a single-file build"
for package in module-app module-helper; do
    mkdir -- "$package"
    cp -R -- "$probe_dir/modules/$package/Avocet.toml" "$probe_dir/modules/$package/src" "$package/"
done
run_probe package-module 0 "$avocet" run "$run_root/module-app"
assert_content package-module.stdout $'17\n'
printf 'PASS modules\n'

if capture_probe cli-builtins "$avocet" check "$probe_dir/cli/builtin_cli.avo"; then
    run_probe cli-builtins-build 0 "$avocet" build "$probe_dir/cli/builtin_cli.avo" -o cli-builtins
    run_probe cli-builtins-output 23 ./cli-builtins '한글 입력.rs' '다른 출력.avo'
    assert_content cli-builtins-output.stderr $'diagnostic\n'
else
    for module in env io process; do
        assert_diagnostic cli-builtins "Undefined symbol '$module'"
    done
fi
run_probe cli-params nonzero "$avocet" build "$probe_dir/cli/native_cli.avo" -o cli-native
assert_diagnostic cli-params 'must not take parameters'
run_probe exit-code-build 0 "$avocet" build "$probe_dir/cli/return_code.avo" -o return-code
run_probe exit-code 23 ./return-code

run_probe ffi-compile 0 "$cc" -c "$probe_dir/cli/cli_probe_linux.c" -o cli-probe.o
run_probe ffi-library 0 "$ar" rcs libcli_probe.a cli-probe.o
run_probe ffi-link 0 "$avocet" build "$probe_dir/cli/cli_ffi.avo" -I "$probe_dir/cli" -l cli_probe -L . -o cli-ffi
run_probe ffi-echo 0 ./cli-ffi echo '한글 입력.rs' '다른 출력.avo'
assert_content ffi-echo.stdout $'echo|한글 입력.rs|다른 출력.avo\n'
assert_content ffi-echo.stderr ''
run_probe ffi-missing 2 ./cli-ffi

output_directory="$run_root/한글 디렉터리"
mkdir -- "$output_directory"
destination="$output_directory/한글 결과.avo"
run_probe ffi-new 0 ./cli-ffi move "$output_directory" "$destination"
assert_content ffi-new.stdout $'moved\n'
assert_content ffi-new.stderr ''
assert_content "$destination" $'새 내용\n'
assert_no_temps "$output_directory"
printf 'sentinel' >"$destination"
run_probe ffi-existing 23 ./cli-ffi move "$output_directory" "$destination"
assert_content ffi-existing.stdout ''
assert_content ffi-existing.stderr $'이동 실패 17\n' # Linux EEXIST
assert_content "$destination" 'sentinel'
assert_no_temps "$output_directory"
printf 'PASS Linux CLI and C FFI\n'
