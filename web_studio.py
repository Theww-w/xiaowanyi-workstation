"""Full-featured native Web UI backend for Xiaowanyi Workstation (zero extra dependencies)."""
import cgi
import json
import mimetypes
import secrets
import subprocess
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HOME = Path(__file__).resolve().parent
sys.path.insert(0, str(HOME))


def _read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text('utf-8'))
    except Exception:
        return {} if default is None else default


def _save_json(path, obj):
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding='utf-8')


def _ref_lib_dir(cfg):
    cat = str(cfg.get('产品分类') or cfg.get('当前产品方案') or '默认').strip()
    d = HOME / '参考视频预备库' / cat
    d.mkdir(parents=True, exist_ok=True)
    return d


def _list_batches(limit=30):
    root = HOME / '创作版本'
    if not root.is_dir():
        return []
    dirs = sorted([d for d in root.glob('*/*') if d.is_dir()], key=lambda p: p.stat().st_mtime, reverse=True)[:limit]
    rows = []
    for d in dirs:
        job = _read_json(d / '创作任务.json', {})
        exp = _read_json(d / '成片保存.json', {})
        err = (d / '错误报告.txt').read_text('utf-8').strip() if (d / '错误报告.txt').is_file() else ''
        prog = _read_json(d / '分段进度.json', {})
        clip = exp.get('统一保存视频') or exp.get('原视频') or ''
        if clip and not Path(clip).is_file():
            clip = ''
        if not clip:
            mp4s = list((d / '03_H3生成视频').glob('*.mp4')) if (d / '03_H3生成视频').is_dir() else []
            if mp4s:
                clip = str(mp4s[0])
        status = '已完成' if clip else ('失败/待核对' if err else ('已取消' if (d / '取消.flag').is_file() else '生成中'))
        rows.append({
            'name': d.name,
            'product': job.get('产品', ''),
            'type': job.get('视频类型', ''),
            'seconds': job.get('指定秒数') or job.get('豆包长片总秒') or '',
            'status': status,
            'progress': f"{prog.get('已完成', 0)}/{prog.get('总段数', 1)}" if prog else '',
            'error': err[:180],
            'clip': clip,
        })
    return rows


