"""HTTP/Store audit for isolated broken credentials and preserved model options."""
import copy,http.cookiejar,json,os,urllib.request,socket,struct,threading,shutil
from pathlib import Path
from model_settings_fixture import Fixture,KEY
from qingqi.storage import Store
from qingqi.provider_models import model_config
from qingqi.contracts import canonical

f=Fixture();f.start();owner=Store(f.root);manager=f.deployment.model_settings(owner);checks=[]
o=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
def get(path):
    with o.open(f.base+path,timeout=30) as r:return json.load(r)
boot=get('/api/bootstrap')
def post(path,body):
    req=urllib.request.Request(f.base+path,data=json.dumps(body).encode(),headers={'Origin':f.base,'Content-Type':'application/json','X-Qingqi-CSRF':boot['csrf']})
    with o.open(req,timeout=45) as r:return json.load(r)
def check(name,ok):
    assert ok,name;checks.append({'name':name,'passed':True});print(json.dumps(checks[-1]),flush=True)
def command(p,rid):return post('/api/settings/model-providers',{'request_id':rid,'version':get('/api/settings/models')['version'],'operation':'upsert','provider':p})
def provider(id,ref=''):
    return {'id':id,'display_name':'审查连接','base_url':f.model_base,'protocol':'openai','model':'text-local','supports_image':False,'supports_tools':False,'requires_key':True,'timeout':15,'max_tokens':1600,'json_mode':False,'key_action':'keep' if ref else 'replace','api_key':'' if ref else KEY,'credential_ref':ref}
try:
    command(provider('custom-broken'),'seed-broken')
    version,data=manager.read();data['providers']['custom-broken']['encrypted_key']='dpapi:not-valid'
    with owner.db:owner.db.execute('UPDATE model_settings SET data=? WHERE scope=?',(canonical(data),manager.scope))
    view=get('/api/settings/models')
    broken=next(p for p in view['connections'] if p['id']=='custom-broken')
    check('broken_local_secret_is_visible_and_repairable',not broken['credential_ready'] and bool(broken.get('credential_issue')))
    check('one_bad_key_does_not_block_bootstrap_or_other_models',get('/api/bootstrap')['authenticated'] and any(m['available'] for m in get('/api/chat/models')['models']))
    command(provider('custom-broken'),'repair-broken')
    check('same_config_command_repairs_broken_secret',next(p for p in get('/api/settings/models')['connections'] if p['id']=='custom-broken')['credential_ready'])
    command(provider('custom-alias','deployment-text'),'seed-alias')
    version,data=manager.read();source=data['providers']['deployment-text'];source.pop('encrypted_key');source.pop('credential_ref',None);source.pop('key_env',None)
    with owner.db:owner.db.execute('UPDATE model_settings SET data=? WHERE scope=?',(canonical(data),manager.scope))
    view=get('/api/settings/models')
    check('cleared_source_key_does_not_crash_credential_alias',not next(p for p in view['connections'] if p['id']=='custom-alias')['credential_ready'])
    version,data=manager.read();source=data['providers']['deployment-vision'];source['model_options']={'temperature':.25,'thinking':{'type':'enabled','budget_tokens':512}}
    with owner.db:owner.db.execute('UPDATE model_settings SET data=? WHERE scope=?',(canonical(data),manager.scope))
    # 单连接默认参数与档位共存；相同过程用于实际对话客户端，不只验证字典构造。
    selected=manager.providers(manager.read()[1])['deployment-vision'];before=copy.deepcopy(selected)
    client=manager.model(selected,'vision',{'reasoning_effort':'low'})
    check('reasoning_patch_preserves_other_options_and_removes_old_thinking',client.endpoint.model_options=={'temperature':.25,'reasoning_effort':'low'} and selected==before)
    client.generate_text('只回复OK',{'task':'连接测试'})
    check('merged_options_reach_actual_provider_http',f.calls[-1]['temperature']==.25 and f.calls[-1]['reasoning_effort']=='low' and f.calls[-1]['thinking'] is None)
    config=model_config(selected);config['optionSpecs']['reasoningLevel']={'values':['low','high'],'map':'{"reasoning_effort": reasoningLevel}'}
    source['models'][0]['config']=config
    with owner.db:owner.db.execute('UPDATE model_settings SET data=? WHERE scope=?',(canonical(data),manager.scope))
    client=manager.resolve()['vision']
    check('system_default_compiles_saved_reasoning_map',client.endpoint.model_options.get('reasoning_effort')=='high' and client.endpoint.model_options.get('temperature')==.25)
    errors=[];started=threading.Event();release=threading.Event();finished=threading.Event()
    original_get=f.instance.RequestHandlerClass.do_GET
    original_handle=f.instance.RequestHandlerClass.handle
    def finished_handle(handler):
        try:return original_handle(handler)
        finally:finished.set()
    f.instance.RequestHandlerClass.handle=finished_handle
    def delayed_get(handler):
        if handler.path=='/api/health?disconnect-audit':
            started.set();release.wait(5)
        original_get(handler)
    f.instance.RequestHandlerClass.do_GET=delayed_get
    f.instance.handle_error=lambda *args:errors.append('uncaught-client-disconnect')
    client=socket.create_connection(('127.0.0.1',f.instance.server_port));client.sendall(f'GET /api/health?disconnect-audit HTTP/1.1\r\nHost: 127.0.0.1:{f.instance.server_port}\r\n\r\n'.encode())
    assert started.wait(5);client.setsockopt(socket.SOL_SOCKET,socket.SO_LINGER,struct.pack('hh' if os.name=='nt' else 'ii',1,0));client.close();release.set()
    # 在另一个真实请求确认服务还能响应；已关闭连接的写入不得进入server.handle_error。
    assert finished.wait(5)
    check('client_cancellation_is_not_an_uncaught_server_failure',get('/api/health')['status']=='ok' and not errors)
    from unittest.mock import patch
    import qingqi.model_options as options
    actual_node=os.environ.get('QINGQI_NODE') or shutil.which('node')
    clean=f.root/'clean-install';target=clean/'education/runtime/dist/model-options.js';target.parent.mkdir(parents=True)
    shutil.copy2(Path(options.__file__).resolve().parents[4]/'education/runtime/dist/model-options.js',target)
    with patch.object(options,'__file__',str(clean/'education/service/src/qingqi/model_options.py')),patch.dict(os.environ,{'QINGQI_NODE':'','PATH':str(Path(actual_node).parent)+os.pathsep+os.environ.get('PATH','')}):
        options._compile.cache_clear();value=options.patches('{"reasoning_effort":reasoningLevel}',['low','high'])
    options._compile.cache_clear()
    check('clean_install_resolves_system_node_without_private_tmp',value['low']=={'reasoning_effort':'low'} and not (clean/'tmp').exists())
    check('credential_errors_and_probes_never_write_grades',get('/api/learning')['summary']['attempts']==0)
finally:owner.close();f.close()
Path('education/.local/reports/agent-resilience.local.json').write_text(json.dumps({'checks':checks,'passed':len(checks),'isolated':True},indent=2),encoding='utf-8')
