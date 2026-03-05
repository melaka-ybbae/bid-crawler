"""tkinter GUI 모듈"""
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import webbrowser
import threading
import time
from datetime import datetime

from config import load_config, save_config, load_history, save_history, save_latest
from crawler.g2b import fetch_g2b_bids
from crawler.universities import fetch_university_bids
from crawler.filter import filter_bids
from notifier import notify


class BidCrawlerApp:
    def __init__(self, root):
        self.root = root
        self.root.title('대학입찰 크롤러')
        self.root.geometry('1100x700')
        self.root.minsize(900, 500)

        self.config = load_config()
        self.bids = []
        self.is_crawling = False
        self.auto_job = None
        self.last_run_time = None
        self.new_count = 0

        self._build_ui()
        self._load_cached_data()

        # 자동 실행 복원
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
        interval_entry = ttk.Entry(top, textvariable=self.interval_var, width=5)
        interval_entry.pack(side=tk.LEFT)

        ttk.Separator(top, orient=tk.VERTICAL).pack(side=tk.LEFT, padx=8, fill=tk.Y)

        self.last_run_label = ttk.Label(top, text='마지막 실행: -')
        self.last_run_label.pack(side=tk.LEFT, padx=4)

        self.new_count_label = ttk.Label(top, text='새 공고: 0건', foreground='blue')
        self.new_count_label.pack(side=tk.LEFT, padx=4)

        ttk.Button(top, text='⚙ 설정', command=self._open_settings).pack(side=tk.RIGHT)

        # === 테이블 ===
        cols = ('university', 'title', 'date', 'deadline', 'source')
        col_names = {'university': '대학명', 'title': '제목', 'date': '등록일', 'deadline': '마감일', 'source': '출처'}
        col_widths = {'university': 120, 'title': 500, 'date': 100, 'deadline': 140, 'source': 100}

        tree_frame = ttk.Frame(self.root)
        tree_frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=(4, 0))

        self.tree = ttk.Treeview(tree_frame, columns=cols, show='headings', selectmode='browse')
        for c in cols:
            self.tree.heading(c, text=col_names[c])
            self.tree.column(c, width=col_widths[c], minwidth=60)

        vsb = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)

        self.tree.bind('<Double-1>', self._on_double_click)

        # === 하단 상태바 ===
        self.status_var = tk.StringVar(value='준비')
        status_bar = ttk.Label(self.root, textvariable=self.status_var, relief=tk.SUNKEN, anchor=tk.W, padding=4)
        status_bar.pack(fill=tk.X, side=tk.BOTTOM)

    def _load_cached_data(self):
        """이전에 저장된 데이터 로드."""
        from config import load_json, LATEST_FILE
        cached = load_json(LATEST_FILE)
        if cached:
            self.bids = cached
            self._refresh_table()
            self.status_var.set(f'캐시 데이터 로드: {len(cached)}건')

    def _refresh_table(self):
        self.tree.delete(*self.tree.get_children())
        for bid in self.bids:
            self.tree.insert('', tk.END, values=(
                bid.get('university', ''),
                bid.get('title', ''),
                bid.get('date', ''),
                bid.get('deadline', ''),
                bid.get('source', ''),
            ))

    def _on_double_click(self, event):
        sel = self.tree.selection()
        if not sel:
            return
        idx = self.tree.index(sel[0])
        if 0 <= idx < len(self.bids):
            url = self.bids[idx].get('url', '')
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
            api_key = 'a0d67a00df7f77a911db0f0bbb2eac094b33fdae235d074e0cc144627d550eff'

            # 나라장터
            days = cfg.get('search_days', 7)
            g2b_bids = fetch_g2b_bids(api_key, days=days)
            g2b_filtered = filter_bids(g2b_bids, cfg=cfg)

            # 사립대
            uni_bids = fetch_university_bids()
            uni_filtered = filter_bids(uni_bids, match_any=True, cfg=cfg)

            all_bids = g2b_filtered + uni_filtered

            # 새 공고 감지
            prev_ids = set(b.get('id', '') for b in load_history())
            new_bids = [b for b in all_bids if b.get('id', '') not in prev_ids]
            self.new_count = len(new_bids)

            # 저장
            save_latest(all_bids)
            save_history(all_bids)

            self.bids = all_bids
            self.last_run_time = datetime.now()

            # 알림
            if new_bids:
                notify(
                    '새 대학 입찰공고',
                    f'{len(new_bids)}건의 새 공고가 등록되었습니다.',
                )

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
            self.status_var.set(f'완료 - {len(self.bids)}건 (나라장터+대학) | {now_str}')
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
        win.geometry('600x500')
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
        it_text = scrolledtext.ScrolledText(kw_frame, height=8, width=50)
        it_text.pack(fill=tk.BOTH, expand=True, pady=(4, 8))
        it_text.insert('1.0', '\n'.join(self.config.get('it_keywords', [])))

        ttk.Label(kw_frame, text='입찰 키워드 (한 줄에 하나):').pack(anchor=tk.W)
        bid_text = scrolledtext.ScrolledText(kw_frame, height=6, width=50)
        bid_text.pack(fill=tk.BOTH, expand=True, pady=(4, 8))
        bid_text.insert('1.0', '\n'.join(self.config.get('bid_keywords', [])))

        # === 저장 ===
        def _save():
            self.config['api_key'] = api_var.get().strip()
            self.config['search_days'] = days_var.get()
            self.config['it_keywords'] = [kw.strip() for kw in it_text.get('1.0', tk.END).strip().split('\n') if kw.strip()]
            self.config['bid_keywords'] = [kw.strip() for kw in bid_text.get('1.0', tk.END).strip().split('\n') if kw.strip()]
            save_config(self.config)
            messagebox.showinfo('설정', '저장되었습니다.', parent=win)
            win.destroy()

        ttk.Button(win, text='저장', command=_save).pack(pady=8)
