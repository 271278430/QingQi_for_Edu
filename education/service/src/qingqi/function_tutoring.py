"""Pure teaching presentation of an owned, verified cubic report."""
import re
import sympy as s
from .math_display import exact

FOCI=('conditions','derivative','parameter','extrema')


def fmt(value):return exact(value).replace('−','-')


def focus(question,history):
    previous=next((turn.get('focus') for turn in history if turn.get('focus') in FOCI),'conditions')
    if re.search(r'为什么.*(?:相切|正零点)|解释.*(?:相切|正零点)|相切的依据',question):return 'conditions'
    if re.search(r'求导|导数|驻点',question):return 'derivative'
    if re.search(r'消元|参数|为什么\s*[abp]\s*=|求\s*[abp]',question):return 'parameter'
    if re.search(r'(?:解释|比较|怎么求|如何求).{0,8}(?:最值|端点|候选)|最[大小]值.*(?:怎么|为什么)',question):return 'extrema'
    if re.search(r'下一步|接着讲|继续提示|再给.{0,5}提示',question):return FOCI[min(len(FOCI)-1,FOCI.index(previous)+1)]
    return previous


def solution_text(report,arguments):
    """The complete derivation is independent of whether a visual was requested."""
    def value(key):return report['exact_values'][key].replace('−','-')
    K,C=(s.Rational(str(arguments[key])) for key in ('k','constant'))
    param=arguments['parameter'];p=s.Symbol(param);x=s.Symbol('x');r=s.Symbol('r')
    lo,hi=(fmt(s.Rational(str(v))) for v in arguments['interval'])
    derivative=fmt(3*K*x**2-2*p*x);relation=fmt(3*K*r/2)
    substitution=fmt(K*r**3)+'-('+relation+')r^{2}+'+fmt(C)+'=0'
    comparisons='，'.join('$f('+v['x_exact'].replace('−','-')+')='+v['y_exact'].replace('−','-')+'$' for v in report['candidates'])
    return (f'先确定参数。$f(0)={fmt(C)}>0$，且 $x\\to+\\infty$ 时 $f(x)\\to+\\infty$。若 ${param}\\leq0$，函数在正半轴递增，没有零点；否则正半轴只有一个极小值点。最低点高于横轴无正零点，低于横轴有两个，因此唯一正零点必须恰好与横轴相切。\n\n'
            f'设接触点为 $r>0$。由 $f\\prime(x)={derivative}$，联立 $f(r)=0$ 与 $f\\prime(r)=0$。导数条件除以 $r$ 得 ${param}={relation}$；代回函数条件：\n$$'+substitution+r'\quad\Longrightarrow\quad r^3='+fmt(2*C/K)+'.$$\n'
            f'取正根得 $r={value("positive_root")}$，回代得 ${param}={value("parameter_value")}$。所以 $f(x)={report["formula"].replace("−","-")}={report["factorization"].replace("−","-")}$，确实只有这一个正零点。\n\n'
            f'再求区间最值。此时 $f\\prime(x)={report["derivative"].replace("−","-")}$，驻点为 $x=0$ 和 $x={value("positive_root")}$。只比较区间 $[{lo},{hi}]$ 的端点与区间内驻点：{comparisons}。\n\n'
            f'因此 $f_{{\\min}}={value("minimum")}$，$f_{{\\max}}={value("maximum")}$，所求为 $f_{{\\max}}+f_{{\\min}}=\\boxed{{{value("sum")}}}$。')


