"""tkinter GUI 모듈"""
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import webbrowser
import threading
from datetime import datetime
from PIL import Image, ImageDraw
import pystray

from config import load_config, save_config, load_history, save_history, save_latest
from crawler.g2b import fetch_g2b_bids
from crawler.universities import fetch_university_bids
from crawler.filter import filter_bids, classify_org, classify_category
from notifier import notify


# 칩 색상
CHIP_BG_OFF = '#e8e8e8'
CHIP_FG_OFF = '#555555'
CHIP_BG_ON = '#1e88e5'
CHIP_FG_ON = '#ffffff'


class ChipBar(ttk.Frame):
    """다중 선택 칩 그룹. 라벨 + 칩 + 선택 콜백."""

    def __init__(self, parent, label, items, on_change):
        super().__init__(parent)
        self.on_change = on_change
        self.selected = set()  # 빈 set = 전체

        ttk.Label(self, text=label, width=8, anchor=tk.W).pack(side=tk.LEFT, padx=(0, 4))

        self._chips = {}
        # '전체' 칩 (선택 해제용)
        self._make_chip('전체', is_all=True)
        for item in items:
            self._make_chip(item)

        self._refresh_visual()

    def _make_chip(self, name, is_all=False):
        btn = tk.Label(
            self, text=name, padx=10, pady=3,
            bg=CHIP_BG_OFF, fg=CHIP_FG_OFF,
            font=('Helvetica', 10), cursor='hand2',
            relief=tk.FLAT, borderwidth=0,
        )
        btn.pack(side=tk.LEFT, padx=2)
        btn.bind('<Button-1>', lambda e, n=name, a=is_all: self._toggle(n, a))
        self._chips[name] = btn

    def _toggle(self, name, is_all):
        if is_all:
            self.selected.clear()
        else:
            if name in self.selected:
                self.selected.discard(name)
            else:
                self.selected.add(name)
        self._refresh_visual()
        self.on_change()

    def _refresh_visual(self):
        for name, btn in self._chips.items():
            if name == '전체':
                on = (len(self.selected) == 0)
            else:
                on = (name in self.selected)
            btn.config(
                bg=CHIP_BG_ON if on else CHIP_BG_OFF,
                fg=CHIP_FG_ON if on else CHIP_FG_OFF,
            )

    def matches(self, value):
        """선택된 칩과 매칭. 빈 set이면 전체 통과."""
        if not self.selected:
            return True
        return value in self.selected

    def update_items(self, items):
        """칩 목록 동적 갱신 (전체 칩은 유지)."""
        for name, btn in list(self._chips.items()):
            if name != '전체':
                btn.destroy()
                del self._chips[name]
        for item in items:
            self._make_chip(item)
        # 사라진 항목은 선택 해제
        self.selected &= set(items)
        self._refresh_visual()


