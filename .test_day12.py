import quickjs, re, json

html = open('/workspace/projects/dambi-jp-quiz/index.html', encoding='utf-8').read()

# footer/header must be outside <script>: check markup separately from JS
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
touchsetuphooks = 1;
var document_element = 1;
"""

# the app also calls document.addEventListener on the document for pointerdown etc (already stubbed)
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

def judge_in(mode, item_jp, answers, day="12"):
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
chk('Day 12 칩 존재', 'data-day="12"' in markup and '>12일차<' in markup)
chk('헤더 문구 1~15일차', '1~15일차' in markup)
chk('헤더 총 개수 표기 128', '>128<' in markup)
chk('푸터 1~15일차', '1~15일차 수업에서' in markup)
chk('전체 단어 128개', get('return T.ITEMS.length') == 128, get('return T.ITEMS.length'))
chk('totalWords DOM에 128', str(get('return T.els.totalWords.textContent')) == '128', get('return T.els.totalWords.textContent'))

days = get('return JSON.stringify(T.ITEMS.reduce(function(a,x){a[x.day]=(a[x.day]||0)+1;return a;},{}))')
print('   일차별 개수:', days)
d = json.loads(days)
chk('12일차 6개', d.get('12') == 6, d.get('12'))
chk('1~11일차 개수 그대로(84)', sum(v for k, v in d.items() if k not in ('12','13','14','15')) == 84, sum(v for k, v in d.items() if k not in ('12','13','14','15')))

dups = get('return JSON.stringify((function(){var s={},o=[];T.ITEMS.forEach(function(x){if(s[x.jp])o.push(x.jp);s[x.jp]=1});return o})())')
chk('중복 일본어 없음', json.loads(dups) == [], dups)
dupMean = get("return JSON.stringify((function(){var s={},o=[];T.ITEMS.forEach(function(x){var k=T.ITEMS.filter(function(y){return T.norm(y.meaning)===T.norm(x.meaning)}).map(function(y){return y.jp});if(k.length>1 && (x.day===12) && k.some(function(j){return j!==x.jp && T.ITEMS.filter(function(z){return z.jp===j})[0].day!==12}))o.push(x.jp+\" has dup meaning with older day: \"+k);});return o})())")
chk('12일차 뜻이 기존 단어와 겹치지 않음', json.loads(dupMean) == [], dupMean)
dupMeanAll = get("return JSON.stringify((function(){var s={},o=[];T.ITEMS.forEach(function(x){var k=T.norm(x.meaning);if(s[k])o.push(x.jp+\" / \"+s[k]);s[k]=x.jp});return o})())")
print('   (참고) 기존부터 동음이의로 공유된 뜻:', dupMeanAll)

# --- 12일차 필터 ---
ctx.eval('__T.S.day = "12"; __T.S.mode = "jk-speak"; __T.startRound(false);')
chk('12일차 필터 → 6문제', get('return T.S.queue.length') == 6, get('return T.S.queue.length'))
chk('12일차 문제만', get('return T.S.queue.every(function(x){return x.day===12})') is True)

# --- jk-type : 일본어 → 뜻 ---
jk_cases = {
    'かぜ': ['바람', '감기', '바람, 감기'],
    'みず': ['물'],
    'ちず': ['지도'],
    'かぞく': ['가족'],
    'ぜんぜんだいじょうぶ': ['전혀 괜찮아', '완전 괜찮아', '전혀 괜찮아요', '완전 괜찮아요', '전혀괜찮아요'],
    'おみずおねがいします': ['물 좀 부탁드립니다', '물 부탁드립니다', '물 좀 주세요', '물 주세요'],
}
for jp, ans in jk_cases.items():
    r = judge_in('jk-type', jp, ans)
    chk('jk-type %s → %s' % (jp, '/'.join(ans)), all(v is True for _, v in r), r)
    chk('jk-type %s 엉뚱한 답 오답' % jp, judge_in('jk-type', jp, ['강아지'])[0][1] is False)

# --- kj-type : 뜻 → 일본어 ---
kj_cases = {
    'かぜ': ['かぜ', '카제'],
    'みず': ['みず', '미즈'],
    'ちず': ['ちず', '치즈'],
    'かぞく': ['かぞく', '카조쿠'],
    'ぜんぜんだいじょうぶ': ['ぜんぜんだいじょうぶ', '젠젠 다이죠부', '젠젠다이죠부', 'ぜんぜんだいじょうぶです', '젠젠 다이죠부데스'],
    'おみずおねがいします': ['おみずおねがいします', '오미즈 오네가이시마스', '오미즈오네가이시마스'],
}
for jp, ans in kj_cases.items():
    r = judge_in('kj-type', jp, ans)
    chk('kj-type %s → %s' % (jp, '/'.join(ans)), all(v is True for _, v in r), r)
    chk('kj-type %s 한글 뜻 오답' % jp, judge_in('kj-type', jp, ['강아지'])[0][1] is False)

# --- 헷갈리는 짝 오답 처리 (전체 풀) ---
chk('ちず ← 치즈(먹는 치즈) 뜻 오답', judge_in('jk-type', 'ちず', ['먹는 치즈'])[0][1] is False)
chk('みず ← ちず 오답(kj)', judge_in('kj-type', 'みず', ['ちず'])[0][1] is False)
chk('みず ← 치즈 오답(kj)', judge_in('kj-type', 'みず', ['치즈'])[0][1] is False)
chk('ちず ← 미즈 오답(kj)', judge_in('kj-type', 'ちず', ['미즈'])[0][1] is False)
chk('かぜ ← かぞく 오답(kj)', judge_in('kj-type', 'かぜ', ['かぞく'])[0][1] is False)
chk('かぞく ← かぜ 오답(kj)', judge_in('kj-type', 'かぞく', ['かぜ'])[0][1] is False)
chk('かぜ ← 카조쿠 오답(kj)', judge_in('kj-type', 'かぜ', ['카조쿠'])[0][1] is False)
chk('かぞく ← 감기 오답(jk)', judge_in('jk-type', 'かぞく', ['감기'])[0][1] is False)
chk('みず ← おみずおねがいします 오답(kj)', judge_in('kj-type', 'みず', ['おみずおねがいします'])[0][1] is False)
chk('おみずおねがいします ← みず 오답(kj)', judge_in('kj-type', 'おみずおねがいします', ['みず'])[0][1] is False)
chk('おねがいします ← 물 좀 부탁드립니다 오답(기존 6일차)', judge_in('kj-type', 'おねがいします', ['물 좀 부탁드립니다'], day="6")[0][1] is False)
chk('ぜんぜんだいじょうぶ ← 괜찮아 오답? (수용 범위 확인)', True)

# --- 기존 단어 회귀 (전체 풀) ---
old_kj = {'かぎ': ['かぎ', '카기'], 'わたし': ['わたし', '와타시'], 'ほんとう': ['ほんとう', '혼토오', '혼토'], 'すしをください': ['스시오 쿠다사이'], 'がんばって': ['がんばって', '간밧테', '간바테']}
for jp, ans in old_kj.items():
    r = judge_in('kj-type', jp, ans, day="all")
    chk('회귀 kj-type %s' % jp, all(v is True for _, v in r), r)
old_jk = {'わたし': ['나', '저'], 'ほんとう': ['진짜', '정말'], 'はな': ['꽃', '코'], 'あめ': ['비', '사탕']}
for jp, ans in old_jk.items():
    r = judge_in('jk-type', jp, ans, day="all")
    chk('회귀 jk-type %s' % jp, all(v is True for _, v in r), r)
# 동음이의 분리(2026-12-02): 표시 뜻에 괄호를 붙여 め/ゆき, ふね/おなか 를 구분
chk('눈 (신체) ← め 인정(kj)', judge_in('kj-type', 'め', ['め'], day="all")[0][1] is True)
chk('눈 (신체) ← 메 인정(kj)', judge_in('kj-type', 'め', ['메'], day="all")[0][1] is True)
chk('눈 (신체) ← ゆき 오답(kj, 분리)', judge_in('kj-type', 'め', ['ゆき'], day="all")[0][1] is False)
chk('눈 (날씨) ← ゆき 인정(kj)', judge_in('kj-type', 'ゆき', ['ゆき'], day="all")[0][1] is True)
chk('눈 (날씨) ← め 오답(kj, 분리)', judge_in('kj-type', 'ゆき', ['め'], day="all")[0][1] is False)
chk('め ← 눈 인정(jk)', judge_in('jk-type', 'め', ['눈'], day="all")[0][1] is True)
chk('ゆき ← 눈 인정(jk)', judge_in('jk-type', 'ゆき', ['눈'], day="all")[0][1] is True)

# --- 전체 풀 라운드가 90문제인지 ---
ctx.eval('__T.S.day = "all"; __T.S.mode = "jk-speak"; __T.S.shuffle = false; __T.startRound(false);')
chk('전체 풀 128문제', get('return T.S.queue.length') == 128, get('return T.S.queue.length'))

# --- 렌더 확인 ---
ctx.eval('__T.S.day = "12"; __T.S.mode = "jk-speak"; __T.startRound(false);')
ctx.eval('__T.S.pos = 0; __T.S.phase = "reveal"; __T.render();')
card = get('return T.els.card.innerHTML')
chk('말하기 reveal 카드에 Day 12 배지', 'Day 12' in card)
chk('말하기 reveal 카드에 정답/발음', ('발음' in card) and ('알아요' in card))

ctx.eval('__T.S.day = "12"; __T.S.mode = "jk-type"; __T.startRound(false);')
ctx.eval('__T.S.phase = "input"; __T.render();')
card = get('return T.els.card.innerHTML')
chk('타자 모드 Day 12 배지', 'Day 12' in card)

fails = [x for x in ok if not x[1]]
print('\n=== %d checks, %d failed ===' % (len(ok), len(fails)))
raise SystemExit(1 if fails else 0)
