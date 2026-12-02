import quickjs, re, json

html = open('/workspace/projects/dambi-jp-quiz/index.html', encoding='utf-8').read()
js = re.search(r'<script>(.*)</script>', html, re.S).group(1)

harness = r"""
var NOW = 1000;
var rafs = [];
var els = {};
function mkEl(id){
  var e = {
    id: id, textContent: '', innerHTML: '', value: '', offsetWidth: 100,
    style: {}, className: '',
    classList: { _s:{}, toggle:function(c,on){ this._s[c]=!!on; }, add:function(c){this._s[c]=1;}, remove:function(c){delete this._s[c];}, contains:function(c){return !!this._s[c];} },
    addEventListener: function(){}, focus: function(){}, blur: function(){},
    getAttribute: function(){ return null; }, setAttribute: function(){},
    querySelectorAll: function(){ return []; }, querySelector: function(){ return null; },
    closest: function(){ return null; }
  };
  els[id] = e; return e;
}
var doc = {
  getElementById: function(id){ return els[id] || mkEl(id); },
  querySelector: function(sel){ return mkEl('sel' + sel); },
  querySelectorAll: function(){ return []; },
  addEventListener: function(t,f){ (doc._h = doc._h || {})[t] = f; },
  removeEventListener: function(){},
  _h: {}
};
var document = doc;
var window = {};
var performance = { now: function(){ return NOW; } };
var requestAnimationFrame = function(cb){ rafs.push(cb); return rafs.length; };
var cancelAnimationFrame = function(id){ rafs.length = 0; };
var setTimeout = function(fn){ return 0; };
var localStorage = { _d:{}, getItem:function(k){ return this._d[k]||null; }, setItem:function(k,v){ this._d[k]=v; } };
var alert = function(){}; var confirm = function(){ return true; };
"""

expose = r"""
globalThis.__T = {
  S: S, ITEMS: ITEMS, cur: cur, pool: pool, startRound: startRound, render: render,
  judge: judge, selfCheck: selfCheck, advance: advance, allowedKo: allowedKo,
  allowedJp: allowedJp, norm: norm, summaryHTML: summaryHTML,
  doc: document, els: els, rafs: rafs
};
"""

ctx = quickjs.Context()
ctx.eval(harness)
ctx.eval(js + expose)
T = ctx.get('__T')

ok = []
def chk(name, cond, extra=''):
    ok.append((name, bool(cond)))
    print(('PASS ' if cond else 'FAIL ') + name + ((' | ' + str(extra)) if extra else ''))

def get(expr):
    return ctx.eval('(function(){var T=__T;' + expr + '})()')

def set_input(val):
    ctx.eval('(function(){ var e = __T.doc.getElementById("ansInput"); e.value = ' + json.dumps(val) + '; })()')

def judge_in(mode, item_jp, answers, should=True):
    """mode 별로 item_jp 문제를 answers 각각으로 채점"""
    res = []
    for a in answers:
        ctx.eval('__T.S.mode = "%s"; __T.S.day = "10"; __T.S.shuffle = false; __T.startRound(false);' % mode)
        found = get('return T.S.queue.some(function(x){return x.jp===' + json.dumps(item_jp) + '})')
        if not found:
            res.append((a, 'not-in-pool'))
            continue
        ctx.eval('(function(){ var q=__T.S.queue; for(var i=0;i<q.length;i++){ if(q[i].jp===' + json.dumps(item_jp) + '){ __T.S.pos=i; break; } } __T.S.phase="input"; __T.render(); })()')
        set_input(a)
        ctx.eval('__T.judge(__T.doc.getElementById("ansInput").value);')
        res.append((a, get('return T.S.last.ok')))
    return res

# --- 구조 검사 ---
chk('Day 10 칩 존재', 'data-day="10"' in html and '>10일차<' in html)
chk('헤더 문구 1~15일차', '1~15일차' in html)
chk('전체 단어 112개', get('return T.ITEMS.length') == 112, get('return T.ITEMS.length'))

