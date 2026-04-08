"""사립대학교 입찰/구매 공고 크롤러"""
import re
import hashlib
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from crawler.filter import classify_org, classify_category

UNIVERSITIES = [
    # === 정적 HTML 크롤링 가능 ===
    {
        'name': '동국대학교',
        'url': 'https://www.dongguk.edu/article/GENERALNOTICES/list',
        'bid_page_url': 'https://www.dongguk.edu/article/GENERALNOTICES/list',
        'parser': 'dongguk',
        'enabled': True,
    },
    {
        'name': '인하대학교',
        'url': 'https://www.inha.ac.kr/bbs/kr/8/artclList.do',
        'bid_page_url': 'https://www.inha.ac.kr/bbs/kr/8/artclList.do',
        'parser': 'inha',
        'enabled': True,
    },
    {
        'name': '아주대학교',
        'url': 'https://www.ajou.ac.kr/kr/ajou/notice.do?mode=list',
        'bid_page_url': 'https://www.ajou.ac.kr/kr/ajou/notice.do',
        'parser': 'generic',
        'enabled': True,
    },
    {
        'name': '광운대학교',
        'url': 'https://www.kw.ac.kr/ko/life/notice.do',
        'bid_page_url': 'https://www.kw.ac.kr/ko/life/notice.do',
        'parser': 'generic',
        'enabled': True,
    },
    {
        'name': '국민대학교',
        'url': 'https://www.kookmin.ac.kr/user/kmuNews/notice/index.do',
        'bid_page_url': 'https://www.kookmin.ac.kr/user/kmuNews/notice/index.do',
        'parser': 'generic',
        'enabled': True,
    },
    # === JS 렌더링 / 접근 제한 - URL 참고용 ===
    {'name': '연세대학교', 'bid_page_url': 'https://purchasing.yonsei.ac.kr/', 'note': '전자구매시스템 (로그인 필요)', 'enabled': False},
    {'name': '고려대학교', 'bid_page_url': 'https://ebid.korea.ac.kr/', 'note': '전자입찰시스템 (로그인 필요)', 'enabled': False},
    {'name': '성균관대학교', 'bid_page_url': 'https://www.skku.edu/skku/campus/skk_comm/notice01.do', 'note': 'JS 렌더링', 'enabled': False},
    {'name': '한양대학교', 'bid_page_url': 'https://www.hanyang.ac.kr/web/www/notice_all', 'note': 'JS 렌더링', 'enabled': False},
    {'name': '중앙대학교', 'bid_page_url': 'https://mportal.cau.ac.kr/portlet/p014/p014List.do', 'note': '포털 로그인 필요', 'enabled': False},
    {'name': '경희대학교', 'bid_page_url': 'https://www.khu.ac.kr/kor/user/bbs/BMSR00015/list.do', 'note': 'JS 렌더링', 'enabled': False},
    {'name': '서강대학교', 'bid_page_url': 'https://www.sogang.ac.kr/ko/about/notice', 'note': 'JS 렌더링 (Next.js)', 'enabled': False},
    {'name': '이화여자대학교', 'bid_page_url': 'https://www.ewha.ac.kr/', 'note': 'JS 렌더링', 'enabled': False},
    {'name': '숙명여자대학교', 'bid_page_url': 'https://www.sookmyung.ac.kr/', 'note': 'JS 렌더링', 'enabled': False},
    {'name': '건국대학교', 'bid_page_url': 'https://www.konkuk.ac.kr/', 'note': 'JS 렌더링', 'enabled': False},
    {'name': '홍익대학교', 'bid_page_url': 'https://www.hongik.ac.kr/kr/contents/www/cor/notice.do', 'note': 'JS 렌더링', 'enabled': False},
    {'name': '세종대학교', 'bid_page_url': 'https://www.sejong.ac.kr/', 'note': 'JS 렌더링', 'enabled': False},
    {'name': '숭실대학교', 'bid_page_url': 'https://www.ssu.ac.kr/', 'note': 'JS 렌더링', 'enabled': False},
    {'name': '단국대학교', 'bid_page_url': 'https://www.dankook.ac.kr/', 'note': 'JS 렌더링 (Liferay)', 'enabled': False},
    {'name': '한국외국어대학교', 'bid_page_url': 'https://www.hufs.ac.kr/', 'note': 'JS 렌더링', 'enabled': False},
    {'name': '명지대학교', 'bid_page_url': 'https://www.mju.ac.kr/sites/mjukr/notice/noticeList.do', 'note': 'JS 렌더링', 'enabled': False},
    {'name': '상명대학교', 'bid_page_url': 'https://www.smu.ac.kr/lounge/notice/list.do', 'note': '타임아웃 빈발', 'enabled': False},
]

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'ko-KR,ko;q=0.9',
}


def _make_id(uni_name, title, date):
    h = hashlib.md5(title.encode('utf-8')).hexdigest()[:12]
    return f'uni-{uni_name}-{h}-{date}'


def _extract_date(text):
    m = re.search(r'(\d{4})[.\-/](\d{2})[.\-/](\d{2})', text)
    if m:
        return f'{m.group(1)}-{m.group(2)}-{m.group(3)}'
    return ''


def _parse_generic(html, base_url, uni_name):
    soup = BeautifulSoup(html, 'lxml')
    results = []

    selectors = [
        'table tbody tr',
        'table.board-list tbody tr',
        '.board-table tbody tr',
        'ul.board-list li',
        '.bbs-list li',
        '.board_list tbody tr',
    ]

    for selector in selectors:
        rows = soup.select(selector)
        if not rows:
            continue
        for row in rows:
            a = row.select_one('a')
            if not a:
                continue
            title = re.sub(r'\s+', ' ', a.get_text(strip=True))
            if len(title) < 3:
                continue
            href = a.get('href', '')
            if href and not href.startswith('http'):
                href = urljoin(base_url, href)
            date = _extract_date(row.get_text())
            results.append({
                'source': uni_name,
                'organization': uni_name,
                'university': uni_name,  # 호환성
                'org_type': classify_org(uni_name),
                'category': classify_category(title),
                'title': title,
                'description': '',
                'url': href or base_url,
                'date': date,
                'deadline': '',
                'id': _make_id(uni_name, title, date),
            })
        if results:
            break
    return results


def _parse_inha(html, base_url):
    return _parse_generic(html, 'https://www.inha.ac.kr', '인하대학교')


def _parse_dongguk(html, base_url):
    return _parse_generic(html, 'https://www.dongguk.edu', '동국대학교')


def crawl_university(uni):
    """단일 대학 크롤링."""
    if not uni.get('enabled'):
        return []
    try:
        res = requests.get(uni['url'], headers=HEADERS, timeout=12)
        res.raise_for_status()
        res.encoding = res.apparent_encoding or 'utf-8'
        html = res.text

        parser = uni.get('parser', 'generic')
        base = uni.get('bid_page_url', uni['url'])
        if parser == 'inha':
            return _parse_inha(html, base)
        elif parser == 'dongguk':
            return _parse_dongguk(html, base)
        else:
            return _parse_generic(html, base, uni['name'])
    except Exception as e:
        print(f"  ❌ {uni['name']}: {e}")
        return []


def fetch_university_bids():
    """전체 사립대 크롤링."""
    enabled = [u for u in UNIVERSITIES if u.get('enabled')]
    all_results = []
    for uni in enabled:
        items = crawl_university(uni)
        all_results.extend(items)
    return all_results
