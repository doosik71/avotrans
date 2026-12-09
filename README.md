# avotrans

avotrans는 Rust 소스 코드(`.rs`)를 Avocet 코드(`.avo`)로 변환하는 도구를 개발하는 프로젝트입니다. 변환 도구 자체도 Avocet 언어로 구현합니다.

## 빌드와 실행

Avocet 0.1.0-beta.3 빌드 중 `std.env.args`, `std.io.eprintln`, `std.fs.write_new`, `std.fs.rename_new`를 지원하는 빌드와 네이티브 링커가 필요합니다. Windows에서는 Python 3과 Avocet을 설치하고 프로젝트 루트에서 PowerShell로 실행합니다. 빌드 스크립트는 `avocet/avocet.exe` 또는 PATH에 있는 Avocet을 찾아 Windows용 파일 게시를 연결합니다.

```powershell
python .\tools\build.py
.\target\debug\avotrans.exe .\examples\sum.rs -o .\target\sum.avo
.\avocet\avocet.exe run .\target\sum.avo
```

Linux에서는 glibc 2.28 이상과 `renameat2(RENAME_NOREPLACE)`를 지원하는 커널 및 출력 파일시스템을 사용합니다. 프로젝트 루트에서 PATH에 있는 `avocet`으로 빌드합니다.

```sh
avocet build
./target/debug/avotrans examples/sum.rs -o target/sum.avo
avocet run target/sum.avo
```

합계 예제는 `5050`을 출력합니다. 상대 경로는 실행 디렉터리를 기준으로 해석하고, 공백이 포함된 경로는 따옴표로 감쌉니다. 출력 경로가 이미 있으면 보존하며, 다시 변환할 때는 새 출력 경로를 지정합니다.

변환기의 종료 코드는 성공 시 `0`, 파일이나 변환 오류 시 `1`, 인자 오류 시 `2`입니다. 소스 오류는 표준 오류에 파일, 줄과 열, 오류 코드와 해당 구문을 표시합니다.

## 지원 범위

UTF-8 Rust 2021 소스 또는 크레이트를 지원합니다. 실행 대상에는 인자와 반환값이 없는 `fn main()`이 필요합니다. 라이브러리에는 `main` 없이 공개 함수를 작성할 수 있습니다.

| 영역 | 지원 문법 | 실행 예제 |
| --- | --- | --- |
| 타입과 리터럴 | `i32`, `i64`, `bool`, 정수와 불리언 리터럴 | [정수 경계값](examples/integers.rs) |
| 함수 | 같은 크레이트의 자유 함수, 타입이 명시된 매개변수, 호출, `return`, 함수 끝 표현식 | [합계](examples/sum.rs), [제어 흐름](examples/control.rs) |
| 변수 | 초깃값이 있는 `let`·`let mut`, 타입 표기와 추론, 대입, 변수 가리기 | [정수 연산](examples/integers.rs), [제어 흐름](examples/control.rs) |
| 연산 | `+ - * / %`, 단항 `-`, 비교, `&&`, `\|\|`, `!`, 괄호 | [정수 연산](examples/integers.rs), [단락 평가](examples/control.rs) |
| 제어 흐름 | 문장으로 쓰인 `if`·`else`, `while`, 레이블 없는 `break`·`continue` | [중첩 반복문](examples/control.rs) |
| 출력 | `println!("문자열")`, 정수와 불리언을 출력하는 `println!("{}", 값)` | [문자열과 이스케이프](examples/strings.rs), [정수와 불리언](examples/integers.rs) |
| 주석 | `//`와 중첩 가능한 `/* … */` | [합계](examples/sum.rs), [문자열](examples/strings.rs) |

