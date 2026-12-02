from pathlib import Path
import json, os, subprocess, sys, time, urllib.request
from PyInstaller.archive.readers import CArchiveReader
ROOT=Path(__file__).resolve().parents[1]
exe=ROOT/'dist/ChessBot.exe'
archive=CArchiveReader(str(exe))
pyz=archive.open_embedded_archive(next(n for n in archive.toc if n.endswith('.pyz')))
code=pyz.extract('app.api.engine')
assert any(getattr(c,'co_name',None)=='accept_player_move' for c in code.co_consts)
print('New player acknowledgement endpoint verified in packaged code',flush=True)
base='http://127.0.0.1:8000'
def get(path):
    with urllib.request.urlopen(base+path,timeout=2) as r: return r.read().decode('utf-8')
def post(path,body):
    req=urllib.request.Request(base+path,data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=30) as r: return json.load(r)
try: get('/health')
except Exception: pass
else: raise RuntimeError('Port 8000 occupied; will not stop an existing game')
env=os.environ.copy()
env['BROWSER']='"'+sys.executable+'" -c "pass" %s'
with (ROOT/'reports/immediate_packaged_smoke.log').open('w',encoding='utf-8') as log:
    process=subprocess.Popen([str(exe)],cwd=exe.parent,env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        deadline=time.monotonic()+25
        while True:
            if process.poll() is not None: raise RuntimeError('Packaged process exited')
            try:
                get('/health'); break
            except Exception:
                if time.monotonic()>deadline: raise RuntimeError('Startup timeout')
                time.sleep(.25)
        page=get('/')
        assert '/engine/player-move' in page and 'id="retry-bot"' in page
        start=time.perf_counter()
        human=post('/engine/player-move',{'fen':'startpos','player_move':'e2e4'})
        human_ms=(time.perf_counter()-start)*1000
        assert human['player_san']=='e4' and human['turn']=='black'
        start=time.perf_counter()
        bot=post('/engine/bot-turn/from-pgn',{'fen':human['fen'],'played_pgn_text':'1. e4','pgn_text':'1. e4 e5 *','previous_fen':'startpos','previous_move':'e2e4','skill_level':10,'time_limit':0.2,'depth':12})
        bot_ms=(time.perf_counter()-start)*1000
        assert bot['turn']=='white' and bot['bot_move']
        assert bot['player_move_analysis']['move']=='e2e4'
        result={'human_ack_ms':human_ms,'bot_reply_ms':bot_ms,'human_san':human['player_san'],'bot_san':bot['bot_san'],'exe_bytes':exe.stat().st_size,'engine':json.loads(get('/engine/status'))}
        (ROOT/'reports/immediate_packaged_smoke.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
        print(json.dumps(result),flush=True)
    finally:
        if process.poll() is None:
            subprocess.run(['taskkill','/PID',str(process.pid),'/T','/F'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=False)
            process.wait(timeout=10)
