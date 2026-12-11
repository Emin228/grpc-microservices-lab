from pathlib import Path
import os
import socket
import subprocess
import sys
import time

import grpc
import requests

ROOT = Path(__file__).resolve().parent
MS = ROOT / 'microservices'


def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


def stop(proc):
    if proc is not None and proc.poll() is None:
        proc.terminate()
        proc.wait(timeout=10)


def main():
    rpc_port, http_port = free_port(), free_port()
    base = f'http://127.0.0.1:{http_port}'
    env = {**os.environ, 'PORT': str(rpc_port), 'RECOMMENDATIONS_HOST':'127.0.0.1',
           'RECOMMENDATIONS_PORT':str(rpc_port), 'MARKETPLACE_URL':base}
    rec = market = None
    try:
        rec = subprocess.Popen([sys.executable,'recommendations.py'],cwd=MS/'recommendations',env=env)
        with grpc.insecure_channel(f'127.0.0.1:{rpc_port}') as ch:
            grpc.channel_ready_future(ch).result(timeout=15)
        market = subprocess.Popen([sys.executable,'-m','uvicorn','marketplace:app','--host','127.0.0.1','--port',str(http_port)],cwd=MS/'marketplace',env=env)
        deadline = time.monotonic()+15
        while time.monotonic()<deadline:
            try:
                if requests.get(base+'/openapi.json',timeout=1).ok: break
            except requests.ConnectionError: pass
            time.sleep(.25)
        else: raise RuntimeError('Marketplace not ready')
        api=base+'/api/v1/recommendations'
        response=requests.get(api,params={'user_id':1,'category':'science_fiction','max_results':2},timeout=5)
        print('API',response.status_code,response.json(),flush=True)
        assert response.status_code==200 and len(response.json())==2
        bad=requests.get(api,params={'user_id':1,'max_results':50},timeout=5)
        print('Invalid max_results:',bad.status_code,flush=True)
        assert bad.status_code==422
        html=requests.get(base+'/',timeout=5)
        assert html.status_code==200 and html.text.count('<li>')==3
        print('Homepage:',html.status_code,'three books',flush=True)
        print('Swagger:',requests.get(base+'/docs',timeout=5).status_code,flush=True)
        for directory in ['recommendations','marketplace']:
            subprocess.run([sys.executable,'-m','pytest','-q'],cwd=MS/directory,env=env,check=True)
        stop(rec)
        offline=requests.get(api,params={'user_id':1},timeout=10)
        print('Service unavailable:',offline.status_code,offline.json(),flush=True)
        assert offline.status_code==503
    finally:
        stop(market)
        stop(rec)


if __name__=='__main__': main()
