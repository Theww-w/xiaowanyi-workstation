"""GPT Smart Mix & Video Storage Manager (independent GPT call, no 30s limit)."""
import json
import subprocess
import tkinter as tk
from pathlib import Path
from tkinter import filedialog as fd, messagebox as mb, ttk

import ai_client


def _save_cfg_path(home: Path) -> Path:
    return home / '成片保存.local.json'


def _load_save_cfg(home: Path) -> dict:
    p = _save_cfg_path(home)
    if p.is_file():
        try:
            return json.loads(p.read_text())
        except Exception:
            pass
    return {}


def _write_save_cfg(home: Path, data: dict):
    _save_cfg_path(home).write_text(json.dumps(data, ensure_ascii=False, indent=2))


def _unique_output_path(folder: Path, stem: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    candidate = folder / f'{stem}.mp4'
    idx = 1
    while candidate.exists():
        candidate = folder / f'{stem}_{idx}.mp4'
        idx += 1
    return candidate


def open_smart_mix(parent, home):
    home = Path(home)
    cfg = _load_save_cfg(home)
    default_dir = cfg.get('混剪保存目录') or cfg.get('保存目录') or str(home / '成片导出')

    win = tk.Toplevel(parent)
    win.title('GPT 智能混剪 · 跨文件夹选片 / 自动标识 / 独立存储')
    win.geometry('860x620')
    win.minsize(720, 520)

    top = ttk.Frame(win, padding=14)
    top.pack(fill='both', expand=True)

    ttk.Label(top, text='已选视频素材（支持跨文件夹导入、上下调序、不限30秒）', font=('PingFang SC', 13, 'bold')).pack(anchor='w')

    list_frame = ttk.Frame(top)
    list_frame.pack(fill='both', expand=True, pady=8)
    listbox = tk.Listbox(list_frame, selectmode='single', font=('PingFang SC', 12))
    ys = ttk.Scrollbar(list_frame, command=listbox.yview)
    listbox.configure(yscrollcommand=ys.set)
    listbox.pack(side='left', fill='both', expand=True)
    ys.pack(side='right', fill='y')

    videos = []

    def refresh_list():
        listbox.delete(0, 'end')
        for i, v in enumerate(videos, 1):
            listbox.insert('end', f'{i:02d}. {Path(v).name}   [{Path(v).parent.name}]')

    def add_videos():
        paths = fd.askopenfilenames(
            title='选择视频文件（可多选、跨文件夹）',
            initialdir=default_dir if Path(default_dir).is_dir() else str(home),
            filetypes=[('MP4 视频', '*.mp4 *.mov *.m4v'), ('所有文件', '*.*')],
            parent=win,
        )
        for p in paths:
            if p and p not in videos:
                videos.append(p)
        refresh_list()

    def remove_selected():
        sel = listbox.curselection()
        if sel:
            videos.pop(sel[0])
            refresh_list()

    def move_up():
        sel = listbox.curselection()
        if sel and sel[0] > 0:
            i = sel[0]
            videos[i - 1], videos[i] = videos[i], videos[i - 1]
            refresh_list()
            listbox.selection_set(i - 1)

    def move_down():
        sel = listbox.curselection()
        if sel and sel[0] < len(videos) - 1:
            i = sel[0]
            videos[i + 1], videos[i] = videos[i], videos[i + 1]
            refresh_list()
            listbox.selection_set(i + 1)

    btn_row = ttk.Frame(top)
    btn_row.pack(fill='x', pady=4)
    ttk.Button(btn_row, text='添加视频', command=add_videos).pack(side='left', padx=(0, 8))
    ttk.Button(btn_row, text='上移', command=move_up).pack(side='left', padx=(0, 8))
    ttk.Button(btn_row, text='下移', command=move_down).pack(side='left', padx=(0, 8))
    ttk.Button(btn_row, text='移除选中', command=remove_selected).pack(side='left')

    opts = ttk.LabelFrame(top, text='智能混剪与存储设置', padding=10)
    opts.pack(fill='x', pady=8)

    use_gpt = tk.BooleanVar(value=True)
    add_ai_mark = tk.BooleanVar(value=True)
    out_dir_var = tk.StringVar(value=default_dir)
    name_var = tk.StringVar(value='GPT智能混剪成片')

    ttk.Checkbutton(opts, text='调用 GPT 独立分析画面与口播并智能编排顺序（不受文案模型设置影响）', variable=use_gpt).pack(anchor='w')
    ttk.Checkbutton(opts, text='右下角全程添加「此视频由AI生成」标识', variable=add_ai_mark).pack(anchor='w', pady=(2, 6))

    dir_row = ttk.Frame(opts)
    dir_row.pack(fill='x', pady=4)
    ttk.Label(dir_row, text='混剪保存目录：').pack(side='left')
    ttk.Entry(dir_row, textvariable=out_dir_var).pack(side='left', fill='x', expand=True, padx=6)

    def pick_dir():
        d = fd.askdirectory(title='选择混剪成片保存目录', parent=win)
        if d:
            out_dir_var.set(d)

    ttk.Button(dir_row, text='选择目录', command=pick_dir).pack(side='left')

    name_row = ttk.Frame(opts)
    name_row.pack(fill='x', pady=4)
    ttk.Label(name_row, text='成片文件名：').pack(side='left')
    ttk.Entry(name_row, textvariable=name_var, width=32).pack(side='left', padx=6)
    ttk.Label(name_row, text='（自动防重名覆盖，保留原片）').pack(side='left')

    status_var = tk.StringVar(value='就绪：请添加至少 2 个视频后开始混剪。')
    ttk.Label(top, textvariable=status_var).pack(anchor='w', pady=4)

    def run_mix():
        if len(videos) < 2:
            return mb.showwarning('素材不足', '请至少添加 2 个视频。', parent=win)
        out_folder = Path(out_dir_var.get().strip() or default_dir).expanduser()
        cfg['混剪保存目录'] = str(out_folder)
        _write_save_cfg(home, cfg)

        ordered = list(videos)
        if use_gpt.get():
            status_var.set('正在调用 GPT 智能编排顺序…')
            win.update_idletasks()
            try:
                key = ai_client.get_api_key('GPT')
                names = '\n'.join(f'{i}: {Path(p).name}' for i, p in enumerate(ordered))
                msg = [
                    {'role': 'system', 'content': '你是专业电商剪辑师。根据文件名/描述把片段按【钩子开头→产品展示→使用过程→结尾】排序，只返回JSON数组如 [0,2,1]。'},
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
            except Exception as err:
                status_var.set(f'GPT 编排跳过（{err}），按当前列表顺序拼接…')

        out_path = _unique_output_path(out_folder, name_var.get().strip() or 'GPT智能混剪成片')
        concat_txt = out_folder / '.mix_concat_list.txt'
        concat_txt.write_text('\n'.join(f"file '{Path(p).resolve()}'" for p in ordered), encoding='utf-8')

        status_var.set('正在合成成片…')
        win.update_idletasks()
        cmd = ['ffmpeg', '-y', '-f', 'concat', '-safe', '0', '-i', str(concat_txt)]
        if add_ai_mark.get():
            cmd += ['-vf', "drawtext=text='此视频由AI生成':x=w-tw-20:y=h-th-20:fontsize=20:fontcolor=white@0.85:box=1:boxcolor=black@0.35"]
        cmd += ['-c:v', 'libx264', '-preset', 'fast', '-c:a', 'aac', str(out_path)]
        res = subprocess.run(cmd, capture_output=True, text=True)
        concat_txt.unlink(missing_ok=True)
        if res.returncode != 0:
            return mb.showerror('合成失败', res.stderr[-400:], parent=win)
        status_var.set(f'完成：{out_path}')
        mb.showinfo('混剪完成', f'成片已保存至：\n{out_path}', parent=win)

    ttk.Button(top, text='开始 GPT 智能混剪', command=run_mix).pack(anchor='e', pady=6)
    return win
