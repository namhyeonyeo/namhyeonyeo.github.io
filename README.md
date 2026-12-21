# NamHyeon Yeo · 여남현 — Engineering Portfolio

[![Quality gates](https://github.com/namhyeonyeo/namhyeonyeo.github.io/actions/workflows/quality.yml/badge.svg)](https://github.com/namhyeonyeo/namhyeonyeo.github.io/actions/workflows/quality.yml)
[![Deploy](https://github.com/namhyeonyeo/namhyeonyeo.github.io/actions/workflows/deploy.yml/badge.svg)](https://github.com/namhyeonyeo/namhyeonyeo.github.io/actions/workflows/deploy.yml)

Source for **https://namhyeonyeo.github.io**.

Kubernetes 플랫폼 구축·운영 경험, Architecture Migration, GitOps, Observability, 운영 정책, Troubleshooting RCA와 공개 가능한 sanitized evidence를 정리합니다.

## Structure

- `content/` — portfolio content
  - `projects/`, `troubleshooting/`, `practices/`, `tools/` — 각 JSON 하나가 카드/상세 페이지 하나
- `evidence/` — sanitized YAML / scripts / Markdown evidence
  - `07-operations-toolkit/` — 운영 스크립트 공개본과 사용 기록
- `assets/` — `style.css`(레이아웃) + `theme.css`(디자인 토큰)
- `.github/workflows/quality.yml` — PR·push·주간 품질 게이트
- `.github/workflows/deploy.yml` — 같은 게이트를 통과해야 GitHub Pages에 배포
- `scripts/` — `check-links.mjs`(내부 링크·앵커), `check-sensitive.mjs`(민감 정보 패턴)
- `build.mjs` — static-site generator

## Content 규칙

- Tools는 `featured: true`면 상세 카드, `featured: false`면 More Utilities 표에 들어갑니다.
- `homeOrder`가 있는 Tool만 Home에 노출됩니다.
- Project의 `architecture`는 `asIs`/`toBe`(비교) 또는 `flow`(단일) 형태의 Mermaid 소스를 읽습니다.
- 값이 확정되지 않은 필드는 `NEED_DATA —`로 시작하는 문자열로 두면 빌드가 목록으로 알려줍니다.

- `site.json`의 `evidenceMatrix.rows[].refs`는 `projects/<slug>` 형식입니다. 없는 slug를 쓰면 빌드가 실패합니다.
- 홈의 레퍼런스 아키텍처는 `assets/diagrams/src/reference-architecture.py`가 생성합니다. SVG를 직접 고치지 말고 스크립트를 고친 뒤 다시 실행하세요(CI가 둘이 어긋나면 실패합니다).

## Quality gates

| 검사 | 무엇을 막나 | 언제 |
| --- | --- | --- |
| `node build.mjs` | 깨진 JSON, 존재하지 않는 사례 참조 | PR · push · 배포 |
| `scripts/check-links.mjs` | 사이트 내부 링크·`#anchor` 404 | PR · push · 배포 |
| `scripts/check-sensitive.mjs` | private key, kubeconfig 자격 증명, 토큰, 평문 비밀번호, 고객사 식별자, 문서용 대역(RFC 5737) 밖의 IPv4 | PR · push · 배포 |
| shellcheck · 스크립트 테스트 · yamllint | `evidence/`의 공개 스크립트와 매니페스트 오류 | PR · push |
| lychee | 외부 링크 rot | 매주 월요일 |

고객사 식별자 목록은 공개 저장소에 둘 수 없으므로 저장소 secret `SENSITIVE_TERMS`(줄바꿈 구분)와 로컬의 untracked `.sensitive-terms`에서 읽습니다.

## Local preview

```bash
node build.mjs
node scripts/check-links.mjs && node scripts/check-sensitive.mjs
python3 -m http.server 8000 -d dist
```

## Security

`evidence/`는 public입니다. 고객사 식별자, 실제 내부 IP/FQDN, credential, token, kubeconfig, private key, 원본 production log는 commit하지 않습니다.
