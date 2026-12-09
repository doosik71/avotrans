# Avocet 컴파일러 기능 확인

[개발 계획서의 1단계](../../docs/development-plan.md#1단계-컴파일러-기능-확인-결과)를 재현하는 Windows 실험이다. Avocet `0.1.0-beta.3`과 Rust `1.99.1`에서 확인한 동작을 기준으로 삼는다.

## 실행

Windows x64 환경에 `avocet/avocet.exe`와 함께 제공된 런타임, PATH에 등록된 `rustc`, Visual Studio의 MSVC x64 빌드 도구와 Windows 10 또는 11 SDK가 필요하다. 스크립트가 Visual Studio Installer의 `vswhere`를 사용해 빌드 도구를 찾는다.

프로젝트 루트에서 실행한다.

```powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\test\compiler-probe\run.ps1
```

스크립트는 이 폴더의 실험 소스를 직접 사용한다. 실행할 때마다 `target/compiler-probe-runs/` 아래에 작업 폴더를 만들어 실행 파일, 테스트 데이터, 표준 출력과 표준 오류를 저장한다. 모듈 실험이 패키지 폴더에 생성하는 `Avocet.lock`과 `target/`은 `.gitignore`에 등록되어 있다. 실패하면 스크립트가 종료 코드나 실제 출력의 차이를 보고한다. 직접 표기한 `i64` 최솟값의 빌드 실패처럼 컴파일러 버전에 따라 바뀔 수 있는 동작도 검증에 포함한다.

| 폴더 | 검증 항목 |
| --- | --- |
| `semantics/` | Rust와 Avocet의 stdout 바이트 비교, 논리 단락 평가, 부호 있는 나눗셈과 나머지, 정수 경계값, 문자열과 줄바꿈 |
| `fs/` | 한글과 공백이 포함된 경로, UTF-8 파일 입출력, 없는 입력의 진단, `fs.rename`의 덮어쓰기 동작 |
| `modules/` | 옆 파일 직접 참조의 실패와 로컬 패키지 의존성 호출의 성공 |
| `cli/` | Avocet 진입점 제약, Windows 명령줄 인자, 종료 코드, 표준 오류 리디렉션, 기존 출력 파일 보호와 임시 파일 정리 |
