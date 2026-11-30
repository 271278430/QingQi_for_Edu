"""Teaching switches through owned product HTTP, with command-order boundary probes."""
import http.cookiejar
import itertools
import json
import re
import urllib.error
import urllib.request
from pathlib import Path
from conversation_problem_fixture import Fixture, SOURCE
from qingqi.contracts import Identity, Request, Route
from qingqi.storage import Store
from qingqi.teaching_policy import choose


def run():
    checks=[]
    def check(name,ok):
        assert ok,name
        checks.append({'name':name,'passed':True});print(json.dumps(checks[-1]),flush=True)
    cases=[
        ('先苏格拉底式逐步引导我，不，改成分步讲解，不要答案。','explain',False,False),
        ('先分步讲解，不，改成苏格拉底式追问，不要答案。','socratic',False,False),
        ('不要追问，给我一点启发式提示，不要答案。','heuristic',False,True),
        ('先不要追问，现在可以追问我了，不要答案。','socratic',False,False),
        ('先追问我，算了，不要再追问，给一条提示，不要答案。','heuristic',False,True),
        ('先给完整答案，不，改成启发式提示。','heuristic',False,False),
        ('先给一点提示，不，现在直接给完整答案。','answer',True,False),
        ('解释“苏格拉底式教学”是什么意思，不要切换当前模式。','explain',False,False),
        ('解释“完整讲解”是什么意思，不要提供本题答案。','explain',False,False),
        ('请改为“苏格拉底式追问”，先不要答案。','socratic',False,False),
        ('直接给完整答案，不要改成分步讲解。','answer',True,False),
        ('换一个教学模式。','socratic',False,False),
        ('不追问，只给我一条线索，不要答案。','heuristic',False,True),
        ('只要最终答案，还是把完整过程写出来。','explain',True,False),
        ('完整过程写出来，还是只要最终答案。','answer',True,False),
        ('只要最后的答案，不要推导。','answer',True,False),
    ]
    for i,(q,mode,answer,no_questions) in enumerate(cases):
        d=choose(Request('command-'+str(i),q),Route(('tutor',),()),[],continuing_problem=True,prior_no_answer=True,prior_mode={'mode':'explain'})
        check('ordered_command_'+str(i),d['mode']==mode and d['allow_final_answer']==answer and d['no_questions']==no_questions)
    from qingqi.visual_tasks import wants_explanation
    check('hint_with_picture_still_requires_teaching_not_only_a_receipt',wants_explanation('请给一条启发式提示，画图帮助我。') and not wants_explanation('不要讲解，不要提示，只画图。'))
    f=Fixture();f.start();owner=Store(f.root)
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def get(path):
        with opener.open(f.base+path,timeout=100) as response:return json.load(response)
    boot=get('/api/bootstrap')
    def post(path,body):
        request=urllib.request.Request(f.base+path,data=json.dumps(body).encode(),headers={'Origin':f.base,'X-Qingqi-CSRF':boot['csrf'],'Content-Type':'application/json'})
        try:
            with opener.open(request,timeout=100) as response:return json.load(response)
        except urllib.error.HTTPError as error:
            print(error.read().decode(),flush=True)
            row=owner.db.execute('SELECT state FROM runs ORDER BY id DESC LIMIT 1').fetchone()
            if row:
                state=json.loads(row[0]);print(json.dumps({k:state.get(k) for k in ('last_error','function_focus','teaching_plan')},ensure_ascii=False),flush=True)
            raise
    def teach(session,q,rid):return post('/api/teach',{'session':session,'request':{'request_id':rid,'question':q}})['response']
    def state(response):return json.loads(owner.db.execute('SELECT state FROM runs WHERE id=?',(response['run_id'],)).fetchone()[0])
    modes={
        'socratic':('改用苏格拉底式追问，一次只问一个问题，不要答案。','ask','苏格拉底式教学'),
        'heuristic':('改用启发式提示，给一条线索，不要反问，也不要答案。','explain','启发式提示'),
        'explain':('改成分步讲解，讲清这一步的依据，不要答案，不要追问。','explain','分步讲解'),
        'answer':('现在直接给我完整答案，不用追问。','give_answer','参考解答'),
    }
    text_only='只用文字，不要图和动画。'
    try:
        for before,after in itertools.product(modes,repeat=2):
            session=post('/api/sessions',{})['id']
            initial=teach(session,SOURCE+modes[before][0]+text_only,'initial')
            result=teach(session,modes[after][0]+text_only,'switch')
            current=state(result);decision=current['route']['teaching']
            accepted=owner.dialogue(Identity('edu-'+boot['profile'],session))
            check('http_'+before+'_to_'+after,decision['mode']==after and result['teaching_action']==modes[after][1] and result['route']['teaching']['label']==modes[after][2] and accepted['teaching_mode']['mode']==after and not result.get('visuals') and current['function_task']==state(initial)['function_task'])
            check('http_'+before+'_to_'+after+'_permission',decision['allow_final_answer']==(after=='answer') and len(re.findall('[?？]',result['text']))==(1 if after=='socratic' else 0) and (after=='answer' or not re.search(r'a=3\$|\\boxed\{-3\}',result['text'])))
        session=post('/api/sessions',{})['id']
        full=teach(session,SOURCE+'直接给完整答案。'+text_only,'full')
        brief=teach(session,'这次只要最终答案，不要过程。'+text_only,'brief')
        check('result_only_has_one_exact_result_without_walkthrough',brief['teaching_action']=='give_answer' and len(brief['text'])<100 and r'\boxed{-3}' in brief['text'] and state(brief)['teaching_plan']['content_style']=='final_result')
        restored=teach(session,'还是把完整解答写出来。'+text_only,'full-again')
        check('full_solution_restores_derivation_after_result_only',len(restored['text'])>300 and 'r^3=1' in restored['text'] and r'\boxed{-3}' in restored['text'])
        why=teach(session,'改为分步讲解，解释为什么相切，不要追问。'+text_only,'why')
        check('published_answer_followup_explains_the_actual_point',why['teaching_action']=='explain' and why['route']['teaching']['label']=='分步讲解' and '相切' in why['text'] and len(why['text'])<len(full['text']) and r'\boxed{-3}' not in why['text'])
        first=teach(session,'换成苏格拉底式追问，先不要答案。'+text_only,'step-one')
        continued=teach(session,'继续下一步，仍用苏格拉底式追问，不要答案。'+text_only,'step-two')
        check('continue_changes_the_teaching_focus_without_inventing_student_success',state(first)['function_focus']!=state(continued)['function_focus'] and first['text']!=continued['text'] and not re.search('你已经|你已掌握|你答对',continued['text']))
        drawing=teach(session,'换成启发式提示，给我静态图，不要反问，不要答案。','picture')
        motion=teach(session,'换成分步讲解，用动画解释为什么相切，不要答案，不要追问。','animation')
        check('visual_changes_do_not_override_teaching_mode_or_disclosure',drawing['route']['teaching']['label']=='启发式提示' and drawing['visuals'][0]['kind']=='reasoning_diagram' and motion['route']['teaching']['label']=='分步讲解' and motion['visuals'][0]['kind']=='animation_scene' and all(v['reasoning_lesson']['mode']=='hint' for v in [drawing['visuals'][0],motion['visuals'][0]]))
        replay=teach(session,'换成分步讲解，用动画解释为什么相切，不要答案，不要追问。','animation')
        check('switch_replay_keeps_the_accepted_reply',replay['cache_hit'] and replay['text']==motion['text'] and replay['visuals']==motion['visuals'])
        detail=get('/api/session?id='+session)
        check('refresh_retains_mode_and_canonical_result',detail['messages'][-1]['response']['route']['teaching']['label']=='分步讲解' and detail['messages'][-1]['response']['text']==motion['text'])
        separate=post('/api/sessions',{})['id'];isolated=teach(separate,SOURCE+modes['socratic'][0]+text_only,'isolated')
        check('new_session_does_not_inherit_focus_or_answer_permission',state(isolated)['function_focus']=='conditions' and not isolated['route']['teaching']['allow_final_answer'])
        from multimodal_fixture import sample_image
        import base64
        f.ocr_result={'text':'若函数 f(x)=2x³-ax²+1在(0,∞)内有且仅有一个零点。（1）求a的值。（2）求f(x)在[-1,1]上的最大值和最小值之和。','unclear':False,'note':''}
        f.text_result=lambda payload: '本问由正半轴唯一零点可知曲线在正驻点相切，联立函数值与导数为零，消元得 $r=1$、$a=3$。' if payload.get('current_part',{}).get('part')==1 and payload.get('teaching_constraint',{}).get('allow_final_answer') else '本问先结合唯一正零点的条件确定参数，再列出闭区间的端点与区间内驻点；保留尚未授权的最终数值。'
        image=post('/api/tutor/images',{'request_id':'multi-photo','name':'multi.png','data_url':'data:image/png;base64,'+base64.b64encode(sample_image()).decode()})['id']
        multiple=post('/api/sessions',{})['id']
        part=post('/api/teach',{'session':multiple,'request':{'request_id':'part-one','question':'第1问直接给完整答案。'+text_only,'images':[image]}})['response']
        check('multipart_function_is_not_expanded_as_one_fixed_whole_solution',part['controller']!='grounded_symbolic_function_v1' and 'a=3' in part['text'] and '-4' not in part['text'] and '-3' not in part['text'] and [u['part'] for u in part['tutoring_scope']['units']]==[1])
        mixed=teach(multiple,'第1问给完整答案，第2问给启发式提示，不要第二问答案。'+text_only,'mixed-text-only')
        mixed_state=state(mixed)
        check('standalone_text_only_constraint_applies_to_all_parts',not mixed.get('visuals') and all(u['teaching']['plan']['visual']['delivery']=='text' for u in mixed_state['tutoring_scope']['units']) and all(u['teaching']['allow_final_answer']==(u['part']==1) for u in mixed_state['tutoring_scope']['units']))
        revoked=teach(multiple,'第1问先给完整答案，不，改成启发式提示，不要反问。'+text_only,'part-revoked')
        check('scoped_mode_change_cannot_restore_withdrawn_answer_permission',not revoked['tutoring_scope']['units'][0]['allow_final_answer'] and revoked['teaching_action']!='give_answer' and 'a=3' not in revoked['text'])
        f.text_result=lambda payload: '长方形面积表示平面图形所占的大小。先只看一排：你会怎样计算这一排包含几个单位方格？' if payload.get('quality_rewrite') else '长方形面积表示平面图形所占的大小。你能数出一排有几个单位方格吗？接着你能算出一共有几排吗？'
        generic=post('/api/sessions',{})['id']
        focused=teach(generic,'什么是长方形面积？用苏格拉底式追问，一次只问一个问题。'+text_only,'one-question')
        check('two_model_questions_receive_one_bounded_focus_rewrite',len(re.findall('[?？]',focused['text']))==1 and state(focused)['quality_rewrite']['accepted'] and focused['repairs']==0)
        check('mode_switches_never_create_student_grades',get('/api/learning')['summary']['attempts']==0)
    finally:owner.close();f.close()
    Path('education/.local/reports/teaching-mode-transitions.local.json').write_text(json.dumps({'passed':len(checks),'checks':checks,'isolated':True},ensure_ascii=False,indent=2),encoding='utf-8')


if __name__=='__main__':run()
