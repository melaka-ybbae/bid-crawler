"""나라장터(G2B) 공공데이터포털 API 크롤러"""
import requests
from datetime import datetime, timedelta
from config import load_config

API_BASE = 'http://apis.data.go.kr/1230000/BidPublicInfoService04'


def fetch_g2b_bids(api_key=None):
    """나라장터 입찰공고 조회 (용역 + 물품)."""
    if api_key is None:
        api_key = load_config().get('api_key', '')
    if not api_key:
        return []

    results = []
    for operation in ['getBidPblancListInfoServc01', 'getBidPblancListInfoThng01']:
        try:
            items = _fetch_bid_list(api_key, operation)
            results.extend(items)
        except Exception as e:
            print(f'나라장터 {operation} 조회 실패: {e}')
    return results


def _fetch_bid_list(api_key, operation):
    today = datetime.now()
    from_date = today - timedelta(days=30)

    params = {
        'serviceKey': api_key,
        'numOfRows': '100',
        'pageNo': '1',
        'type': 'json',
        'inqryDiv': '1',
        'inqryBgnDt': from_date.strftime('%Y%m%d') + '0000',
        'inqryEndDt': today.strftime('%Y%m%d') + '2359',
    }

    url = f'{API_BASE}/{operation}'
    res = requests.get(url, params=params, timeout=15)
    res.raise_for_status()
    data = res.json()

    items = data.get('response', {}).get('body', {}).get('items', [])
    if not items or items == '':
        return []

    if isinstance(items, dict):
        item_list = items.get('item', [])
        if isinstance(item_list, dict):
            item_list = [item_list]
    elif isinstance(items, list):
        item_list = items
    else:
        return []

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
            'url': item.get('bidNtceUrl', '') or f'https://www.g2b.go.kr/pt/menu/selectSubFrame.do?framesrc=/pt/menu/frameTgong.do?bid={bid_no}',
            'date': item.get('bidNtceDt', '') or item.get('rgstDt', '') or '',
            'id': f'g2b-{bid_no}-{bid_ord}',
        })
    return results