HTML = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>小顽意 · 网页创作工作站</title>
<style>
body{font-family:-apple-system,BlinkMacSystemFont,"PingFang SC",sans-serif;background:#f5f7fa;color:#1f2937;margin:0;padding:20px}
.wrap{max-width:1020px;margin:0 auto}
.card{background:#fff;border-radius:12px;padding:18px 20px;margin-bottom:14px;box-shadow:0 2px 8px rgba(0,0,0,.06)}
h1{margin:0 0 14px;font-size:20px} h3{margin:0 0 10px;font-size:15px}
.row{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-bottom:10px}
select,input,button{padding:7px 11px;border-radius:8px;border:1px solid #d1d5db;font-size:13px}
button{cursor:pointer;background:#fff} button.go{background:#10b981;color:#fff;border:none;font-weight:600;padding:9px 18px}
button.blue{background:#2563eb;color:#fff;border:none;font-weight:600;padding:8px 14px}
table{width:100%;border-collapse:collapse;font-size:13px}
th,td{padding:9px 8px;border-bottom:1px solid #e5e7eb;text-align:left}
.tag{display:inline-block;padding:2px 8px;border-radius:99px;font-size:12px;background:#e5e7eb}
.ok{background:#d1fae5;color:#065f46}.err{background:#fee2e2;color:#991b1b}.run{background:#dbeafe;color:#1e40af}
</style></head><body><div class="wrap">
<div class="card"><h1>小顽意 · 网页创作工作站</h1>
<div class="row">
  <label>产品方案 <select id="profile" onchange="loadState()"></select></label>
  <label>视频类型 <select id="vtype"><option>口播带货</option><option>功能演示</option><option>达人开箱视频</option><option>剧情种草</option><option>使用教程</option><option>细节展示</option></select></label>
  <label>生成渠道 <select id="channel"><option value="豆包API">Seed API</option><option value="RunningHub">H3 · RunningHub</option></select></label>
  <label>Seed时长 <select id="sec"><option value="">随机15-30秒</option><option value="14">14秒</option><option value="15">15秒</option><option value="20">20秒</option><option value="25">25秒</option><option value="30">30秒</option></select></label>
</div>
<div class="row">
  <label><input type="checkbox" id="silent"> 无音频纯画面</label>
  <label>对标视频(选填) <input type="file" id="refvid" accept="video/*"></label>
  <button class="go" onclick="startTask(false)">开始制作视频</button>
  <button class="blue" onclick="startTask(true)">根据参考视频生成</button>
  <span id="msg" style="color:#059669;font-size:13px"></span>
</div>
<div class="row">
  <span>预备库：<b id="refcount">0</b> 条</span>
  <input type="file" id="libvid" accept="video/*">
  <button onclick="uploadRefLib()">上传到预备库</button>
  <button onclick="toggleKeys()">API 密钥设置</button>
</div>
<div id="keysbox" style="display:none;padding-top:8px;border-top:1px solid #eee">
  <div class="row">
    <input id="k_doubao" type="password" placeholder="Seed/豆包 API Key（留空不改）">
    <input id="k_rh" type="password" placeholder="RunningHub Key（留空不改）">
    <input id="k_ds" type="password" placeholder="DeepSeek Key（留空不改）">
    <button onclick="saveKeys()">保存密钥</button>
  </div>
</div></div>
<div class="card">
  <div class="row" style="justify-content:space-between">
    <b>任务进度与成片（勾选多条可点「一键衔接成片」）</b>
    <div class="row" style="margin:0"><button class="blue" onclick="joinClips()">一键衔接成片(加转场+字幕+AI水印)</button><button onclick="loadState()">刷新</button></div>
  </div>
  <table><thead><tr><th>选</th><th>批次</th><th>产品/类型</th><th>时长</th><th>状态</th><th>操作</th></tr></thead><tbody id="tbody"></tbody></table>
</div></div>
<script>
async function loadState(){
  const r = await fetch('/api/state'); const d = await r.json();
  const sel = document.getElementById('profile');
  if(!sel.options.length){
    d.profiles.forEach(p=>{const o=document.createElement('option');o.value=p['方案'];o.textContent=p['分类']+' / '+p['型号'];sel.appendChild(o);});
    sel.value = d.current_profile || (d.profiles[0]&&d.profiles[0]['方案']) || '';
  }
  document.getElementById('vtype').value = d.video_type || '口播带货';
  document.getElementById('channel').value = d.channel || '豆包API';
  document.getElementById('sec').value = d.seed_sec || '';
  document.getElementById('silent').checked = !!d.silent;
  document.getElementById('refcount').textContent = d.ref_count || 0;
  const tb = document.getElementById('tbody'); tb.innerHTML='';
  d.batches.forEach(b=>{
    const cls = b.status==='已完成'?'ok':(b.status.includes('失败')?'err':'run');
    const chk = b.clip ? `<input type="checkbox" class="jchk" value="${b.clip}">` : '';
    const dl = b.clip ? `<a href="/api/download?path=${encodeURIComponent(b.clip)}" target="_blank">下载成片</a>` : (b.error?`<span title="${b.error}">查看错误</span>`:'');
    tb.innerHTML += `<tr><td>${chk}</td><td>${b.name}</td><td>${b.product} · ${b.type}</td><td>${b.seconds||'-'}秒</td><td><span class="tag ${cls}">${b.status} ${b.progress}</span></td><td>${dl}</td></tr>`;
  });
}
async function startTask(fromLib){
  document.getElementById('msg').textContent = '正在提交...';
  const fd = new FormData();
  fd.append('profile', document.getElementById('profile').value);
  fd.append('vtype', document.getElementById('vtype').value);
  fd.append('channel', document.getElementById('channel').value);
  fd.append('sec', document.getElementById('sec').value);
  fd.append('silent', document.getElementById('silent').checked ? '1' : '0');
  fd.append('from_lib', fromLib ? '1' : '0');
  const f = document.getElementById('refvid').files[0];
  if(f && !fromLib) fd.append('refvid', f);
  const r = await fetch('/api/start', {method:'POST', body: fd});
  const res = await r.json();
  document.getElementById('msg').textContent = res.ok ? ('已提交：'+res.batch) : ('失败：'+res.error);
  loadState();
}
async function uploadRefLib(){
  const f = document.getElementById('libvid').files[0];
  if(!f) return alert('请先选择视频');
  const fd = new FormData(); fd.append('profile', document.getElementById('profile').value); fd.append('file', f);
  const r = await fetch('/api/upload_ref', {method:'POST', body: fd});
  const res = await r.json();
  document.getElementById('msg').textContent = res.ok ? ('已加入预备库，共 '+res.count+' 条') : ('失败：'+res.error);
  loadState();
}
async function joinClips(){
  const clips = [...document.querySelectorAll('.jchk:checked')].map(x=>x.value);
  if(clips.length < 2) return alert('请至少勾选 2 条已完成成片');
  document.getElementById('msg').textContent = '正在拼接转场+字幕+AI水印...';
  const r = await fetch('/api/join', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({clips})});
  const res = await r.json();
  if(res.ok){
    document.getElementById('msg').innerHTML = `拼接完成：<a href="/api/download?path=${encodeURIComponent(res.output)}" target="_blank">点击下载成片</a>`;
  } else document.getElementById('msg').textContent = '拼接失败：'+res.error;
}
function toggleKeys(){ const b=document.getElementById('keysbox'); b.style.display=b.style.display==='none'?'block':'none'; }
async function saveKeys(){
  const r = await fetch('/api/keys', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({
    Doubao: document.getElementById('k_doubao').value,
    RunningHub: document.getElementById('k_rh').value,
    DeepSeek: document.getElementById('k_ds').value,
  })});
  const res = await r.json();
  document.getElementById('msg').textContent = res.ok ? 'API 密钥已保存' : ('失败：'+res.error);
}
loadState(); setInterval(loadState, 8000);
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def _json(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == '/':
            body = HTML.encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif parsed.path == '/api/state':
            from product_profiles import catalog
            cfg = _read_json(HOME / '自动工作.local.json', {})
            ref_d = _ref_lib_dir(cfg)
            ref_cnt = len([p for p in ref_d.iterdir() if p.is_file() and p.suffix.lower() in ('.mp4', '.mov', '.mkv', '.webm')])
            self._json(200, {
                'profiles': catalog(HOME),
                'current_profile': cfg.get('当前产品方案', ''),
                'video_type': cfg.get('视频类型', '口播带货'),
                'channel': cfg.get('视频生成渠道', '豆包API'),
                'seed_sec': str(cfg.get('豆包指定秒数') or ''),
                'silent': bool(cfg.get('无音频模式')),
                'ref_count': ref_cnt,
                'batches': _list_batches(),
            })
        elif parsed.path == '/api/download':
            qs = urllib.parse.parse_qs(parsed.query)
            p = Path((qs.get('path') or [''])[0])
            if not p.is_file():
                self.send_error(404)
                return
            data = p.read_bytes()
            ctype, _ = mimetypes.guess_type(str(p))
            self.send_response(200)
            self.send_header('Content-Type', ctype or 'video/mp4')
            self.send_header('Content-Disposition', f'attachment; filename="{p.name}"')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        else:
            self.send_error(404)

    def do_POST(self):
        try:
            if self.path == '/api/start':
                form = cgi.FieldStorage(fp=self.rfile, headers=self.headers, environ={'REQUEST_METHOD': 'POST', 'CONTENT_TYPE': self.headers.get('Content-Type')})
                profile = form.getvalue('profile') or ''
                vtype = form.getvalue('vtype') or '口播带货'
                channel = form.getvalue('channel') or '豆包API'
                sec_raw = form.getvalue('sec') or ''
                silent = form.getvalue('silent') == '1'
                from_lib = form.getvalue('from_lib') == '1'

                from product_profiles import switch
                import creative_versions as cv
                cfg = switch(HOME, profile) if profile else _read_json(HOME / '自动工作.local.json', {})
                cfg['视频类型'] = vtype
                cfg['视频生成渠道'] = channel
                cfg['豆包指定秒数'] = int(sec_raw) if sec_raw.isdigit() else None
                cfg['无音频模式'] = silent

                ref_path = None
                if from_lib:
                    ref_d = _ref_lib_dir(cfg)
                    vids = [p for p in ref_d.iterdir() if p.is_file() and p.suffix.lower() in ('.mp4', '.mov', '.mkv', '.webm')]
                    if not vids:
                        raise ValueError('当前产品参考视频预备库为空，请先上传。')
                    ref_path = str(secrets.SystemRandom().choice(vids))
                elif 'refvid' in form and getattr(form['refvid'], 'filename', ''):
                    up_dir = HOME / '网页上传参考视频'
                    up_dir.mkdir(exist_ok=True)
                    dst = up_dir / Path(form['refvid'].filename).name
                    dst.write_bytes(form['refvid'].file.read())
                    ref_path = str(dst)
                _save_json(HOME / '自动工作.local.json', cfg)

                imgs = cfg.get('创作参考图片') or cfg.get('产品图片') or []
                b = cv.create(HOME, ref_path, imgs, cfg.get('创作要求', ''), unlock=True, preserve_brief=True)
                subprocess.Popen([sys.executable, str(HOME / 'creative_versions.py'), str(b)], start_new_session=True)
                self._json(200, {'ok': True, 'batch': b.name})
            elif self.path == '/api/upload_ref':
                form = cgi.FieldStorage(fp=self.rfile, headers=self.headers, environ={'REQUEST_METHOD': 'POST', 'CONTENT_TYPE': self.headers.get('Content-Type')})
                profile = form.getvalue('profile') or ''
                from product_profiles import switch
                cfg = switch(HOME, profile) if profile else _read_json(HOME / '自动工作.local.json', {})
                ref_d = _ref_lib_dir(cfg)
                f = form['file']
                dst = ref_d / Path(f.filename).name
                dst.write_bytes(f.file.read())
                cnt = len([p for p in ref_d.iterdir() if p.is_file() and p.suffix.lower() in ('.mp4', '.mov', '.mkv', '.webm')])
                self._json(200, {'ok': True, 'count': cnt})
            elif self.path == '/api/join':
                length = int(self.headers.get('Content-Length', 0))
                data = json.loads(self.rfile.read(length).decode('utf-8'))
                from finished_join import merge
                out_dir = HOME / '网页拼接成片'
                out_dir.mkdir(exist_ok=True)
                out_mp4 = out_dir / f'衔接成片_{secrets.token_hex(4)}.mp4'
                merge(data['clips'], out_mp4)
                self._json(200, {'ok': True, 'output': str(out_mp4)})
            elif self.path == '/api/keys':
                length = int(self.headers.get('Content-Length', 0))
                data = json.loads(self.rfile.read(length).decode('utf-8'))
                kp = HOME / '秘钥' / 'keys.json'
                kp.parent.mkdir(exist_ok=True)
                cur = _read_json(kp, {})
                for k in ('Doubao', 'RunningHub', 'DeepSeek'):
                    if str(data.get(k) or '').strip():
                        cur[k] = str(data[k]).strip()
                _save_json(kp, cur)
                self._json(200, {'ok': True})
            else:
                self.send_error(404)
        except Exception as e:
            self._json(500, {'ok': False, 'error': str(e)})


if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
    print(f'Xiaowanyi Web Studio running at http://127.0.0.1:{port}')
    ThreadingHTTPServer(('127.0.0.1', port), Handler).serve_forever()
