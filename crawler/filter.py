"""키워드 필터링 및 분류 모듈"""
import re
from config import load_config

# 영문/숫자만으로 이루어진 키워드는 단어 경계로 매칭 (substring 오탐 방지)
_ASCII_ONLY = re.compile(r'^[A-Za-z0-9]+$')


def _is_ascii_keyword(kw):
    return bool(_ASCII_ONLY.match(kw))


def _match_keyword(text, kw):
    """단일 키워드 매칭. 영문 약어는 단어 경계, 한글은 substring."""
    if not text or not kw:
        return False
    if _is_ascii_keyword(kw):
        # 단어 경계 매칭 (대소문자 무시)
        # 앞뒤가 영숫자가 아니어야 함
        pattern = r'(?<![A-Za-z0-9])' + re.escape(kw) + r'(?![A-Za-z0-9])'
        return bool(re.search(pattern, text, re.IGNORECASE))
    else:
        # 한글/한자 등은 단순 substring (대소문자 무시)
        return kw.lower() in text.lower()


def matches_any(text, keywords):
    """여러 키워드 중 하나라도 매칭되면 True."""
    if not text or not keywords:
        return False
    return any(_match_keyword(text, kw) for kw in keywords)


def matches_it_keyword(text, keywords=None):
    if keywords is None:
        keywords = load_config().get('it_keywords', [])
    return matches_any(text, keywords)


def matches_bid_keyword(text, keywords=None):
    if keywords is None:
        keywords = load_config().get('bid_keywords', [])
    return matches_any(text, keywords)


def is_blacklisted(text, blacklist=None):
    """블랙리스트 키워드에 매칭되면 True (제외 대상)."""
    if blacklist is None:
        blacklist = load_config().get('blacklist_keywords', [])
    return matches_any(text, blacklist)


def filter_bids(bids, match_any=False, cfg=None):
    """
    입찰 목록 필터링.
    - match_any=False (나라장터): IT 키워드 매칭 + 블랙리스트 제외
    - match_any=True (사립대 게시판): IT AND 입찰 키워드 매칭 + 블랙리스트 제외
    """
    if cfg is None:
        cfg = load_config()
    it_kw = cfg.get('it_keywords', [])
    bid_kw = cfg.get('bid_keywords', [])
    blacklist = cfg.get('blacklist_keywords', [])

    results = []
    for bid in bids:
        text = f"{bid.get('title', '')} {bid.get('description', '')}"

        # 블랙리스트 우선 검사
        if is_blacklisted(text, blacklist):
            continue

        is_it = matches_any(text, it_kw)

        if match_any:
            # 사립대 게시판: IT 성격 + 입찰 성격 둘 다 있어야 통과
            is_bid = matches_any(text, bid_kw)
            if is_it and is_bid:
                results.append(bid)
        else:
            # 나라장터: IT 성격만 있으면 통과 (이미 입찰 데이터)
            if is_it:
                results.append(bid)
    return results


# === 분류 함수 ===

def classify_org(org_name):
    """기관명으로 분류 판정. 우선순위 순."""
    if not org_name:
        return '기타'
    s = org_name
    s_upper = s.upper()

    if '대학교병원' in s or '대학병원' in s:
        return '대학병원'
    if '산학협력단' in s:
        return '산학협력단'
    if '대학교' in s or '대학원' in s or s.endswith('대학'):
        return '대학'
    # 4대 과기원: 사실상 대학으로 취급
    if any(k in s for k in ['한국과학기술원', '울산과학기술원', '광주과학기술원', '대구경북과학기술원']):
        return '대학'
    if any(k in s_upper for k in ['KAIST', 'UNIST', 'GIST', 'DGIST', 'POSTECH']):
        return '대학'
    if '연구원' in s or '연구소' in s or '연구재단' in s:
        return '연구기관'
    if '병원' in s or '의료원' in s:
        return '병원'
    # 공공기관: 정부부처/지자체/공사·공단/협회·재단·위원회·사단법인 등
    if any(k in s for k in ['협회', '재단', '위원회', '사단법인', '(재)', '진흥원', '진흥회', '연구회']):
        return '공공기관'
    if any(k in s for k in ['특별시', '광역시', '특별자치도', '특별자치시']):
        return '공공기관'
    for suffix in ('청', '부', '처', '공사', '공단', '교육청', '도청', '시청'):
        if s.endswith(suffix):
            return '공공기관'
    # 정부부처: 중간에 부/청 포함 (예: '기후에너지환경부 국립환경과학원')
    if any(k in s for k in ['교육부', '환경부', '과학기술정보통신부', '국방부', '농림축산식품부', '해양수산부', '국토교통부', '문화체육관광부', '보건복지부', '여성가족부', '고용노동부', '산업통상자원부', '행정안전부', '국가보훈부', '통일부', '외교부', '법무부', '기획재정부']):
        return '공공기관'
    return '기타'


def classify_category(title, description='', categories=None):
    """제목+설명으로 카테고리 판정. 우선순위 순으로 첫 매칭 반환."""
    if categories is None:
        categories = load_config().get('categories', [])
    text = f"{title} {description}"
    for cat in categories:
        name = cat.get('name', '')
        keywords = cat.get('keywords', [])
        if matches_any(text, keywords):
            return name
    return '기타'
