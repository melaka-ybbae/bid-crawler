# 대학입찰 크롤러

나라장터 API + 사립대 게시판에서 IT 관련 입찰공고를 수집하는 Windows 데스크톱 앱.

## 실행

```bash
pip install -r requirements.txt
python main.py
```

## 설정

1. 앱 상단 ⚙ 설정 클릭
2. **API 설정** 탭에서 [공공데이터포털](https://www.data.go.kr/) API 키 입력
   - "조달청 입찰공고정보서비스" 활용 신청 필요
3. **키워드 필터** 탭에서 IT/입찰 키워드 수정

## 기능

- 나라장터 API: 용역/물품 입찰 중 수요기관명에 "대학" 포함 건 수집
- 사립대 크롤링: 동국대, 인하대, 아주대, 광운대, 국민대 공지사항
- 키워드 필터링: IT/SW 관련 키워드 매칭
- 자동 크롤링: 체크박스 + 간격 설정
- 새 공고 감지 시 Windows 토스트 알림
- 행 더블클릭 → 브라우저에서 URL 열기

## Windows exe 빌드

```batch
build.bat
```

빌드 결과: `dist/BidCrawler.exe`

## 파일 구조

- `config.json` - 설정 (API 키, 키워드, 자동실행 간격)
- `data/latest.json` - 최근 크롤링 결과
- `data/history.json` - 히스토리 (중복 제거, 최근 500건)
