# Git 변경 설명 도우미

코드를 수정한 뒤 프로젝트 루트에서 `python3 main.py all`을 실행하면 변경 요약, 커밋 메시지, PR 제목과 본문을 한국어로 출력합니다. 초안은 현재 작업 트리와 스테이징 영역을 기준으로 작성됩니다. 출력을 검토해 커밋이나 PR 작성창에 복사하세요.

## 설치와 첫 실행

Python 3.10 이상과 Git이 필요합니다. Python 표준 라이브러리만 사용하므로 패키지 설치 단계는 없습니다. 저장소를 내려받고 터미널에서 저장소 루트로 이동하세요.

```sh
python3 --version
git --version
python3 main.py --help
```

`main.py`와 같은 폴더에 `.env`를 두고, `AI_API_KEY=` 뒤에 Codyssey 콘솔에서 발급받은 키를 입력하세요. 처음 클론했다면 아래 명령으로 빈 설정 파일을 준비합니다.

```sh
cp -n .env.example .env
```

```dotenv
AI_API_KEY=여기에_발급받은_키_입력
```

다른 Git 프로젝트에서 도우미를 실행해도 같은 파일을 사용합니다. 셸에 이미 설정한 `AI_API_KEY`가 있으면 그 값이 우선합니다. Codyssey 채팅 모델은 이 키 하나로 선택할 수 있습니다. 실제 `.env`는 Git에서 제외되고, 안전 모드를 꺼도 diff 수집에서 제외됩니다.

실제 변경이 있는 Git 프로젝트 루트에서 실행하세요. 처음 내려받은 깨끗한 저장소에서는 `변경 사항이 없습니다.`가 정상 결과입니다. 아래 예시는 임시 저장소에서 소스 파일을 건드리지 않고 전체 흐름을 확인합니다. 도우미 저장소 루트에서 같은 터미널에 순서대로 입력하세요.

```sh
GENERATOR="$PWD/main.py"
DEMO_DIR=$(mktemp -d)
git -C "$DEMO_DIR" init -q
cd "$DEMO_DIR"
printf '실행 방법은 python3 main.py --help에서 확인하세요.\n' > USAGE.md
python3 "$GENERATOR" all --preview
python3 "$GENERATOR" all --reason '처음 사용하는 사람에게 CLI 도움말 위치를 안내한다'
```

## 명령과 옵션

아래 명령은 도우미 저장소에서 실행하는 예입니다. 다른 저장소에서는 그 루트에서 `main.py`의 절대 경로를 사용하세요.

```sh
python3 main.py commit
python3 main.py pr --reason '빈 입력에서 발생하는 오류를 고친다'
python3 main.py all --model gpt-5-mini --max-tokens 2400
python3 main.py pr --model claude-sonnet-4 --temperature 0.2
python3 main.py commit --convention '문서 변경은 docs(cli): 로 시작하고 제목은 한국어로 쓴다'
```

| 옵션 | 동작 |
| --- | --- |
| `commit`, `pr`, `all` | 요청한 초안을 생성합니다. 생략하면 `all`이며 두 초안을 한 번에 요청합니다. |
| `--reason` | 이슈 요구사항이나 변경한 이유를 입력합니다. 특히 PR의 Why를 구체화할 때 사용합니다. |
| `--convention` | 접두사, 스코프, 어조 같은 팀 규칙을 프롬프트에 추가합니다. 필수 PR 섹션과 길이 제한은 유지합니다. |
| `--model` | Codyssey 콘솔의 채팅 모델 ID입니다. 기본값은 `gpt-5-mini`입니다. |
| `--temperature` | 0~2 사이 값입니다. 낮으면 표현이 일정해지고 높으면 표현이 다양해질 수 있습니다. 생략하면 모델 기본값을 사용합니다. 모델이 사용자 지정값을 거부하면 이 옵션을 빼세요. |
| `--max-tokens` | 출력 토큰 예산이며 기본값은 2400입니다. 너무 작으면 응답이 잘릴 수 있습니다. GPT-5 계열에는 `max_completion_tokens`, 그 외 모델에는 `max_tokens`로 전달합니다. |
| `--preview` | 인증 헤더를 제외한 요청 본문을 로컬에서 출력합니다. 키와 API 사용량 없이 확인할 수 있습니다. |
| `--safe-mode`, `--no-safe-mode` | 기본값은 안전 모드 켜짐입니다. 끄면 .env 파일 제외만 유지하고 내용 마스킹을 해제합니다. |
| `--max-files`, `--max-lines` | 포함할 파일 수와 전체 diff 줄 수를 조절합니다. 기본값은 10개, 200줄입니다. |

