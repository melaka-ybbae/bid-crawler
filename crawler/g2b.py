"""나라장터(G2B) 공공데이터포털 API 크롤러"""
import requests
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed
from config import load_config
from crawler.filter import classify_org, classify_category

API_BASE = 'https://apis.data.go.kr/1230000/ad/BidPublicInfoService'

# API 호출 안전장치: 한 operation 당 가져올 최대 페이지 수
MAX_PAGES = 50


def fetch_g2b_bids(api_key=None, days=7):
    """나라장터 입찰공고 조회 (용역 + 물품)."""
    if api_key is None:
        api_key = load_config().get('api_key', '')
    if not api_key:
        return []

    results = []
    for operation in ['getBidPblancListInfoServc', 'getBidPblancListInfoThng']:
        try:
            items = _fetch_bid_list(api_key, operation, days)
            results.extend(items)
        except Exception as e:
            print(f'나라장터 {operation} 조회 실패: {e}')
    return results


def _fetch_page(api_key, operation, params, page_no):
    """단일 페이지 조회."""
    params = {**params, 'pageNo': str(page_no)}
    url = f'{API_BASE}/{operation}?serviceKey={api_key}'
    res = requests.get(url, params=params, timeout=30)
    res.raise_for_status()
    data = res.json()

    if 'nkoneps.com.response.ResponseError' in data:
        err = data['nkoneps.com.response.ResponseError']['header']
        raise Exception(f"API 에러: {err.get('resultCode')} - {err.get('resultMsg')}")

    body = data.get('response', {}).get('body', {})
    total_count = int(body.get('totalCount', 0))

    items = body.get('items', [])
    if not items or items == '':
        return [], total_count

    if isinstance(items, dict):
        item_list = items.get('item', [])
        if isinstance(item_list, dict):
            item_list = [item_list]
    elif isinstance(items, list):
        item_list = items
    else:
        item_list = []

    return item_list, total_count


def _parse_items(item_list):
    """API 응답 아이템 추출 (마감 지난 건 제외, 기관/카테고리 분류 포함)."""
    results = []
    now = datetime.now()
    for item in item_list:
        org = item.get('dminsttNm', '') or item.get('ntceInsttNm', '') or ''

        deadline_str = (item.get('bidClseDt', '') or '').strip()
        # 마감일이 이미 지난 공고는 제외 (마감일 정보가 없으면 통과)
        if deadline_str:
            deadline_dt = _parse_dt(deadline_str)
            if deadline_dt and deadline_dt < now:
                continue

        bid_no = item.get('bidNtceNo', '')
        bid_ord = item.get('bidNtceOrd', '00')
        title = item.get('bidNtceNm', '') or ''
        desc = item.get('bidNtceDtl', '') or ''

        # 금액: 배정예산 > 추정가격 순으로 사용
        budget = item.get('asignBdgtAmt', 0) or 0
        presmt = item.get('presmptPrce', 0) or 0
        amount = int(budget) if budget else int(presmt) if presmt else 0

        results.append({
            'source': '나라장터',
            'organization': org,
            'university': org,  # 호환성: 기존 GUI 키
            'org_type': classify_org(org),
            'category': classify_category(title, desc),
            'title': title,
            'description': desc,
            'bidNo': bid_no,
            'amount': amount,
            'deadline': deadline_str,
            'url': item.get('bidNtceDtlUrl', '') or f'https://www.g2b.go.kr/pt/menu/selectSubFrame.do?framesrc=/pt/menu/frameTgong.do?bid={bid_no}',
            'date': item.get('bidNtceDt', '') or item.get('rgstDt', '') or '',
            'id': f'g2b-{bid_no}-{bid_ord}',
        })
    return results


def _parse_dt(s):
    """나라장터 날짜 문자열 파싱. 실패 시 None."""
    s = s.strip()
    for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M', '%Y%m%d%H%M%S', '%Y%m%d%H%M', '%Y-%m-%d', '%Y%m%d'):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


def _fetch_bid_list(api_key, operation, days=7):
    today = datetime.now()
    from_date = today - timedelta(days=days)
    num_of_rows = 100

    params = {
        'numOfRows': str(num_of_rows),
        'type': 'json',
        'inqryDiv': '1',
        'inqryBgnDt': from_date.strftime('%Y%m%d') + '0000',
        'inqryEndDt': today.strftime('%Y%m%d') + '2359',
    }

    # 첫 페이지 조회 (총 건수 파악)
    item_list, total_count = _fetch_page(api_key, operation, params, 1)
    results = _parse_items(item_list)

    total_pages = (total_count + num_of_rows - 1) // num_of_rows
    fetch_pages = min(total_pages, MAX_PAGES)
    if total_pages > MAX_PAGES:
        print(f'  나라장터 {operation}: 총 {total_count}건 / {total_pages}페이지 (상위 {MAX_PAGES}페이지만 조회)')
    else:
        print(f'  나라장터 {operation}: 총 {total_count}건 / {total_pages}페이지')

    # 나머지 페이지 병렬 조회
    if fetch_pages > 1:
        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = {
                executor.submit(_fetch_page, api_key, operation, params, p): p
                for p in range(2, fetch_pages + 1)
            }
            for future in as_completed(futures):
                try:
                    item_list, _ = future.result()
                    results.extend(_parse_items(item_list))
                except Exception as e:
                    print(f'  페이지 {futures[future]} 조회 실패: {e}')

    return results
