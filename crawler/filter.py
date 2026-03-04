"""키워드 필터링 모듈"""
from config import load_config


def matches_it_keyword(text, keywords=None):
    if not text:
        return False
    if keywords is None:
        keywords = load_config().get('it_keywords', [])
    upper = text.upper()
    return any(kw.upper() in upper for kw in keywords)


def matches_bid_keyword(text, keywords=None):
    if not text:
        return False
    if keywords is None:
        keywords = load_config().get('bid_keywords', [])
    return any(kw in text for kw in keywords)


def filter_bids(bids, match_any=False, cfg=None):
    """
    입찰 목록 필터링.
    - match_any=False (나라장터): IT 키워드만 확인
    - match_any=True (대학 게시판): IT 키워드 OR 입찰 키워드
    """
    if cfg is None:
        cfg = load_config()
    it_kw = cfg.get('it_keywords', [])
    bid_kw = cfg.get('bid_keywords', [])

    results = []
    for bid in bids:
        text = f"{bid.get('title', '')} {bid.get('description', '')}"
        is_it = matches_it_keyword(text, it_kw)
        is_bid = matches_bid_keyword(text, bid_kw)

        if match_any:
            if is_it or is_bid:
                results.append(bid)
        else:
            if is_it:
                results.append(bid)
    return results
