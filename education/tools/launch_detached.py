"""Start the local product outside the caller's process job; never prompt for credentials."""
import argparse,json,os,subprocess,sys
from pathlib import Path

EDUCATION=Path(__file__).resolve().parents[1]

def launch(mode,port):
    if not 1<=port<=65535:raise ValueError('invalid port')
    runs=EDUCATION/'service/runs';runs.mkdir(parents=True,exist_ok=True)
    config=EDUCATION/'service/config'/('vision.local.json' if mode=='flash' else 'models.local.json')
    if mode=='full' and config.is_file():args=[sys.executable,str(EDUCATION/'tools/run_models.py')]
    else:
        args=[sys.executable,'-m','qingqi.product','--port',str(port)]
        if config.is_file():args+=['--config',str(config)]
        accounts=EDUCATION/'service/config/accounts.local.json'
        if accounts.is_file():args+=['--accounts',str(accounts)]
    env={**os.environ,'PYTHONPATH':str(EDUCATION/'service/src'),'PYTHONIOENCODING':'utf-8','QINGQI_PORT':str(port)}
    options={'creationflags':subprocess.CREATE_NO_WINDOW | subprocess.CREATE_BREAKAWAY_FROM_JOB} if os.name=='nt' else {'start_new_session':True}
    # Start-Process仍可能属于调用方Job；显式脱离，关闭启动器或本轮任务不应带走产品进程。
    with (runs/f'launcher-{port}.stdout.local.log').open('ab') as out,(runs/f'launcher-{port}.stderr.local.log').open('ab') as error:
        child=subprocess.Popen(args,cwd=EDUCATION/'service',env=env,stdin=subprocess.DEVNULL,stdout=out,stderr=error,**options)
    record={'pid':child.pid,'executable':sys.executable,'root':str(EDUCATION.parent)}
    (runs/f'launcher-{port}.local.json').write_text(json.dumps(record),encoding='utf-8')
    return record

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--mode',choices=('full','flash'),default='full');parser.add_argument('--port',type=int,required=True)
    args=parser.parse_args();print(json.dumps(launch(args.mode,args.port)),flush=True)
