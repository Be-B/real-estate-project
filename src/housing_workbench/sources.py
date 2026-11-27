"""공식 수집 경로. 인증 설정 여부와 실제 수집 성공은 다른 상태다."""

import os
from pathlib import Path

from dotenv import load_dotenv


def load_credentials() -> None:
    """Read only the repository-local ignored .env; exported variables win."""
    load_dotenv(Path(__file__).resolve().parents[2] / ".env", override=False)


def source_status() -> list[dict]:
    load_credentials()
    definitions = [
        (
            "아파트 매매",
            "REST/XML",
            "DATA_GO_KR_SERVICE_KEY",
            "구·계약월별 조회",
            True,
            "일반·상세 매매 실제 응답 확인. 새 계정은 서비스별 활용신청 필요.",
            "https://www.data.go.kr/data/15126469/openapi.do",
        ),
        (
            "아파트 전월세",
            "REST/XML",
            "DATA_GO_KR_SERVICE_KEY",
            "구·계약월별 조회",
            True,
            "전월세 API 실제 응답 확인. 순수 전세 구분 후 집계.",
            "https://www.data.go.kr/data/15126474/openapi.do",
        ),
        (
            "한국은행 기준금리",
            "ECOS REST/JSON",
            "ECOS_API_KEY",
            "월별 통계",
            True,
            "722Y001/M/0101000 실제 수집 확인. 현재 키 설정과 호출 성공은 별도.",
            "https://ecos.bok.or.kr/api/",
        ),
        (
            "부동산 뉴스",
            "빅카인즈 회원 다운로드",
            None,
            "검색 조건별 export",
            False,
            "일반 사용자용 공개 REST 인증 조건 미확인. 회원 export 경로 우선.",
            "https://www.bigkinds.or.kr/",
        ),
        (
            "유튜브 댓글",
            "YouTube Data API",
            "YOUTUBE_API_KEY",
            "현재 접근 가능한 공개 댓글",
            True,
            "API 키로 공개 영상·댓글 수집 가능. 댓글 감성 등 파생 분석의 추가 약관 적용은 별도 확인.",
            "https://developers.google.com/youtube/data/reference/rest/v3/commentThreads/list",
        ),
    ]
    return [
        {
            "name": name,
            "access": access,
            "credential": (
                "설정됨 (호출 성공 여부 별도)" if os.environ.get(env, "").strip() else "미설정"
            )
            if env
            else "회원 로그인 / 파일",
            "coverage": coverage,
            "implemented": implemented,
            "note": note,
            "url": url,
        }
        for name, access, env, coverage, implemented, note, url in definitions
    ]
