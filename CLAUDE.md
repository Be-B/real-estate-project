# CLAUDE.md

이 레포의 공통 규칙은 AGENTS.md에 있습니다. Claude Code는 아래 줄로 그 문서를 불러옵니다. 작업 전에 반드시 따르세요.

@AGENTS.md

요약:
- main은 한 팀의 하나의 프로젝트입니다. 루트의 `README.md`·`analysis/`·`results/`가 그 프로젝트이고(발표·보고서는 따로 제출, `report/`는 git 제외), `projects/<브랜치명>/`에는 팀의 작업 폴더(접근별)를 출처로 보관합니다.
- 합칠 때는 `git subtree add`/`git subtree merge`를 쓰고, `merge/...` 브랜치에서 PR로 올립니다.
- main에 직접 push하지 않습니다. 강제 push도 하지 않습니다. 작업 폴더는 이 브랜치에서 직접 고치지 않고, 그 폴더의 원격 작업 브랜치에서 고친 뒤 다시 가져옵니다.
- 비밀값, 원문, 실명, 큰 파일은 커밋하지 않습니다.
- 프로젝트 폴더 안에 CLAUDE.md가 있으면 그 폴더에서는 그 문서도 따릅니다.
