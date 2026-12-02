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
        ctx.eval('__T.S.mode = "%s"; __T.S.day = "11"; __T.S.shuffle = false; __T.startRound(false);' % mode)
        found = get('return T.S.queue.some(function(x){return x.jp===' + json.dumps(item_jp) + '})')
        if not found:
            res.append((a, 'not-in-pool'))
            continue
        ctx.eval('(function(){ var q=__T.S.queue; for(var i=0;i<q.length;i++){ if(q[i].jp===' + json.dumps(item_jp) + '){ __T.S.pos=i; break; } } __T.S.phase="input"; __T.render(); })()')
        set_input(a)
        ctx.eval('__T.judge(__T.doc.getElementById("ansInput").value);')
        res.append((a, get('return T.S.last.ok')))
    return res


def judge_in_all(mode, item_jp, answers):
    """전체 풀(day=all)에서 채점"""
    out = []
    for a in answers:
        ctx.eval('__T.S.mode = "%s"; __T.S.day = "all"; __T.S.shuffle = false; __T.startRound(false);' % mode)
        found = get('return T.S.queue.some(function(x){return x.jp===' + json.dumps(item_jp) + '})')
        if not found:
            out.append((a, 'not-in-pool')); continue
        ctx.eval('(function(){ var q=__T.S.queue; for(var i=0;i<q.length;i++){ if(q[i].jp===' + json.dumps(item_jp) + '){ __T.S.pos=i; break; } } __T.S.phase="input"; __T.render(); })()')
        set_input(a)
        ctx.eval('__T.judge(__T.doc.getElementById("ansInput").value);')
        out.append((a, get('return T.S.last.ok')))
    return out
# --- 구조 검사 ---
chk('Day 11 칩 존재', 'data-day="11"' in html and '>11일차<' in html)
chk('헤더 문구 1~15일차', '1~15일차' in html)
chk('전체 단어 112개', get('return T.ITEMS.length') == 112, get('return T.ITEMS.length'))

days = get('return JSON.stringify(T.ITEMS.reduce(function(a,x){a[x.day]=(a[x.day]||0)+1;return a;},{}))')
print('   일차별 개수:', days)
d = json.loads(days)
chk('11일차 6개', d.get('11') == 6, d.get('11'))
chk('1~10일차 개수 그대로(78)', sum(v for k, v in d.items() if k not in ('11','12','13','14','15')) == 78, sum(v for k, v in d.items() if k not in ('11','12','13','14','15')))

dups = get('return JSON.stringify((function(){var s={},o=[];T.ITEMS.forEach(function(x){if(s[x.jp])o.push(x.jp);s[x.jp]=1});return o})())')
chk('중복 일본어 없음', json.loads(dups) == [], dups)

# --- 11일차 필터 ---
ctx.eval('__T.S.day = "11"; __T.S.mode = "jk-speak"; __T.startRound(false);')
chk('11일차 필터 → 6문제', get('return T.S.queue.length') == 6, get('return T.S.queue.length'))
chk('11일차 문제만', get('return T.S.queue.every(function(x){return x.day===11})') is True)

# --- jk-type : 일본어 → 뜻 ---
jk_cases = {
    'かぎ': ['열쇠'],
    'めがね': ['안경'],
    'えいが': ['영화'],
    'おんがく': ['음악'],
    'がんばって': ['힘내', '힘내!', '파이팅', '화이팅', '힘내세요'],
    'これがいい': ['이게 좋아요', '이게 좋아', '이게좋아요'],
}
for jp, ans in jk_cases.items():
    r = judge_in('jk-type', jp, ans)
    chk('jk-type %s → %s' % (jp, '/'.join(ans)), all(v is True for _, v in r), r)
    chk('jk-type %s 엉뚱한 답 오답' % jp, judge_in('jk-type', jp, ['강아지'])[0][1] is False)

# --- kj-type : 뜻 → 일본어 ---
kj_cases = {
    'かぎ': ['かぎ', '카기'],
    'めがね': ['めがね', '메가네'],
    'えいが': ['えいが', '에이가'],
    'おんがく': ['おんがく', '온가쿠'],
    'がんばって': ['がんばって', '간밧테', '간밧테!', '간바테'],
    'これがいい': ['これがいい', '코레가 이이', '코레가이이'],
}
for jp, ans in kj_cases.items():
    r = judge_in('kj-type', jp, ans)
    chk('kj-type %s → %s' % (jp, '/'.join(ans)), all(v is True for _, v in r), r)
    chk('kj-type %s 한글 뜻 오답' % jp, judge_in('kj-type', jp, ['강아지'])[0][1] is False)

# --- 비슷한 단어 오답 처리 (전체 풀) ---
chk('かぎ ← 감 오답', judge_in_all('kj-type', 'かぎ', ['감'])[0][1] is False)
chk('かぎ ← かき 오답', judge_in_all('kj-type', 'かぎ', ['かき'])[0][1] is False)
chk('かぎ ← 카키 오답', judge_in_all('kj-type', 'かぎ', ['카키'])[0][1] is False)
chk('かき ← 카기 오답', judge_in_all('kj-type', 'かき', ['카기'])[0][1] is False)
chk('えいが ← えいか 오답', judge_in_all('kj-type', 'えいが', ['えいか'])[0][1] is False)
chk('おんがく ← 온카쿠 오답', judge_in_all('kj-type', 'おんがく', ['온카쿠'])[0][1] is False)
chk('かぎ → 열쇠 정답(전체)', judge_in_all('jk-type', 'かぎ', ['열쇠'])[0][1] is True)

# --- 기존 단어 회귀 (전체 풀) ---
old_kj = {'わたし': ['わたし', '와타시'], 'ほんとう': ['ほんとう', '혼토오', '혼토'], 'すしをください': ['스시오 쿠다사이'], 'ほん': ['ほん', '혼']}
for jp, ans in old_kj.items():
    r = judge_in_all('kj-type', jp, ans)
    chk('회귀 kj-type %s' % jp, all(v is True for _, v in r), r)
old_jk = {'わたし': ['나', '저'], 'ほんとう': ['진짜', '정말']}
for jp, ans in old_jk.items():
    r = judge_in_all('jk-type', jp, ans)
    chk('회귀 jk-type %s' % jp, all(v is True for _, v in r), r)

# --- 전체 풀 라운드가 84문제인지 ---
ctx.eval('__T.S.day = "all"; __T.S.mode = "jk-speak"; __T.S.shuffle = false; __T.startRound(false);')
chk('전체 풀 112문제', get('return T.S.queue.length') == 112, get('return T.S.queue.length'))

# --- 말하기 모드 렌더 확인 ---
ctx.eval('__T.S.day = "11"; __T.S.mode = "jk-speak"; __T.S.phase="reveal"; __T.startRound(false);')
ctx.eval('__T.S.pos = 0; __T.S.phase = "reveal"; __T.render();')
card = get('return T.els.card.innerHTML')
chk('말하기 reveal 카드에 Day 11 배지', 'Day 11' in card)
chk('말하기 reveal 카드에 정답/발음', ('발음' in card) and ('알아요' in card))

fails = [x for x in ok if not x[1]]
print('\n=== %d checks, %d failed ===' % (len(ok), len(fails)))
raise SystemExit(1 if fails else 0)
