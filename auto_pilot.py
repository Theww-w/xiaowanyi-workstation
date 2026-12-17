"""Auto-Pilot: rotate user-selected products, enforce daily quota, save to Desktop/<product>, and auto-trigger GPT mix every 10 unused videos."""
import json
import subprocess
import tkinter as tk
from datetime import date
from pathlib import Path
from tkinter import messagebox as mb, ttk

import ai_client
import product_profiles


def _state_path(home: Path) -> Path:
    return home / '自动托管记录.local.json'


def _load_state(home: Path) -> dict:
    p = _state_path(home)
    if p.is_file():
        try:
            return json.loads(p.read_text())
        except Exception:
            pass
    return {'daily': {}, 'mixed': {}}


def _save_state(home: Path, state: dict):
    _state_path(home).write_text(json.dumps(state, ensure_ascii=False, indent=2))


def desktop_product_dir(product_name: str) -> Path:
    d = Path.home() / 'Desktop' / product_name
    d.mkdir(parents=True, exist_ok=True)
    return d


def trigger_gpt_mix_if_ready(home: Path, product_name: str, batch_size: int = 10):
    folder = desktop_product_dir(product_name)
    state = _load_state(home)
    used = set(state.get('mixed', {}).get(product_name, []))
    candidates = sorted(
        [p for p in folder.glob('*.mp4') if p.name not in used and not p.name.startswith('GPT混剪_')],
        key=lambda p: p.stat().st_mtime,
    )
    if len(candidates) < batch_size:
        return None
    batch = candidates[:batch_size]
    ordered = [str(p) for p in batch]
    try:
        key = ai_client.get_api_key('GPT')
        names = '\n'.join(f'{i}: {Path(p).name}' for i, p in enumerate(ordered))
        msg = [
            {'role': 'system', 'content': '你是专业电商剪辑师。根据文件名把片段按【钩子开头→产品展示→使用过程→结尾】排序，只返回JSON数组。'},
            {'role': 'user', 'content': names},
        ]
        from urllib.request import Request, urlopen
        req = Request(
            ai_client.RELAY_URL,
            json.dumps({'model': 'GPT-6.3 Astra', 'messages': msg, 'temperature': 0.2}).encode('utf-8'),
            {'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'},
        )
        with urlopen(req, timeout=60) as resp:
            res = json.load(resp)
        txt = res['choices'][0]['message']['content'].strip()
        idxs = json.loads(txt[txt.find('['):txt.rfind(']') + 1])
        if isinstance(idxs, list) and sorted(idxs) == list(range(len(ordered))):
            ordered = [ordered[i] for i in idxs]
    except Exception:
        pass

    out_idx = 1
    out_path = folder / f'GPT混剪_{product_name}_{out_idx}.mp4'
    while out_path.exists():
        out_idx += 1
        out_path = folder / f'GPT混剪_{product_name}_{out_idx}.mp4'

    concat_txt = folder / '.auto_mix_list.txt'
    concat_txt.write_text('\n'.join(f"file '{Path(p).resolve()}'" for p in ordered), encoding='utf-8')
    cmd = [
        'ffmpeg', '-y', '-f', 'concat', '-safe', '0', '-i', str(concat_txt),
        '-vf', "drawtext=text='此视频由AI生成':x=w-tw-20:y=h-th-20:fontsize=20:fontcolor=white@0.85:box=1:boxcolor=black@0.35",
        '-c:v', 'libx264', '-preset', 'fast', '-c:a', 'aac', str(out_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    concat_txt.unlink(missing_ok=True)
    if res.returncode == 0:
        state.setdefault('mixed', {}).setdefault(product_name, []).extend([p.name for p in batch])
        _save_state(home, state)
        return out_path
    return None


def open_auto_pilot(parent, home, submit_fn):
    home = Path(home)
    rows = product_profiles.catalog(home)
    products = sorted({r['型号'] for r in rows})
    prod_to_profile = {}
    for r in rows:
        prod_to_profile.setdefault(r['型号'], r['方案'])

    win = tk.Toplevel(parent)
    win.title('全自动轮换托管 · 每日限额 / 桌面分文件夹 / 满10条GPT混剪')
    win.geometry('620x540')

    frame = ttk.Frame(win, padding=14)
    frame.pack(fill='both', expand=True)

    ttk.Label(frame, text='1. 勾选参与轮换的产品（每次自动切换下一款）：', font=('PingFang SC', 12, 'bold')).pack(anchor='w')
    checks_frame = ttk.Frame(frame)
    checks_frame.pack(fill='both', expand=True, pady=6)
    vars_map = {}
    for i, name in enumerate(products):
        v = tk.BooleanVar(value=True)
        vars_map[name] = v
        ttk.Checkbutton(checks_frame, text=name, variable=v).grid(row=i // 2, column=i % 2, sticky='w', padx=10, pady=3)

    quota_row = ttk.Frame(frame)
    quota_row.pack(fill='x', pady=8)
    ttk.Label(quota_row, text='2. 每天每个产品生成条数：').pack(side='left')
    daily_var = tk.StringVar(value='10')
    ttk.Entry(quota_row, textvariable=daily_var, width=8).pack(side='left', padx=6)
    ttk.Label(quota_row, text='（满10条未剪辑视频自动触发 GPT 混剪，已剪辑的不重复使用）').pack(side='left')

    status_var = tk.StringVar(value='就绪：点击下方启动全自动轮换。')
    ttk.Label(frame, textvariable=status_var).pack(anchor='w', pady=6)

    def start_rotation():
        selected = [k for k, v in vars_map.items() if v.get()]
        if not selected:
            return mb.showwarning('未选产品', '请至少勾选一个产品。', parent=win)
        try:
            limit = max(1, int(daily_var.get().strip()))
        except ValueError:
            return mb.showerror('格式错误', '每日生成条数请填写正整数。', parent=win)

        today = date.today().isoformat()
        state = _load_state(home)
        day_counts = state.setdefault('daily', {}).setdefault(today, {})

        submitted = 0
        for prod in selected:
            if day_counts.get(prod, 0) >= limit:
                continue
            prof_name = prod_to_profile.get(prod)
            if prof_name:
                try:
                    product_profiles.switch(home, prof_name)
                except Exception:
                    pass
            dest = desktop_product_dir(prod)
            save_cfg_p = home / '成片保存.local.json'
            save_cfg = json.loads(save_cfg_p.read_text()) if save_cfg_p.is_file() else {}
            save_cfg['保存目录'] = str(dest)
            save_cfg_p.write_text(json.dumps(save_cfg, ensure_ascii=False, indent=2))

            submit_fn()
            day_counts[prod] = day_counts.get(prod, 0) + 1
            submitted += 1
            trigger_gpt_mix_if_ready(home, prod, 10)

        _save_state(home, state)
        if submitted == 0:
            status_var.set('今日所有选中产品均已达到每日生成上限。')
        else:
            status_var.set(f'本轮已提交 {submitted} 个产品生成任务，成片将自动存至桌面对应产品文件夹。')

    ttk.Button(frame, text='启动全自动轮换（提交一轮）', command=start_rotation).pack(anchor='e', pady=8)
    return win
