"""Offline neon parkour mini-game for waiting during video generation."""
import json
import math
import random
import tkinter as tk
from pathlib import Path
from tkinter import ttk

BEST_FILE = Path(__file__).resolve().parent / 'parkour_best.json'

THEMES = [
    {
        'name': '晨曦绿野',
        'sky': '#e5f5ec',
        'sky_band': '#d2ecde',
        'sun': '#ffd479',
        'hill_far': '#b7dec9',
        'hill_near': '#8fc7ab',
        'ground': '#255c44',
        'ground_top': '#34a06d',
        'line': '#4cc48a',
        'player': '#124e38',
        'scarf': '#ff6b57',
        'text': '#133d2e',
    },
    {
        'name': '日落都市',
        'sky': '#fce7d6',
        'sky_band': '#f9cfb6',
        'sun': '#ff8e53',
        'hill_far': '#e6a89c',
        'hill_near': '#c97b84',
        'ground': '#4d2c3c',
        'ground_top': '#d96b52',
        'line': '#ff9f6e',
        'player': '#2a1a2e',
        'scarf': '#ffd166',
        'text': '#4a1f2b',
    },
    {
        'name': '霓虹夜跑',
        'sky': '#11192e',
        'sky_band': '#1a2542',
        'sun': '#7ee8fa',
        'hill_far': '#223154',
        'hill_near': '#2d416e',
        'ground': '#0d1324',
        'ground_top': '#00d9a6',
        'line': '#38f9d7',
        'player': '#f4f9ff',
        'scarf': '#ff4d94',
        'text': '#dff9ff',
    },
    {
        'name': '极光冲刺',
        'sky': '#12222c',
        'sky_band': '#1a3846',
        'sun': '#b8ff65',
        'hill_far': '#214d57',
        'hill_near': '#2d6a6b',
        'ground': '#0e1b22',
        'ground_top': '#7cf7b4',
        'line': '#c4ff7a',
        'player': '#ffffff',
        'scarf': '#ff9a3c',
        'text': '#e8fff2',
    },
]


def _load_best():
    try:
        if BEST_FILE.is_file():
            return int(json.loads(BEST_FILE.read_text('utf-8')).get('best', 0))
    except (OSError, ValueError, TypeError):
        pass
    return 0


def _save_best(score):
    try:
        BEST_FILE.write_text(json.dumps({'best': int(score)}, ensure_ascii=False), encoding='utf-8')
    except OSError:
        pass


