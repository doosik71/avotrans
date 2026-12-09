# avotrans

avotrans는 Rust 소스 코드(`.rs`)를 Avocet 코드(`.avo`)로 변환하는 도구를 개발하는 프로젝트입니다. 변환 도구 자체도 Avocet 언어로 구현합니다.

## 현재 상태

현재 예제 프로그램은 1부터 100까지의 합인 `5050`을 출력합니다. Rust 코드 변환 기능은 개발 예정입니다.

## 실행 및 테스트

Windows용 Avocet 컴파일러는 `avocet/avocet.exe`에 있습니다. 프로젝트 루트에서 PowerShell로 다음 명령을 실행합니다.

```powershell
.\avocet\avocet.exe run
.\avocet\avocet.exe run src/main.avo
.\avocet\avocet.exe test
.\avocet\avocet.exe test src/main.avo
```

## 프로젝트 구성

| 경로 | 용도 |
| --- | --- |
| `src/main.avo` | 프로그램 진입점과 테스트 |
| `Avocet.toml` | Avocet 패키지 설정 |
| `avocet/` | 로컬 Avocet 컴파일 환경 |
| `docs/spec/` | Avocet 언어 명세와 문법 참고 자료 |
