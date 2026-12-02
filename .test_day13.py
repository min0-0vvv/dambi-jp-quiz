import quickjs, re, json

html = open('/workspace/projects/dambi-jp-quiz/index.html', encoding='utf-8').read()

markup = html.split('<script>')[0]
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
  allowedJp: allowedJp, norm: norm, summaryHTML: summaryHTML, allowedKoStr: null,
  doc: document, els: els, rafs: rafs
};
"""

ctx = quickjs.Context()
ctx.eval(harness)
ctx.eval(js + expose)

ok = []
def chk(name, cond, extra=''):
    ok.append((name, bool(cond)))
    print(('PASS ' if cond else 'FAIL ') + name + ((' | ' + str(extra)) if extra else ''))

def get(expr):
    return ctx.eval('(function(){var T=__T;' + expr + '})()')

def set_input(val):
    ctx.eval('(function(){ var e = __T.doc.getElementById("ansInput"); e.value = ' + json.dumps(val) + '; })()')

def judge_in(mode, item_jp, answers, day="13"):
    res = []
    for a in answers:
        ctx.eval('__T.S.mode = "%s"; __T.S.day = "%s"; __T.S.shuffle = false; __T.startRound(false);' % (mode, day))
        found = get('return T.S.queue.some(function(x){return x.jp===' + json.dumps(item_jp) + '})')
        if not found:
            res.append((a, 'not-in-pool')); continue
        ctx.eval('(function(){ var q=__T.S.queue; for(var i=0;i<q.length;i++){ if(q[i].jp===' + json.dumps(item_jp) + '){ __T.S.pos=i; break; } } __T.S.phase="input"; __T.render(); })()')
        set_input(a)
        ctx.eval('__T.judge(__T.doc.getElementById("ansInput").value);')
        res.append((a, get('return T.S.last.ok')))
    return res

# --- 구조 검사 ---
chk('Day 13 칩 존재', 'data-day="13"' in markup and '>13일차<' in markup)
chk('헤더 문구 1~15일차', '1~15일차' in markup)
chk('헤더 총 개수 표기 128', '>128<' in markup)
chk('푸터 1~15일차', '1~15일차 수업에서' in markup)
chk('전체 단어 128개', get('return T.ITEMS.length') == 128, get('return T.ITEMS.length'))
chk('totalWords DOM에 128', str(get('return T.els.totalWords.textContent')) == '128', get('return T.els.totalWords.textContent'))

days = get('return JSON.stringify(T.ITEMS.reduce(function(a,x){a[x.day]=(a[x.day]||0)+1;return a;},{}))')
print('   일차별 개수:', days)
d = json.loads(days)
chk('13일차 6개', d.get('13') == 6, d.get('13'))
chk('1~12일차 개수 그대로(90)', sum(v for k, v in d.items() if k not in ('13','14','15')) == 90, sum(v for k, v in d.items() if k not in ('13','14','15')))
chk('13일차 항목', get('return JSON.stringify(T.ITEMS.filter(function(x){return x.day===13}).map(function(x){return x.jp+"="+x.meaning}))') != '')

dups = get('return JSON.stringify((function(){var s={},o=[];T.ITEMS.forEach(function(x){if(s[x.jp])o.push(x.jp);s[x.jp]=1});return o})())')
chk('중복 일본어 없음', json.loads(dups) == [], dups)

# 13일차 뜻이 기존 일차와 겹치는지
overlap = get("""return JSON.stringify(T.ITEMS.filter(function(x){return x.day===13}).filter(function(x){
  return T.ITEMS.some(function(y){ return y.day!==13 && T.norm(y.meaning)===T.norm(x.meaning); });
}).map(function(x){return x.jp}))""")
chk('13일차 뜻이 기존 단어와 겹치지 않음', json.loads(overlap) == [], overlap)

# --- 13일차 필터 ---
ctx.eval('__T.S.day = "13"; __T.S.mode = "jk-speak"; __T.startRound(false);')
chk('13일차 필터 → 6문제', get('return T.S.queue.length') == 6, get('return T.S.queue.length'))
chk('13일차 문제만', get('return T.S.queue.every(function(x){return x.day===13})') is True)

# --- jk-type : 일본어 → 뜻 ---
jk_cases = {
    'ともだち': ['친구'],
    'でんわ': ['전화'],
    'まど': ['창문'],
    'からだ': ['몸'],
    'どこですか': ['어디예요', '어디에요', '어디입니까', '어디세요', '어디', '어디예요?'],
    'だれですか': ['누구세요', '누구예요', '누구입니까', '누구', '누구세요?'],
}
for jp, ans in jk_cases.items():
    r = judge_in('jk-type', jp, ans)
    chk('jk-type %s → %s' % (jp, '/'.join(ans)), all(v is True for _, v in r), r)
    chk('jk-type %s 다른 뜻 오답' % jp, judge_in('jk-type', jp, ['강아지'])[0][1] is False)

# --- kj-type : 뜻 → 일본어 ---
kj_cases = {
    'ともだち': ['ともだち', '토모다치', '토모다찌'],
    'でんわ': ['でんわ', '덴와'],
    'まど': ['まど', '마도'],
    'からだ': ['からだ', '카라다'],
    'どこですか': ['どこですか', '도코데스카'],
    'だれですか': ['だれですか', '다레데스카'],
}
for jp, ans in kj_cases.items():
    r = judge_in('kj-type', jp, ans)
    chk('kj-type %s → %s' % (jp, '/'.join(ans)), all(v is True for _, v in r), r)
    chk('kj-type %s 한글 뜻 오답' % jp, judge_in('kj-type', jp, ['강아지'])[0][1] is False)

# --- 섞임 오답 (13일차 내부) ---
chk('ともだち ← 전화 오답', judge_in('jk-type', 'ともだち', ['전화'])[0][1] is False)
chk('でんわ ← 친구 오답', judge_in('jk-type', 'でんわ', ['친구'])[0][1] is False)
chk('まど ← 몸 오답', judge_in('jk-type', 'まど', ['몸'])[0][1] is False)
chk('からだ ← 창문 오답', judge_in('jk-type', 'からだ', ['창문'])[0][1] is False)
chk('どこですか ← 누구세요 오답', judge_in('jk-type', 'どこですか', ['누구세요'])[0][1] is False)
chk('だれですか ← 어디예요 오답', judge_in('jk-type', 'だれですか', ['어디예요'])[0][1] is False)
chk('でんわ ← ともだち 오답(kj)', judge_in('kj-type', 'でんわ', ['ともだち'])[0][1] is False)
chk('どこですか ← だれですか 오답(kj)', judge_in('kj-type', 'どこですか', ['だれですか'])[0][1] is False)
# 2026-12-02: 15일차에 どこ/だれ가 단어로 들어와 짧은 꼬리는 13일차 문장형에서 오답
chk('どこですか ← どこ 오답(kj, 분리)', judge_in('kj-type', 'どこですか', ['どこ'])[0][1] is False)
chk('どこですか ← 도코 오답(kj, 분리)', judge_in('kj-type', 'どこですか', ['도코'])[0][1] is False)
chk('だれですか ← だれ 오답(kj, 분리)', judge_in('kj-type', 'だれですか', ['だれ'])[0][1] is False)
chk('だれですか ← 다레 오답(kj, 분리)', judge_in('kj-type', 'だれですか', ['다레'])[0][1] is False)
chk('まど ← 덴와 오답(kj)', judge_in('kj-type', 'まど', ['덴와'])[0][1] is False)

# --- 기존 회귀 ---
old_kj = {'かぎ': ['かぎ', '카기'], 'わたし': ['わたし', '와타시'], 'ほんとう': ['ほんとう', '혼토오', '혼토'], 'すしをください': ['스시오 쿠다사이'], 'がんばって': ['がんばって', '간밧테', '간바테'], 'ぜんぜんだいじょうぶ': ['ぜんぜんだいじょうぶ', '젠젠 다이죠부']}
for jp, ans in old_kj.items():
    r = judge_in('kj-type', jp, ans, day="all")
    chk('회귀 kj-type %s' % jp, all(v is True for _, v in r), r)
old_jk = {'わたし': ['나', '저'], 'ほんとう': ['진짜', '정말'], 'はな': ['꽃', '코'], 'あめ': ['비', '사탕'], 'かぜ': ['바람', '감기']}
for jp, ans in old_jk.items():
    r = judge_in('jk-type', jp, ans, day="all")
    chk('회귀 jk-type %s' % jp, all(v is True for _, v in r), r)
# 동음이의 분리(2026-12-02): 눈 (신체) め / 눈 (날씨) ゆき
chk('눈 (날씨) ← め 오답(kj, 분리)', judge_in('kj-type', 'ゆき', ['め'], day="all")[0][1] is False)
chk('눈 (신체) ← ゆき 오답(kj, 분리)', judge_in('kj-type', 'め', ['ゆき'], day="all")[0][1] is False)
chk('ゆき ← 눈 인정(jk)', judge_in('jk-type', 'ゆき', ['눈'], day="all")[0][1] is True)
# 기존 단어가 13일차 답을 오답으로 처리하는지 (오탐 방지)
chk('ゆき ← 친구 오답', judge_in('jk-type', 'ゆき', ['친구'], day="all")[0][1] is False)

# --- 전체 풀 ---
ctx.eval('__T.S.day = "all"; __T.S.mode = "jk-speak"; __T.S.shuffle = false; __T.startRound(false);')
chk('전체 풀 128문제', get('return T.S.queue.length') == 128, get('return T.S.queue.length'))

# --- 렌더 확인 ---
ctx.eval('__T.S.day = "13"; __T.S.mode = "jk-speak"; __T.S.shuffle = false; __T.startRound(false);')
ctx.eval('__T.S.pos = 0; __T.S.phase = "reveal"; __T.render();')
card = get('return T.els.card.innerHTML')
chk('말하기 reveal 카드에 Day 13 배지', 'Day 13' in card)
chk('말하기 reveal 카드에 정답/발음', ('발음' in card) and ('알아요' in card))

ctx.eval('__T.S.day = "13"; __T.S.mode = "jk-type"; __T.S.shuffle = false; __T.startRound(false);')
ctx.eval('__T.S.phase = "input"; __T.render();')
card = get('return T.els.card.innerHTML')
chk('타자 모드 Day 13 배지', 'Day 13' in card)

fails = [x for x in ok if not x[1]]
print('\n=== %d checks, %d failed ===' % (len(ok), len(fails)))
raise SystemExit(1 if fails else 0)