def open_parkour(parent):
    W, H = 760, 420
    GROUND_Y = 340
    PLAYER_X = 128

    win = tk.Toplevel(parent)
    win.title('等候小憩 · 霓虹跑酷')
    win.resizable(False, False)
    win.configure(bg='#edf7f0')

    hud_var = tk.StringVar()
    top = tk.Frame(win, bg='#edf7f0')
    top.pack(fill='x', padx=16, pady=(10, 6))
    ttk.Label(top, textvariable=hud_var, font=('PingFang SC', 13, 'bold')).pack(side='left')
    ttk.Label(top, text='空格/↑/点击 跳跃(支持二段跳) · ↓/S 滑铲/速降 · P 暂停 · 回车重开', font=('PingFang SC', 11)).pack(side='right')

    canvas = tk.Canvas(win, width=W, height=H, bg='#e5f5ec', highlightthickness=0)
    canvas.pack(padx=14, pady=(0, 12))

    st = {
        'timer': None,
        'paused': False,
        'dead': False,
        'started': False,
        'best': _load_best(),
        'score': 0.0,
        'coins': 0,
        'combo': 0,
        'speed': 6.4,
        'frame': 0,
        'y': float(GROUND_Y),
        'vy': 0.0,
        'jumps': 0,
        'duck': False,
        'duck_hold': 0,
        'shield': False,
        'boost': 0,
        'invuln': 0,
        'obstacles': [],
        'items': [],
        'particles': [],
        'floats': [],
        'clouds': [(120, 74, 48), (360, 56, 62), (610, 88, 52)],
        'spawn_cd': 45,
        'item_cd': 32,
        'ground_scroll': 0.0,
        'bg_scroll': 0.0,
    }

    def spawn_particles(x, y, color, count=8, speed=3.5):
        for _ in range(count):
            ang = random.uniform(0, math.tau)
            sp = random.uniform(1.0, speed)
            st['particles'].append({
                'x': x,
                'y': y,
                'vx': math.cos(ang) * sp,
                'vy': math.sin(ang) * sp - 1.2,
                'life': random.randint(12, 22),
                'r': random.uniform(2.5, 5.2),
                'color': color,
            })

    def add_float(x, y, text, color='#ff9f1c'):
        st['floats'].append({'x': x, 'y': y, 'text': text, 'color': color, 'life': 28})

    def reset():
        st.update(
            paused=False,
            dead=False,
            started=True,
            score=0.0,
            coins=0,
            combo=0,
            speed=6.4,
            frame=0,
            y=float(GROUND_Y),
            vy=0.0,
            jumps=0,
            duck=False,
            duck_hold=0,
            shield=False,
            boost=0,
            invuln=0,
            obstacles=[],
            items=[],
            particles=[],
            floats=[],
            spawn_cd=42,
            item_cd=26,
            ground_scroll=0.0,
            bg_scroll=0.0,
        )

    def do_jump(*_):
        if st['dead']:
            reset()
            return 'break'
        if not st['started']:
            st['started'] = True
        if st['paused']:
            st['paused'] = False
            return 'break'
        if st['jumps'] < 2:
            st['duck'] = False
            st['duck_hold'] = 0
            st['vy'] = -13.4 if st['jumps'] == 0 else -12.0
            st['jumps'] += 1
            color = '#38f9d7' if st['jumps'] == 2 else '#ffffff'
            spawn_particles(PLAYER_X, st['y'] - 4, color, count=9 if st['jumps'] == 2 else 6, speed=4.0)
        return 'break'

    def do_duck_press(*_):
        if st['dead'] or st['paused']:
            return 'break'
        if not st['started']:
            st['started'] = True
        if st['y'] < GROUND_Y - 1:
            # Fast-fall in midair
            st['vy'] = max(st['vy'], 13.5)
            st['duck'] = True
            st['duck_hold'] = 14
        else:
            st['duck'] = True
            st['duck_hold'] = 18
        return 'break'

    def on_key_press(event):
        k = event.keysym
        if k in ('space', 'Up', 'w', 'W'):
            return do_jump()
        if k in ('Down', 's', 'S'):
            return do_duck_press()
        if k in ('p', 'P'):
            if st['started'] and not st['dead']:
                st['paused'] = not st['paused']
            return 'break'
        if k in ('Return', 'r', 'R'):
            reset()
            return 'break'

    def on_key_release(event):
        if event.keysym in ('Down', 's', 'S'):
            st['duck'] = False

    def player_box():
        crouching = (st['duck'] or st['duck_hold'] > 0) and st['y'] >= GROUND_Y - 2
        pw = 30 if crouching else 24
        ph = 24 if crouching else 46
        return (PLAYER_X - pw / 2, st['y'] - ph, PLAYER_X + pw / 2, st['y'])

    def spawn_obstacle():
        kind = random.choices(['crate', 'tall', 'drone', 'double'], weights=[35, 25, 25, 15], k=1)[0]
        x = W + 40
        if kind == 'crate':
            st['obstacles'].append({'kind': 'crate', 'x': x, 'y': GROUND_Y - 38, 'w': 34, 'h': 38})
        elif kind == 'tall':
            st['obstacles'].append({'kind': 'tall', 'x': x, 'y': GROUND_Y - 68, 'w': 30, 'h': 68})
        elif kind == 'double':
            st['obstacles'].append({'kind': 'crate', 'x': x, 'y': GROUND_Y - 38, 'w': 32, 'h': 38})
            st['obstacles'].append({'kind': 'crate', 'x': x + 36, 'y': GROUND_Y - 46, 'w': 32, 'h': 46})
        else:
            # Flying drone at head height -> duck under or double-jump over!
            st['obstacles'].append({'kind': 'drone', 'x': x, 'y': GROUND_Y - 66, 'w': 48, 'h': 26, 'phase': random.uniform(0, 6.28)})

    def spawn_item():
        roll = random.random()
        x = W + 60
        if roll < 0.11 and not st['shield']:
            st['items'].append({'kind': 'shield', 'x': x, 'y': GROUND_Y - random.choice([48, 96, 128]), 'r': 13})
        elif roll < 0.19 and st['boost'] <= 0:
            st['items'].append({'kind': 'boost', 'x': x, 'y': GROUND_Y - random.choice([54, 108]), 'r': 13})
        else:
            arc_y = random.choice([GROUND_Y - 36, GROUND_Y - 84, GROUND_Y - 118])
            count = random.choice([3, 4, 5])
            for i in range(count):
                dy = -math.sin(i / max(1, count - 1) * math.pi) * 26 if count >= 3 else 0
                st['items'].append({'kind': 'coin', 'x': x + i * 32, 'y': arc_y + dy, 'r': 10})

    def update():
        if not st['started'] or st['paused'] or st['dead']:
            return
        st['frame'] += 1
        cur_speed = st['speed'] * (1.55 if st['boost'] > 0 else 1.0)
        st['speed'] = min(13.2, 6.4 + st['score'] / 420.0)
        st['score'] += cur_speed * 0.085
        if st['score'] > st['best']:
            st['best'] = int(st['score'])
        st['ground_scroll'] = (st['ground_scroll'] + cur_speed) % 48
        st['bg_scroll'] = (st['bg_scroll'] + cur_speed * 0.25) % W

        if st['boost'] > 0:
            st['boost'] -= 1
            if st['frame'] % 2 == 0:
                spawn_particles(PLAYER_X - 10, st['y'] - 22, '#ffd166', count=2, speed=2.6)
        if st['invuln'] > 0:
            st['invuln'] -= 1
        if st['duck_hold'] > 0:
            st['duck_hold'] -= 1

        # Physics
        st['vy'] += 0.72
        st['y'] += st['vy']
        if st['y'] >= GROUND_Y:
            if st['jumps'] > 0:
                spawn_particles(PLAYER_X, GROUND_Y - 2, '#9ed9be', count=4, speed=2.2)
            st['y'] = float(GROUND_Y)
            st['vy'] = 0.0
            st['jumps'] = 0

        # Clouds
        st['clouds'] = [((cx - cur_speed * 0.18) if cx > -80 else W + 60, cy, cw) for cx, cy, cw in st['clouds']]

        # Spawn obstacles & items
        st['spawn_cd'] -= 1
        if st['spawn_cd'] <= 0:
            spawn_obstacle()
            min_gap = max(34, int(68 - st['speed'] * 2.5))
            st['spawn_cd'] = random.randint(min_gap, min_gap + 34)

        st['item_cd'] -= 1
        if st['item_cd'] <= 0:
            spawn_item()
            st['item_cd'] = random.randint(46, 86)

        px1, py1, px2, py2 = player_box()
        # Slightly forgiving hitbox
        hx1, hy1, hx2, hy2 = px1 + 4, py1 + 4, px2 - 4, py2 - 2

        # Move obstacles & collide
        kept_obs = []
        for ob in st['obstacles']:
            ob['x'] -= cur_speed * (1.14 if ob['kind'] == 'drone' else 1.0)
            oy = ob['y'] + (math.sin(st['frame'] * 0.16 + ob['phase']) * 5 if ob['kind'] == 'drone' else 0)
            ox1, oy1, ox2, oy2 = ob['x'], oy, ob['x'] + ob['w'], oy + ob['h']
            if ox2 < -40:
                continue
            hit = not (hx2 < ox1 or hx1 > ox2 or hy2 < oy1 or hy1 > oy2)
            if hit:
                if st['boost'] > 0:
                    st['score'] += 25
                    spawn_particles((ox1 + ox2) / 2, (oy1 + oy2) / 2, '#ff9f1c', count=12, speed=5.0)
                    add_float(ox1, oy1 - 10, '撞碎 +25', '#ffd166')
                    continue
                elif st['invuln'] > 0:
                    pass
                elif st['shield']:
                    st['shield'] = False
                    st['invuln'] = 45
                    spawn_particles(PLAYER_X, st['y'] - 24, '#4cc9f0', count=16, speed=5.5)
                    add_float(PLAYER_X, st['y'] - 56, '护盾抵挡!', '#4cc9f0')
                    continue
                else:
                    st['dead'] = True
                    _save_best(st['best'])
                    spawn_particles(PLAYER_X, st['y'] - 24, '#ff595e', count=20, speed=5.5)
                    kept_obs.append(ob)
                    continue
            kept_obs.append(ob)
        st['obstacles'] = kept_obs

        # Move items & collect
        kept_items = []
        for it in st['items']:
            it['x'] -= cur_speed
            if it['x'] < -30:
                continue
            r = it['r']
            hit = not (px2 < it['x'] - r or px1 > it['x'] + r or py2 < it['y'] - r or py1 > it['y'] + r)
            if hit:
                if it['kind'] == 'coin':
                    st['coins'] += 1
                    st['combo'] += 1
                    gain = 15 + min(15, st['combo'] * 2)
                    st['score'] += gain
                    spawn_particles(it['x'], it['y'], '#ffd166', count=6, speed=3.0)
                    add_float(it['x'], it['y'] - 12, f'+{gain}', '#f59f00')
                elif it['kind'] == 'shield':
                    st['shield'] = True
                    spawn_particles(it['x'], it['y'], '#4cc9f0', count=12, speed=4.0)
                    add_float(it['x'], it['y'] - 14, '获得护盾!', '#0096c7')
                elif it['kind'] == 'boost':
                    st['boost'] = 170
                    spawn_particles(it['x'], it['y'], '#ffbe0b', count=14, speed=4.8)
                    add_float(it['x'], it['y'] - 14, '无敌冲刺!', '#ff7b00')
                continue
            kept_items.append(it)
        st['items'] = kept_items

        # Update particles & float text
        st['particles'] = [
            {**p, 'x': p['x'] + p['vx'], 'y': p['y'] + p['vy'], 'vy': p['vy'] + 0.16, 'life': p['life'] - 1}
            for p in st['particles'] if p['life'] > 1
        ]
        st['floats'] = [
            {**f, 'y': f['y'] - 1.1, 'life': f['life'] - 1}
            for f in st['floats'] if f['life'] > 1
        ]

    def draw():
        canvas.delete('all')
        theme = THEMES[int(st['score'] // 500) % len(THEMES)]
        # Sky
        canvas.create_rectangle(0, 0, W, H, fill=theme['sky'], outline='')
        canvas.create_rectangle(0, 140, W, GROUND_Y, fill=theme['sky_band'], outline='')
        # Sun / Moon
        canvas.create_oval(W - 145, 36, W - 85, 96, fill=theme['sun'], outline='')
        # Clouds
        cloud_col = '#ffffff' if theme['name'] in ('晨曦绿野', '日落都市') else '#2f4570'
        for cx, cy, cw in st['clouds']:
            canvas.create_oval(cx, cy, cx + cw, cy + 20, fill=cloud_col, outline='')
            canvas.create_oval(cx + cw * 0.25, cy - 10, cx + cw * 0.85, cy + 16, fill=cloud_col, outline='')

        # Parallax skyline / hills
        off = st['bg_scroll']
        for k in range(-1, 6):
            bx = k * 190 - (off % 190)
            canvas.create_polygon(bx, GROUND_Y, bx + 95, GROUND_Y - 82, bx + 190, GROUND_Y, fill=theme['hill_far'], outline='')
        for k in range(-1, 7):
            bx = k * 145 - ((off * 1.6) % 145)
            bh = 36 + (k % 3) * 18
            canvas.create_rectangle(bx + 18, GROUND_Y - bh, bx + 112, GROUND_Y, fill=theme['hill_near'], outline='')

        # Ground track
        canvas.create_rectangle(0, GROUND_Y, W, H, fill=theme['ground'], outline='')
        canvas.create_rectangle(0, GROUND_Y, W, GROUND_Y + 7, fill=theme['ground_top'], outline='')
        for gx in range(-48, W + 48, 48):
            sx = gx - st['ground_scroll']
            canvas.create_line(sx, GROUND_Y + 24, sx + 22, GROUND_Y + 24, fill=theme['line'], width=3)

        # Items
        for it in st['items']:
            x, y, r = it['x'], it['y'], it['r']
            if it['kind'] == 'coin':
                canvas.create_oval(x - r, y - r, x + r, y + r, fill='#ffd166', outline='#e09f3e', width=2)
                canvas.create_text(x, y, text='★', fill='#b5651d', font=('Helvetica', 10, 'bold'))
            elif it['kind'] == 'shield':
                canvas.create_oval(x - r, y - r, x + r, y + r, fill='#4cc9f0', outline='#ffffff', width=2)
                canvas.create_text(x, y, text='盾', fill='#03045e', font=('PingFang SC', 10, 'bold'))
            elif it['kind'] == 'boost':
                canvas.create_oval(x - r, y - r, x + r, y + r, fill='#ff9f1c', outline='#fff3b0', width=2)
                canvas.create_text(x, y, text='⚡', fill='#ffffff', font=('Helvetica', 11, 'bold'))

        # Obstacles
        for ob in st['obstacles']:
            oy = ob['y'] + (math.sin(st['frame'] * 0.16 + ob['phase']) * 5 if ob['kind'] == 'drone' else 0)
            x1, y1, x2, y2 = ob['x'], oy, ob['x'] + ob['w'], oy + ob['h']
            if ob['kind'] == 'drone':
                canvas.create_rectangle(x1, y1 + 4, x2, y2, fill='#ef476f', outline='#ffffff', width=2)
                canvas.create_oval(x1 + 8, y1 + 9, x1 + 18, y1 + 19, fill='#ffe66d', outline='')
                canvas.create_line(x1 - 5, y1 + 2, x1 + 16, y1 + 2, fill='#ffffff', width=2)
                canvas.create_line(x2 - 16, y1 + 2, x2 + 5, y1 + 2, fill='#ffffff', width=2)
            elif ob['kind'] == 'tall':
                canvas.create_rectangle(x1, y1, x2, y2, fill='#d90429', outline='#ffccd5', width=2)
                for sy in range(int(y1) + 12, int(y2) - 4, 14):
                    canvas.create_line(x1 + 4, sy, x2 - 4, sy, fill='#ffd166', width=3)
            else:
                canvas.create_rectangle(x1, y1, x2, y2, fill='#e76f51', outline='#fff1e6', width=2)
                canvas.create_line(x1 + 4, y1 + 4, x2 - 4, y2 - 4, fill='#fff1e6', width=2)
                canvas.create_line(x2 - 4, y1 + 4, x1 + 4, y2 - 4, fill='#fff1e6', width=2)

        # Player
        px1, py1, px2, py2 = player_box()
        cx = (px1 + px2) / 2
        crouching = (st['duck'] or st['duck_hold'] > 0) and st['y'] >= GROUND_Y - 2
        blink = st['invuln'] > 0 and (st['frame'] // 3) % 2 == 0
        if not blink:
            if st['boost'] > 0:
                canvas.create_oval(px1 - 12, py1 - 8, px2 + 12, py2 + 6, outline='#ffd166', width=3)
            if st['shield']:
                canvas.create_oval(px1 - 10, py1 - 10, px2 + 10, py2 + 6, outline='#4cc9f0', width=3)
            # Scarf trail
            wave = math.sin(st['frame'] * 0.4) * 4
            canvas.create_polygon(cx - 4, py1 + 12, cx - 24, py1 + 10 + wave, cx - 20, py1 + 18 + wave, fill=theme['scarf'], outline='')
            if crouching:
                # Sliding pose
                canvas.create_rectangle(px1, py1 + 4, px2, py2 - 2, fill=theme['player'], outline='')
                canvas.create_oval(px2 - 14, py1 - 4, px2, py1 + 10, fill=theme['player'], outline='')
                canvas.create_oval(px2 - 6, py1, px2 - 2, py1 + 4, fill='#ffffff', outline='')
            else:
                # Head + body + animated legs
                canvas.create_oval(cx - 9, py1, cx + 9, py1 + 18, fill=theme['player'], outline='')
                canvas.create_oval(cx + 2, py1 + 5, cx + 6, py1 + 9, fill='#ffffff', outline='')
                canvas.create_rectangle(cx - 7, py1 + 18, cx + 7, py2 - 13, fill=theme['player'], outline='')
                leg_swing = math.sin(st['frame'] * 0.45) * 9 if st['y'] >= GROUND_Y - 1 else 6
                canvas.create_line(cx - 2, py2 - 13, cx - 2 + leg_swing, py2, fill=theme['player'], width=4)
                canvas.create_line(cx + 2, py2 - 13, cx + 2 - leg_swing, py2, fill=theme['player'], width=4)

        # Particles & float text
        for p in st['particles']:
            r = p['r'] * (p['life'] / 22.0)
            canvas.create_oval(p['x'] - r, p['y'] - r, p['x'] + r, p['y'] + r, fill=p['color'], outline='')
        for f in st['floats']:
            canvas.create_text(f['x'], f['y'], text=f['text'], fill=f['color'], font=('PingFang SC', 12, 'bold'))

        # Status overlay
        if not st['started']:
            canvas.create_rectangle(W / 2 - 205, H / 2 - 58, W / 2 + 205, H / 2 + 58, fill='#0f2b21', outline='#4cc48a', width=2)
            canvas.create_text(W / 2, H / 2 - 18, text='霓虹跑酷 · 等视频来一局！', fill='#ffffff', font=('PingFang SC', 18, 'bold'))
            canvas.create_text(W / 2, H / 2 + 18, text='按 空格 / ↑ / 点击画面 开始起跑', fill='#9ef0c9', font=('PingFang SC', 13))
        elif st['paused']:
            canvas.create_rectangle(W / 2 - 130, H / 2 - 42, W / 2 + 130, H / 2 + 42, fill='#0f2b21', outline='#4cc48a', width=2)
            canvas.create_text(W / 2, H / 2, text='已暂停 · 按 P 继续', fill='#ffffff', font=('PingFang SC', 16, 'bold'))
        elif st['dead']:
            canvas.create_rectangle(W / 2 - 190, H / 2 - 64, W / 2 + 190, H / 2 + 64, fill='#1b1526', outline='#ff6b6b', width=2)
            canvas.create_text(W / 2, H / 2 - 24, text='撞到障碍啦！', fill='#ff8585', font=('PingFang SC', 19, 'bold'))
            canvas.create_text(W / 2, H / 2 + 4, text=f'本局得分 {int(st["score"])}  ·  最高纪录 {st["best"]}', fill='#ffffff', font=('PingFang SC', 13))
            canvas.create_text(W / 2, H / 2 + 34, text='按 空格 / 回车 / 点击画面 再来一局', fill='#ffd166', font=('PingFang SC', 12))

        tags = []
        if st['shield']:
            tags.append('🛡️护盾')
        if st['boost'] > 0:
            tags.append(f'⚡冲刺 {st["boost"] // 60 + 1}s')
        hud_var.set(f'得分 {int(st["score"])}  |  最高 {st["best"]}  |  金币 {st["coins"]}  |  {theme["name"]}' + ('  ·  ' + ' '.join(tags) if tags else ''))

    def tick():
        if not win.winfo_exists():
            return
        update()
        draw()
        st['timer'] = win.after(16, tick)

    def close():
        _save_best(st['best'])
        if st['timer']:
            win.after_cancel(st['timer'])
        win.destroy()

    win.bind('<KeyPress>', on_key_press)
    win.bind('<KeyRelease>', on_key_release)
    canvas.bind('<Button-1>', do_jump)
    win.protocol('WM_DELETE_WINDOW', close)
    draw()
    tick()
    win.focus_set()
    return win