def response(report,arguments,policy,plan,question,current,history,*,story=False):
    """Follow the selected method, without treating a teacher step as student mastery."""
    allowed=policy['allow_final_answer'];mode=policy['mode'];param=arguments['parameter']
    def value(key):return report['exact_values'][key].replace('−','-')
    if plan['content_style']=='final_result':return f'所求结果为 $\\boxed{{{value("sum")}}}$。','give_answer'
    narrative='情景教学：把函数曲线想象成小车的高度路线，横轴代表地面。原题在起点高于地面，正半轴远处又会上升；只有一次接触地面的机会，就要在最低处刚好接触，而不是穿到地面以下。\n\n' if story else ''
    if allowed and (mode=='answer' or policy.get('full_walkthrough_requested')):return narrative+solution_text(report,arguments),'give_answer'
    K,C=(s.Rational(str(arguments[key])) for key in ('k','constant'));p=s.Symbol(param);x=s.Symbol('x');r=s.Symbol('r')
    derivative=fmt(3*K*x*x-2*p*x);relation=fmt(3*K*r/2)
    lo,hi=(fmt(s.Rational(str(v))) for v in arguments['interval'])
    conditions=f'原题 $f(0)={fmt(C)}>0$，正半轴远处函数值又趋向正无穷。若最低点低于横轴，曲线会先穿下去再穿上来，出现两个正零点；高于横轴则没有。要恰好一个正零点，最低点必须与横轴相切。'
    steps={
        'conditions':(conditions+'因此在同一正数 $r$ 处，要同时满足 $f(r)=0$ 与 $f\\prime(r)=0$。','先把唯一正零点转成“最低点与横轴相切”，然后联立函数值与导数都为零的条件。','最低点应在横轴上方、下方，还是恰好接触横轴？'),
        'derivative':(f'对原函数逐项求导，得到 $f\\prime(x)={derivative}$。常数项的导数为零，二次项求导后带有一次因子。令导数为零时，$x=0$ 不在正半轴；需要保留另一个正驻点，并检查它是否满足零点条件。',f'先求导 $f\\prime(x)={derivative}$；取正驻点，再代回原函数，不把驻点直接当成零点。','去掉不在正半轴的 $x=0$ 后，正驻点应满足哪个方程？'),
        'parameter':(f'设唯一正零点为 $r>0$。导数条件给出 ${param}={relation}$，这里是参数与接触点的关系，还没有求出参数值。把它代回 $f(r)=0$，合并立方项，就能先确定 $r$ 再回代参数。',f'用 $f\\prime(r)=0$ 得到 ${param}={relation}$，把同一个关系代入 $f(r)=0$ 消去参数。',f'把 ${param}={relation}$ 代回 $f(r)=0$ 后，立方项的系数应怎样合并？'),
        'extrema':(f'闭区间 $[{lo},{hi}]$ 上的最值只能出现在区间端点或区间内部驻点。先保留两个端点，再检查导数为零的位置是否在本区间；只比较这些候选点的原函数值，区间外的点不能参与。',f'参数确定后，比较 $f({lo})$、$f({hi})$ 和区间内驻点的函数值；零点数量与区间最值是两个不同条件。','哪些导数为零的位置确实落在题目给定的闭区间内？'),
    }
    explanation,hint,prompt=steps[current]
    if allowed and current=='parameter':
        explanation=f'仍由同一个正接触点 $r$ 满足两个条件：$f\\prime(r)=0$ 得 ${param}={relation}$，代入 $f(r)=0$ 得 $r^3={fmt(2*C/K)}$。所以 $r={value("positive_root")}$，回代即 ${param}={value("parameter_value")}$。关键是先消去参数，而不是猜参数值。'
    # 已公开解答后的纯图示请求只作简短对照，不重新冒充完整解答或更换教法。
    if allowed and re.search('图|动画|可视化',question) and not re.search('解释|为什么|讲|依据|步骤|提示|追问',question):
        explanation+=f'本图对应已公开的 ${param}={value("parameter_value")}$，所求最值和为 $f_{{\\max}}+f_{{\\min}}={value("sum")}$。'
    if mode=='socratic':text=hint+prompt;action='ask'
    elif mode=='heuristic':text=hint;action='explain'
    else:text=explanation;action='explain'
    previous=history[0].get('reply','') if history else ''
    if text==previous and mode=='explain':
        # 同一步再次困惑时换成操作依据，不能因固定回复重复而耗尽协议修复次数。
        text='换一个角度看当前这一步：'+hint+'这一步只建立可核验条件，不代表你已经完成了后续计算。'
    return narrative+text,action