## 출력 예시

첫 실행 예제의 `USAGE.md` 변경에 대해 기대할 수 있는 **형식 예시**입니다. 실제 문구는 모델과 입력에 따라 달라집니다.

```text
--- 변경 요약 ---
- USAGE.md에 CLI 도움말 확인 방법을 추가했습니다.

--- Commit Message ---
docs: CLI 도움말 확인 방법 추가

- USAGE.md에 도움말 조회 명령을 기록

--- PR Title ---
CLI 도움말 확인 방법 문서화

--- PR Body ---
## Why
- 처음 사용하는 사람이 터미널에서 실행 옵션을 찾을 수 있도록 안내합니다.

## What
- USAGE.md에 python3 main.py --help 명령을 추가했습니다.

## How to Test
- 도우미 저장소에서 python3 main.py --help를 실행해 사용 가능한 명령이 표시되는지 확인합니다.
```

## 수집과 검증 방식

1. `git status --porcelain=v1 -z`로 변경 경로를 읽습니다. 스테이징 영역은 `git diff --cached`, 이후 수정은 `git diff`, Git이 아직 추적하지 않는 일반 파일은 `git diff --no-index`로 읽습니다. 한 파일에 두 종류의 변경이 있으면 각각 표시합니다. 이름 변경은 삭제와 추가로 표시합니다.
2. 수집한 내용, 변경 이유, 팀 규칙, 출력 양식을 `POST https://copa.codyssey.kr/v1/chat/completions`에 전달합니다. 인증은 `Authorization: Bearer` 헤더를 사용합니다.
3. 응답의 `choices[0].message.content`를 JSON으로 읽고 필수 필드를 검사합니다. 커밋 제목은 50자를 권장하고 72자를 넘으면 말줄임 처리합니다. PR 제목은 80자로 제한하고 Why, What, How to Test에 각각 최소 한 개의 불릿을 요구합니다. 형식 오류일 때 한 번만 다시 요청합니다.
4. 초안은 표준 출력에, 수집 범위·오류·요청 횟수는 표준 오류에 기록합니다. 정상 요청은 1회, 형식 재요청까지 최대 2회입니다. `--preview`, 변경 없음, 키 누락은 0회입니다. 인증 실패(401/403), 한도 초과(429), 네트워크 오류에서는 원인을 표시하고 종료합니다.

## 안전 모드와 팀 규칙 확인

안전 모드는 `.env` 계열, `credentials`, `secrets`, 인증서·개인키 파일 등의 경로를 제외합니다. 이메일, 일부 토큰 접두사, Bearer 토큰, `password=` 같은 할당을 가리고 개인키 시작 표식이 있는 패치를 제외합니다. 파일·줄 제한 외에 diff 전체를 최대 60,000자로 제한합니다. 정규식이 모든 비밀을 식별할 수는 있으므로 실제 호출 전 `--preview`에서 입력을 검토하세요. 추적하지 않는 파일도 수집 대상입니다.

위 임시 저장소에서 가상의 이메일로 마스킹을 비교할 수 있습니다. 다음 두 호출은 모두 로컬 미리보기입니다.

```sh
printf 'contact: sample@example.test\n' > contact.txt
python3 "$GENERATOR" commit --preview --safe-mode
python3 "$GENERATOR" commit --preview --no-safe-mode
```

| 같은 입력 | 안전 모드 켬 | 안전 모드 끔 |
| --- | --- | --- |
| `+contact: sample@example.test` | `+contact: [이메일]` | `+contact: sample@example.test` |

팀에서 문서 변경에 `docs(cli):` 접두사를 사용한다면 `--convention '문서 변경의 제목은 docs(cli): 로 시작한다'`를 전달하세요. 같은 도움말 변경에 대한 제목 예시는 기본 `CLI 도움말 사용법 추가`, 규칙 적용 시 `docs(cli): CLI 도움말 사용법 추가`입니다. 이 두 문구는 규칙의 의도를 설명하는 예시입니다.

## 로컬 테스트

```sh
python3 -m unittest -v
```

테스트는 임시 Git 저장소와 모의 API 응답을 사용합니다. Git 수집, 마스킹, 요청 본문, 제목 길이, PR 섹션, 형식 재요청, 인증·연결 오류를 키 없이 확인할 수 있습니다. 실제 인증과 모델 응답은 위의 첫 실행 예제로 확인하세요.