class BidCrawlerApp:
    def __init__(self, root):
        self.root = root
        self.root.title('입찰 크롤러')
        self.root.geometry('1280x780')
        self.root.minsize(1000, 600)

        self.config = load_config()
        self.bids = []  # 원본 (필터링 전)
        self.is_crawling = False
        self.auto_job = None
        self.last_run_time = None
        self.new_count = 0

        self.tray_icon = None

        self._build_ui()
        self._load_cached_data()
        self._setup_tray()

        # X 버튼 → 트레이 최소화
        self.root.protocol('WM_DELETE_WINDOW', self._minimize_to_tray)

        if self.config.get('auto_run'):
            self.auto_var.set(True)
            self._schedule_auto()

    def _build_ui(self):
        # === 상단 컨트롤 ===
        top = ttk.Frame(self.root, padding=8)
        top.pack(fill=tk.X)

        self.crawl_btn = ttk.Button(top, text='🔍 크롤링 실행', command=self._start_crawl)
        self.crawl_btn.pack(side=tk.LEFT)

        ttk.Separator(top, orient=tk.VERTICAL).pack(side=tk.LEFT, padx=8, fill=tk.Y)

        self.auto_var = tk.BooleanVar(value=self.config.get('auto_run', False))
        ttk.Checkbutton(top, text='자동 실행', variable=self.auto_var, command=self._toggle_auto).pack(side=tk.LEFT)

        ttk.Label(top, text='간격(분):').pack(side=tk.LEFT, padx=(8, 2))
        self.interval_var = tk.StringVar(value=str(self.config.get('interval_minutes', 60)))
        ttk.Entry(top, textvariable=self.interval_var, width=5).pack(side=tk.LEFT)

        ttk.Separator(top, orient=tk.VERTICAL).pack(side=tk.LEFT, padx=8, fill=tk.Y)

        self.last_run_label = ttk.Label(top, text='마지막 실행: -')
        self.last_run_label.pack(side=tk.LEFT, padx=4)

        self.new_count_label = ttk.Label(top, text='새 공고: 0건', foreground='blue')
        self.new_count_label.pack(side=tk.LEFT, padx=4)

        ttk.Button(top, text='⚙ 설정', command=self._open_settings).pack(side=tk.RIGHT)

        # === 칩 필터 영역 ===
        chips_wrap = ttk.LabelFrame(self.root, text='필터', padding=6)
        chips_wrap.pack(fill=tk.X, padx=8, pady=(4, 0))

        org_types = self.config.get('org_types', ['대학', '대학병원', '산학협력단', '연구기관', '공공기관', '기타'])
        category_names = [c['name'] for c in self.config.get('categories', [])] + ['기타']

        self.org_chips = ChipBar(chips_wrap, '기관', org_types, self._refresh_table)
        self.org_chips.pack(fill=tk.X, pady=2)

        self.cat_chips = ChipBar(chips_wrap, '카테고리', category_names, self._refresh_table)
        self.cat_chips.pack(fill=tk.X, pady=2)

        dday_items = ['D-1', 'D-3', 'D-7', 'D-14+']
        self.dday_chips = ChipBar(chips_wrap, '마감', dday_items, self._refresh_table)
        self.dday_chips.pack(fill=tk.X, pady=2)

        # === 테이블 ===
        cols = ('org_type', 'category', 'organization', 'title', 'amount', 'dday', 'deadline', 'source')
        col_names = {
            'org_type': '기관분류', 'category': '카테고리',
            'organization': '기관명', 'title': '제목',
            'amount': '금액(만원)',
            'dday': 'D-day', 'deadline': '마감일', 'source': '출처',
        }
        col_widths = {
            'org_type': 80, 'category': 90,
            'organization': 160, 'title': 400,
            'amount': 100,
            'dday': 60, 'deadline': 140, 'source': 80,
        }

        tree_frame = ttk.Frame(self.root)
        tree_frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=(4, 0))

        self.tree = ttk.Treeview(tree_frame, columns=cols, show='headings', selectmode='browse')
        for c in cols:
            self.tree.heading(c, text=col_names[c])
            anchor = tk.E if c == 'amount' else tk.W
            self.tree.column(c, width=col_widths[c], minwidth=50, anchor=anchor)

        # D-day 색상 태그
        self.tree.tag_configure('urgent', background='#ffe5e5')   # D-1
        self.tree.tag_configure('soon', background='#fff5e0')     # D-3
        self.tree.tag_configure('new', foreground='#1e88e5')      # 새 공고

        vsb = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)

        self.tree.bind('<Double-1>', self._on_double_click)

        # === 하단 상태바 ===
        self.status_var = tk.StringVar(value='준비')
        status_bar = ttk.Label(self.root, textvariable=self.status_var, relief=tk.SUNKEN, anchor=tk.W, padding=4)
        status_bar.pack(fill=tk.X, side=tk.BOTTOM)

    def _create_tray_icon_image(self):
        """트레이용 아이콘 이미지 생성 (16x16 파란 원)."""
        img = Image.new('RGBA', (64, 64), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        draw.ellipse([4, 4, 60, 60], fill='#1e88e5')
        draw.text((20, 16), 'B', fill='white')
        return img

    def _setup_tray(self):
        """시스템 트레이 아이콘 설정."""
        menu = pystray.Menu(
            pystray.MenuItem('열기', self._restore_from_tray, default=True),
            pystray.MenuItem('종료', self._quit_app),
        )
        self.tray_icon = pystray.Icon(
            'BidCrawler', self._create_tray_icon_image(),
            '입찰 크롤러', menu,
        )

    def _minimize_to_tray(self):
        """창을 숨기고 트레이로 최소화."""
        self.root.withdraw()
        if self.tray_icon and not self.tray_icon.visible:
            threading.Thread(target=self.tray_icon.run, daemon=True).start()

    def _restore_from_tray(self, icon=None, item=None):
        """트레이에서 창 복원."""
        if self.tray_icon:
            self.tray_icon.stop()
        self.root.after(0, self._show_window)

    def _show_window(self):
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def _quit_app(self, icon=None, item=None):
        """트레이에서 완전 종료."""
        if self.tray_icon:
            self.tray_icon.stop()
        self.root.after(0, self.root.destroy)

    def _load_cached_data(self):
        from config import load_json, LATEST_FILE
        cached = load_json(LATEST_FILE)
        if cached:
            # 마감 지난 공고 제외
            now = datetime.now()
            alive = []
            for bid in cached:
                dl = self._parse_deadline(bid.get('deadline', ''))
                if dl and dl < now:
                    continue
                alive.append(bid)
            self.bids = alive
            self._refresh_table()
            self.status_var.set(f'캐시 데이터 로드: {len(alive)}건 (만료 {len(cached) - len(alive)}건 제외)')

    @staticmethod
    def _parse_deadline(s):
        if not s:
            return None
        for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M', '%Y-%m-%d'):
            try:
                return datetime.strptime(s, fmt)
            except ValueError:
                continue
        return None

    @classmethod
    def _dday_label(cls, deadline_str):
        dt = cls._parse_deadline(deadline_str)
        if not dt:
            return ''
        days = (dt.date() - datetime.now().date()).days
        if days < 0:
            return '종료'
        if days == 0:
            return 'D-day'
        return f'D-{days}'

    @staticmethod
    def _dday_bucket(deadline_str):
        """필터링용 D-day 버킷."""
        dt = BidCrawlerApp._parse_deadline(deadline_str)
        if not dt:
            return None
        days = (dt.date() - datetime.now().date()).days
        if days < 0:
            return None
        if days <= 1:
            return 'D-1'
        if days <= 3:
            return 'D-3'
        if days <= 7:
            return 'D-7'
        return 'D-14+'

    def _filtered_bids(self):
        """현재 칩 선택 기준으로 필터링."""
        result = []
        for bid in self.bids:
            org_type = bid.get('org_type') or classify_org(bid.get('organization') or bid.get('university', ''))
            category = bid.get('category') or classify_category(bid.get('title', ''), bid.get('description', ''))

            if not self.org_chips.matches(org_type):
                continue
            if not self.cat_chips.matches(category):
                continue

            # D-day 필터: 빈 마감일은 마감 칩이 켜져있을 때만 제외
            if self.dday_chips.selected:
                bucket = self._dday_bucket(bid.get('deadline', ''))
                if bucket is None or bucket not in self.dday_chips.selected:
                    continue

            result.append(bid)

        # 마감 임박순 정렬 (마감일 없는 건 뒤로)
        def sort_key(b):
            dt = self._parse_deadline(b.get('deadline', ''))
            return (dt is None, dt or datetime.max)
        result.sort(key=sort_key)
        return result

    def _refresh_table(self):
        self.tree.delete(*self.tree.get_children())
        filtered = self._filtered_bids()

        for bid in filtered:
            org = bid.get('organization') or bid.get('university', '')
            org_type = bid.get('org_type') or classify_org(org)
            category = bid.get('category') or classify_category(bid.get('title', ''), bid.get('description', ''))
            dday = self._dday_label(bid.get('deadline', ''))

            tags = []
            if dday in ('D-day', 'D-1'):
                tags.append('urgent')
            elif dday in ('D-2', 'D-3'):
                tags.append('soon')

            # 금액 표시: 만원 단위, 콤마 포맷
            raw_amt = bid.get('amount', 0) or 0
            if raw_amt:
                amt_man = int(raw_amt) // 10000
                amount_str = f'{amt_man:,}' if amt_man else '-'
            else:
                amount_str = '-'

            self.tree.insert('', tk.END, values=(
                org_type, category, org,
                bid.get('title', ''),
                amount_str,
                dday,
                bid.get('deadline', ''),
                bid.get('source', ''),
            ), tags=tags)

        self.status_var.set(f'표시: {len(filtered)} / 전체: {len(self.bids)}건')

    def _on_double_click(self, event):
        sel = self.tree.selection()
        if not sel:
            return
        idx = self.tree.index(sel[0])
        filtered = self._filtered_bids()
        if 0 <= idx < len(filtered):
            url = filtered[idx].get('url', '')
            if url:
                webbrowser.open(url)

    def _start_crawl(self):
        if self.is_crawling:
            return
        self.is_crawling = True
        self.crawl_btn.config(state=tk.DISABLED)
        self.status_var.set('크롤링 중...')
        threading.Thread(target=self._crawl_worker, daemon=True).start()

    def _crawl_worker(self):
        try:
            cfg = load_config()
            api_key = cfg.get('api_key', '') or 'a0d67a00df7f77a911db0f0bbb2eac094b33fdae235d074e0cc144627d550eff'

            # 나라장터 (전체 입찰 → IT 키워드 + 블랙리스트)
            days = cfg.get('search_days', 7)
            g2b_bids = fetch_g2b_bids(api_key, days=days)
            g2b_filtered = filter_bids(g2b_bids, match_any=False, cfg=cfg)

            # 사립대 게시판 (IT AND 입찰)
            uni_bids = fetch_university_bids()
            uni_filtered = filter_bids(uni_bids, match_any=True, cfg=cfg)

            all_bids = g2b_filtered + uni_filtered

            # 새 공고 감지
            prev_ids = set(b.get('id', '') for b in load_history())
            new_bids = [b for b in all_bids if b.get('id', '') not in prev_ids]
            self.new_count = len(new_bids)

            save_latest(all_bids)
            save_history(all_bids)

            self.bids = all_bids
            self.last_run_time = datetime.now()

            if new_bids:
                notify('새 입찰공고', f'{len(new_bids)}건의 새 공고가 등록되었습니다.')

            self.root.after(0, self._on_crawl_done, None)
        except Exception as e:
            self.root.after(0, self._on_crawl_done, str(e))

    def _on_crawl_done(self, error):
        self.is_crawling = False
        self.crawl_btn.config(state=tk.NORMAL)
        if error:
            self.status_var.set(f'에러: {error}')
        else:
            now_str = self.last_run_time.strftime('%H:%M:%S') if self.last_run_time else '-'
            self.last_run_label.config(text=f'마지막 실행: {now_str}')
            self.new_count_label.config(text=f'새 공고: {self.new_count}건')
            self._refresh_table()

    def _toggle_auto(self):
        self.config['auto_run'] = self.auto_var.get()
        save_config(self.config)
        if self.auto_var.get():
            self._schedule_auto()
        else:
            if self.auto_job:
                self.root.after_cancel(self.auto_job)
                self.auto_job = None

    def _schedule_auto(self):
        try:
            mins = int(self.interval_var.get())
        except ValueError:
            mins = 60
        self.config['interval_minutes'] = mins
        save_config(self.config)

        def _tick():
            self._start_crawl()
            self.auto_job = self.root.after(mins * 60 * 1000, _tick)

        self.auto_job = self.root.after(mins * 60 * 1000, _tick)

    def _open_settings(self):
        win = tk.Toplevel(self.root)
        win.title('설정')
        win.geometry('640x560')
        win.transient(self.root)
        win.grab_set()

        notebook = ttk.Notebook(win)
        notebook.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        # === API 키 탭 ===
        api_frame = ttk.Frame(notebook, padding=12)
        notebook.add(api_frame, text='API 설정')

        ttk.Label(api_frame, text='나라장터 API 키 (data.go.kr):').pack(anchor=tk.W)
        api_var = tk.StringVar(value=self.config.get('api_key', ''))
        ttk.Entry(api_frame, textvariable=api_var, width=70).pack(fill=tk.X, pady=(4, 12))

        ttk.Label(api_frame, text='조회 기간 (일):').pack(anchor=tk.W)
        days_var = tk.IntVar(value=self.config.get('search_days', 7))
        days_frame = ttk.Frame(api_frame)
        days_frame.pack(fill=tk.X, pady=(4, 12))
        for d in [3, 7, 14, 30]:
            ttk.Radiobutton(days_frame, text=f'{d}일', variable=days_var, value=d).pack(side=tk.LEFT, padx=(0, 12))

        # === 키워드 탭 ===
        kw_frame = ttk.Frame(notebook, padding=12)
        notebook.add(kw_frame, text='키워드 필터')

        ttk.Label(kw_frame, text='IT 키워드 (한 줄에 하나):').pack(anchor=tk.W)
        it_text = scrolledtext.ScrolledText(kw_frame, height=6, width=50)
        it_text.pack(fill=tk.BOTH, expand=True, pady=(4, 8))
        it_text.insert('1.0', '\n'.join(self.config.get('it_keywords', [])))

        ttk.Label(kw_frame, text='입찰 키워드 (한 줄에 하나):').pack(anchor=tk.W)
        bid_text = scrolledtext.ScrolledText(kw_frame, height=4, width=50)
        bid_text.pack(fill=tk.BOTH, expand=True, pady=(4, 8))
        bid_text.insert('1.0', '\n'.join(self.config.get('bid_keywords', [])))

        # === 블랙리스트 탭 ===
        bl_frame = ttk.Frame(notebook, padding=12)
        notebook.add(bl_frame, text='블랙리스트')

        ttk.Label(bl_frame, text='제외 키워드 (한 줄에 하나):').pack(anchor=tk.W)
        bl_text = scrolledtext.ScrolledText(bl_frame, height=15, width=50)
        bl_text.pack(fill=tk.BOTH, expand=True, pady=(4, 8))
        bl_text.insert('1.0', '\n'.join(self.config.get('blacklist_keywords', [])))

        # === 저장 ===
        def _save():
            self.config['api_key'] = api_var.get().strip()
            self.config['search_days'] = days_var.get()
            self.config['it_keywords'] = [kw.strip() for kw in it_text.get('1.0', tk.END).strip().split('\n') if kw.strip()]
            self.config['bid_keywords'] = [kw.strip() for kw in bid_text.get('1.0', tk.END).strip().split('\n') if kw.strip()]
            self.config['blacklist_keywords'] = [kw.strip() for kw in bl_text.get('1.0', tk.END).strip().split('\n') if kw.strip()]
            save_config(self.config)
            messagebox.showinfo('설정', '저장되었습니다.', parent=win)
            win.destroy()

        ttk.Button(win, text='저장', command=_save).pack(pady=8)
