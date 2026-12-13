# CLAUDE.md

이 레포의 공통 규칙은 AGENTS.md에 있습니다. Claude Code는 아래 줄로 그 문서를 불러옵니다. 작업 전에 반드시 따르세요.

@AGENTS.md

요약:
- main은 조원별 프로젝트를 `projects/<브랜치명>/`에 나란히 보관하고, 루트의 `analysis/`·`results/`·`report/`에 질문별 통합본을 둡니다.
- 합칠 때는 `git subtree add`/`git subtree merge`를 쓰고, `merge/...` 브랜치에서 PR로 올립니다.
- main에 직접 push하지 않습니다. 강제 push도 하지 않습니다. 남의 폴더는 고치지 않습니다.
- 비밀값, 원문, 실명, 큰 파일은 커밋하지 않습니다.
- 프로젝트 폴더 안에 CLAUDE.md가 있으면 그 폴더에서는 그 문서도 따릅니다.
