# avotrans

avotrans는 Rust 소스 코드(`.rs`)를 Avocet 코드(`.avo`)로 변환하는 도구를 개발하는 프로젝트입니다. 변환 도구 자체도 Avocet 언어로 구현합니다.

## 현재 상태

예제 프로그램은 1부터 100까지의 합인 `5050`을 출력합니다. `avotrans_syntax.convert_rust(source)`는 지원 범위의 Rust 소스를 받아 Avocet 코드 또는 소스 진단을 반환합니다. 변환기를 파일에 연결하는 CLI는 개발 예정입니다.

## 실행 및 테스트

Windows용 Avocet 컴파일러는 `avocet/avocet.exe`에 있습니다. 프로젝트 루트에서 PowerShell로 다음 명령을 실행합니다.

```powershell
.\avocet\avocet.exe run
.\avocet\avocet.exe test
.\avocet\avocet.exe test --package avotrans_syntax
```

`test`는 워크스페이스 전체를 검사합니다. `--package avotrans_syntax`는 렉서·파서 테스트만 실행합니다. Linux에서 Avocet이 PATH에 있으면 같은 명령을 `avocet`으로 실행합니다.

## 프로젝트 구성

| 경로 | 용도 |
| --- | --- |
| `src/main.avo` | `avotrans` 실행 패키지의 진입점과 예제 테스트 |
| `packages/syntax/src/lib.avo` | 렉서, 파서, 타입 분석, Avocet 코드 생성, 소스 진단과 인라인 테스트 |
| `packages/unicode/src/lib.avo` | Rust 식별자의 유니코드 정규화 |
| `Avocet.toml` | 워크스페이스 구성과 로컬 패키지 의존성 |
| `avocet/` | 로컬 Avocet 컴파일 환경 |
| `docs/spec/` | Avocet 언어 명세와 문법 참고 자료 |
