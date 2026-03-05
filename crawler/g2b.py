"""나라장터(G2B) 공공데이터포털 API 크롤러"""
import requests
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed
from config import load_config

API_BASE = 'https://apis.data.go.kr/1230000/ad/BidPublicInfoService'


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
    """API 응답 아이템에서 대학 관련 공고만 추출."""
    results = []
    for item in item_list:
        org = item.get('dminsttNm', '') or item.get('ntceInsttNm', '') or ''
        if '대학' not in org:
            continue

        bid_no = item.get('bidNtceNo', '')
        bid_ord = item.get('bidNtceOrd', '00')
        results.append({
            'source': '나라장터',
            'university': org,
            'title': item.get('bidNtceNm', ''),
            'description': item.get('bidNtceDtl', '') or '',
            'bidNo': bid_no,
            'deadline': item.get('bidClseDt', '') or '',
            'url': item.get('bidNtceDtlUrl', '') or f'https://www.g2b.go.kr/pt/menu/selectSubFrame.do?framesrc=/pt/menu/frameTgong.do?bid={bid_no}',
            'date': item.get('bidNtceDt', '') or item.get('rgstDt', '') or '',
            'id': f'g2b-{bid_no}-{bid_ord}',
        })
    return results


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
    print(f'  나라장터 {operation}: 총 {total_count}건 / {total_pages}페이지')

    # 나머지 페이지 병렬 조회
    if total_pages > 1:
        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = {
                executor.submit(_fetch_page, api_key, operation, params, p): p
                for p in range(2, total_pages + 1)
            }
            for future in as_completed(futures):
                try:
                    item_list, _ = future.result()
                    results.extend(_parse_items(item_list))
                except Exception as e:
                    print(f'  페이지 {futures[future]} 조회 실패: {e}')

    return results
