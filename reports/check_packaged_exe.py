import json, sys, os, subprocess, time, urllib.request
from pathlib import Path
from PyInstaller.archive.readers import CArchiveReader
ROOT=Path(__file__).resolve().parents[1]
exe=ROOT/'dist/ChessBot.exe'
a=CArchiveReader(str(exe))
assert 'stockfish.exe' in a.toc
assert 'opening_presets.json' in a.toc
style_files=[n for n in a.toc if n.replace('\\','/').startswith('target_player_styles/') and n.endswith('.json')]
assert style_files
pyz_name=next(n for n in a.toc if n.endswith('.pyz'))
pyz=a.open_embedded_archive(pyz_name)
code=pyz.extract('app.services.stockfish_engine')
def codes(c):
    yield c
    for x in c.co_consts:
        if hasattr(x,'co_code'): yield from codes(x)
assert any(c.co_name=='sampled_candidates' for c in codes(code))
service=next(c for c in codes(code) if c.co_name=='StockfishEngine')
assert 'PLAY_SAMPLE_LIMIT' in service.co_names and 'SAME_MOVE_STOP_COUNT' in service.co_names
assert 10 in service.co_consts and 5 in service.co_consts
print('Archive verified: sampling code, Stockfish, opening library,',len(style_files),'style JSON files',flush=True)
base='http://127.0.0.1:8000'
def get(path):
    with urllib.request.urlopen(base+path,timeout=2) as r: return r.read().decode('utf-8')
try:
    get('/health')
except Exception:
    pass
else:
    raise RuntimeError('Port 8000 already occupied; skipped launch to avoid testing a different process')
env=os.environ.copy()
env['BROWSER']='"'+sys.executable+'" -c "pass" %s'
with (ROOT/'reports/packaged_smoke.log').open('w',encoding='utf-8') as log:
    p=subprocess.Popen([str(exe)],cwd=exe.parent,env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        deadline=time.monotonic()+25
        while True:
            if p.poll() is not None: raise RuntimeError('Packaged app exited: '+str(p.returncode))
            try:
                health=json.loads(get('/health'))
                break
            except Exception:
                if time.monotonic()>deadline: raise RuntimeError('Packaged startup timed out')
                time.sleep(.25)
        status=json.loads(get('/engine/status'))
        page=get('/')
        assert 'updateDifficultyControls' in page
        assert status['available'] is True
        presets=json.loads(get('/engine/opening-presets'))
        body=json.dumps({'fen':'8/5pk1/6p1/7p/7P/5KP1/5P2/R6r w - - 0 40','skill_level':10,'time_limit':0.2,'depth':12,'pgn_text':'[Result "*"]\n\n1. e4 e5 *'}).encode()
        request=urllib.request.Request(base+'/engine/style-move/from-pgn',data=body,headers={'Content-Type':'application/x-www-form-urlencoded'})
        import urllib.parse
        request=urllib.request.Request(base+'/engine/style-move/from-pgn',data=urllib.parse.urlencode({'fen':'8/5pk1/6p1/7p/7P/5KP1/5P2/8 w - - 0 40','skill_level':10,'time_limit':0.2,'depth':12,'pgn_text':'[Result "*"]\n\n1. e4 e5 *'}).encode())
        with urllib.request.urlopen(request,timeout=30) as response: move=json.load(response)
        assert move['selected_move']
        report={'exe':str(exe),'bytes':exe.stat().st_size,'archive_style_json_count':len(style_files),'health':health,'engine':status,'presets_response_type':type(presets).__name__,'sampled_style_selected_move':move['selected_move'],'sampled_style_candidate_count':len(move['candidates'])}
        (ROOT/'reports/packaged_smoke.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(report,ensure_ascii=True),flush=True)
    finally:
        if p.poll() is None:
            subprocess.run(['taskkill','/PID',str(p.pid),'/T','/F'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=False)
            p.wait(timeout=10)