정수 연산의 결과가 타입 범위에 있고 제수가 0이 아닌 경우에 Rust와 같은 동작을 보장합니다. `for`와 범위, 값을 반환하는 `if`, 구조체·열거형, 제네릭, 참조·수명, 외부 크레이트, `unsafe`, 위 두 형태 이외의 매크로에는 미지원 진단을 반환합니다. [첫 배포의 문법 기준과 후속 계획](docs/development-plan.md#첫-배포의-지원-범위)

### 라이브러리와 다중 파일 변환

```sh
./target/debug/avotrans --crate src/main.rs -o target/converted-app
./target/debug/avotrans --lib src/lib.rs -o target/converted-lib
./target/debug/avotrans --bin report Cargo.toml -o target/converted-report
./target/debug/avotrans --lib Cargo.toml -o target/converted-cargo-lib
avocet run target/converted-app
```

프로젝트 변환의 `-o`에는 부모 디렉터리가 있는 새 경로를 지정합니다. 출력은 `Avocet.toml`과 `src/main.avo` 또는 `src/lib.avo`입니다. `Cargo.toml`에 대상이 하나면 옵션 없이 선택할 수 있고, 여러 개면 `--lib` 또는 `--bin NAME`으로 선택합니다. 매니페스트는 Rust 2021 패키지의 일반적인 기본 경로, `[lib]`, `[[bin]]`, 직접 지정한 대상 경로를 지원합니다.

인라인 `mod`와 파일 모듈 `name.rs`·`name/mod.rs`, `crate`·`self`·`super` 경로, 명시적 `use`와 별칭·그룹, `pub`·`pub(crate)`·`pub use`를 지원합니다. `#[path]`, 와일드카드 가져오기, Cargo 빌드 스크립트와 피처 선택은 후속 범위입니다.

생성된 라이브러리는 Avocet 패키지에 로컬 `path` 의존성으로 연결합니다. 패키지 이름은 생성된 `Avocet.toml`에서 확인할 수 있습니다. 루트의 공개 함수와 재내보낸 이름은 그대로 호출할 수 있고, 공개 모듈의 함수는 `module__function` 형태로 호출합니다. 예약어나 같은 이름으로 충돌하면 생성 소스에 접두사나 번호가 붙은 공개 이름이 표시됩니다.

## 테스트

`avocet test`는 Linux에서 워크스페이스 전체를 검사합니다. Windows에서는 `python tools/build.py --test`를 사용합니다. 구문·변환 라이브러리만 검사하려면 테스트 명령에 `--package avotrans_syntax`를 추가합니다.

종단 간 테스트는 Python 3과 PATH에 등록된 `rustc`를 사용합니다. Windows에서는 `python test/cli/run.py`, Linux에서는 `python3 test/cli/run.py`로 실행합니다. 네이티브 변환기로 각 예제를 두 번 변환하고, 생성 코드의 `avocet check` 통과와 바이트 일치 여부를 확인합니다. Rust와 생성한 Avocet 프로그램의 표준 출력 및 종료 코드를 비교하고, 표준 출력은 각 `*.stdout` 파일과도 대조합니다. 합계의 기대 변환 결과는 [sum.expected.avo](examples/sum.expected.avo)에 있습니다.

이 테스트는 다중 파일 크레이트와 별도 라이브러리 호출자의 동작, 가시성·모듈 오류의 위치, 한글 경로, 기존 출력 보존, 임시 파일 정리도 검사합니다.

## 프로젝트 구성

| 경로 | 용도 |
| --- | --- |
| `src/main.avo` | CLI 진입점, 파일 입출력, 종료 코드와 진단 출력 |
| `packages/syntax/src/lib.avo` | 렉서, 파서, 타입 분석, Avocet 코드 생성, 소스 진단과 인라인 테스트 |
| `packages/unicode/src/lib.avo` | Rust 식별자의 유니코드 정규화 |
| `packages/cargo/src/lib.avo` | Cargo 매니페스트에서 변환 대상 선택 |
| `packages/platform/`, `tools/build.py` | Linux와 Windows의 패키지 게시 및 네이티브 빌드 |
| `Avocet.toml` | 워크스페이스 구성과 로컬 패키지 의존성 |
| `examples/` | Rust 입력, 기대 표준 출력, 합계의 기대 Avocet 소스 |
| `test/cli/run.py` | CLI 통합 및 배포 예제의 종단 간 테스트 |
| `avocet/` | 로컬 Avocet 컴파일 환경 |
| `docs/spec/` | Avocet 언어 명세와 문법 참고 자료 |