days = get('return JSON.stringify(T.ITEMS.reduce(function(a,x){a[x.day]=(a[x.day]||0)+1;return a;},{}))')
print('   일차별 개수:', days)
d = json.loads(days)
chk('10일차 7개', d.get('10') == 7, d.get('10'))
chk('1~9일차 개수 그대로(71)', sum(v for k, v in d.items() if k not in ('10','11','12','13','14','15')) == 71, sum(v for k, v in d.items() if k not in ('10','11','12','13','14','15')))

dups = get('return JSON.stringify((function(){var s={},o=[];T.ITEMS.forEach(function(x){if(s[x.jp])o.push(x.jp);s[x.jp]=1});return o})())')
chk('중복 일본어 없음', json.loads(dups) == [], dups)

# --- 10일차 필터 ---
ctx.eval('__T.S.day = "10"; __T.S.mode = "jk-speak"; __T.startRound(false);')
chk('10일차 필터 → 7문제', get('return T.S.queue.length') == 7, get('return T.S.queue.length'))
chk('10일차 문제만', get('return T.S.queue.every(function(x){return x.day===10})') is True)

# --- jk-type : 일본어 → 뜻 ---
jk_cases = {
    'わたし': ['나', '저', '나는'],
    'ほん': ['책'],
    'にほん': ['일본'],
    'かわ': ['강', '강물'],
    'すしをください': ['초밥을 주세요', '초밥 주세요', '스시를 주세요'],
    'ほんとうですか': ['정말이에요', '정말입니까', '진짜예요'],
    'ほんとう': ['진짜', '정말', '정말?', '진짜?'],
}
for jp, ans in jk_cases.items():
    r = judge_in('jk-type', jp, ans)
    chk('jk-type %s → %s' % (jp, '/'.join(ans)), all(v is True for _, v in r), r)

# --- kj-type : 뜻 → 일본어 (히라가나 / 한글 발음 / 발음 변형) ---
kj_cases = {
    'わたし': ['わたし', '와타시'],
    'ほん': ['ほん', '혼'],
    'にほん': ['にほん', '니혼'],
    'かわ': ['かわ', '카와'],
    'すしをください': ['すしをください', '스시오 쿠다사이', '스시오쿠다사이'],
    'ほんとうですか': ['ほんとうですか', '혼토오데스카', '혼토데스카'],
    'ほんとう': ['ほんとう', '혼토오', '혼토'],
}
for jp, ans in kj_cases.items():
    r = judge_in('kj-type', jp, ans)
    chk('kj-type %s → %s' % (jp, '/'.join(ans)), all(v is True for _, v in r), r)

# --- 오답은 오답으로 ---
r = judge_in('kj-type', 'ほんとう', ['책'])
chk('kj-type ほんとう ← "책" 오답', r and r[0][1] is False, r)
r = judge_in('jk-type', 'ほんとう', ['책'])
chk('jk-type ほんとう ← "책" 오답', r and r[0][1] is False, r)

# --- 뜻이 겹쳐도 다른 단어 오답 처리 확인 (ほん ↔ にほん) ---
r = judge_in('jk-type', 'にほん', ['ほん'])
chk('kj-type にほん ← "ほん" 오답', r and r[0][1] is False, r)

# --- 말하기 모드 렌더 확인 ---
ctx.eval('__T.S.day = "10"; __T.S.mode = "jk-speak"; __T.S.phase="reveal"; __T.startRound(false);')
ctx.eval('__T.S.pos = 0; __T.S.phase = "reveal"; __T.render();')
card = get('return T.els.card.innerHTML')
chk('말하기 reveal 카드에 Day 10 배지', 'Day 10' in card)
chk('말하기 reveal 카드에 정답/발음', ('발음' in card) and ('알아요' in card))

fails = [x for x in ok if not x[1]]
print('\n=== %d checks, %d failed ===' % (len(ok), len(fails)))
raise SystemExit(1 if fails else 0)
