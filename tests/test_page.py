"""Checks for kalshi_dashboard_v4.html in a headless browser (no network needed, no real money).
Run:  python3 tests/test_page.py        (needs: pip install playwright && playwright install chromium)"""
import os, re, sys, time
from playwright.sync_api import sync_playwright

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
PAGE = "file://" + os.path.abspath(os.path.join(ROOT, "kalshi_dashboard_v4.html"))
FAILS = []
def ok(c, m):
    print(("PASS " if c else "FAIL ") + m)
    if not c: FAILS.append(m)

BAL = "Kalshi returned HTTP 400: insufficient balance"
def R(ago, est, filled=False, err=None, cost=0, now=None):
    return {"t": now - ago, "src": "auto", "env": "prod", "est_cost": est, "filled": filled, "cost_total": cost, "refused": err}

with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(PAGE); pg.wait_for_timeout(1500)
    now = pg.evaluate("Date.now()/1000"); reset = pg.evaluate("BAL_RESET")
    ok(not errs, "the page loads with no script errors: %s" % errs[:1])
    helper = open(os.path.join(ROOT, "kalshi_helper.py"), encoding="utf-8").read()
    hb = re.search(r'HELPER_BUILD = "([^"]+)"', helper).group(1)
    ok(pg.evaluate("HELPER_EXPECT") == hb, "the helper build the page expects matches the helper file (%s)" % hb)
    import json; ver = json.load(open(os.path.join(ROOT, "version.json")))["version"]
    ok(pg.inner_text("#build") == "build " + ver, "build stamp on the page matches version.json: " + pg.inner_text("#build"))

    def setup(orders, saved=None):
        pg.evaluate("s=>{try{localStorage.removeItem('k15balg');if(s)localStorage.setItem('k15balg',JSON.stringify(s))}catch(e){}}", saved)
        pg.evaluate("o=>{acct.info={env:'prod',build:HELPER_EXPECT,ready:true,trading:true};acct.sum={ok:true,balance:225};sim=false;acct.orders=o;"
                    "acct.bud={auto:{'*':{bank:227.89,avail:222,open:0,net:0,w:0,l:0,peak:230,since:1}}};balG.seeded=false;balG.cap=null;balG.n=0;balG.minRef=null;balSeedOnce()}", orders)
    state = lambda: pg.evaluate("({cap:balG.cap,n:balG.n,minRef:balG.minRef})")

    # ---- Kalshi cash guard
    new = [R(60, 28.99, err=BAL, now=now), R(900, 20.37, err=BAL, now=now), R(3600, 5.22, err=BAL, now=now), R(7200, 1.35, True, cost=1.34, now=now), R(9000, 3.1, True, cost=3.09, now=now)]
    new = [o for o in new if o["t"] > reset] or new
    setup(new); s = state()
    ok(s["minRef"] == 5.22 and s["cap"] == 3.13 and s["n"] == 3, "refusals since the last fill give a cap of 60%% of the smallest one: %s" % s)
    old = [dict(o, t=reset - 500 - i) for i, o in enumerate(new)]
    setup(old, saved={"cap": 3.13, "n": 3, "minRef": 5.22, "t": (reset - 100) * 1000, "k": "prod"}); s = state()
    ok(s["cap"] is None and s["n"] == 0, "refusals and a saved limit from before the money was moved are ignored: %s" % s)
    setup(new)
    pg.evaluate("balRefused(4)"); s = state(); ok(s["cap"] == 2.4 and s["minRef"] == 4, "a smaller refusal lowers the cap: %s" % s)
    pg.evaluate("balAccepted(1.5)"); ok(state()["cap"] == 2.4, "a bet well under the cap leaves it alone")
    pg.evaluate("balAccepted(2.3)"); ok(state()["cap"] == 3.59, "a bet near the cap raises it 50%")
    pg.evaluate("balAccepted(4.2)"); ok(state()["cap"] is None, "a bet as big as anything refused clears the limit")

    setup(new); pg.evaluate("()=>{real.auto=true;renderRealAuto()}")
    note = pg.inner_text("#arNote"); ok("insufficient balance" in note and "$3.13" in note, "the real Auto card shows the warning and the cap")
    pg.click("#balClear"); pg.wait_for_timeout(100); ok(state()["cap"] is None and pg.inner_text("#arNote") == "", "'Clear this limit' removes the cap and the warning")

    setup(new)
    r = pg.evaluate("""async()=>{
      window.__lvPlan=window.__lvPlan||lvPlan;lvPlan=(sym,side,stake)=>({ticker:'KXTEST',side,count:Math.floor(stake/0.9),price:90,cost:stake,cap:stake});
      let posts=0;apost=async()=>{posts++;return {ok:false,error:'Kalshi returned HTTP 400: insufficient balance'}};
      const r=await realMirror('auto','ETH','yes',20,{w:Date.now()/1000+300,p:0.95,agree:0,opp:0});
      lvPlan=window.__lvPlan;return {r,posts,cap:balG.cap,txt:real.events[0]}}""")
    ok(r["r"] == "stop" and r["posts"] == 1, "a refused-for-balance bet is not retried: %s" % r["r"])
    ok("insufficient balance" in r["txt"] and "capped" in r["txt"], "the event line says why: " + r["txt"][-110:])
    pg.evaluate("o=>{acct.orders=o;balG.seeded=false;balG.cap=null;balG.n=0;balG.minRef=null;balSeedOnce()}", new)
    sizes = pg.evaluate("""()=>{window.__s=[];window.__rm=window.__rm||realMirror;realMirror=(src,sym,side,st)=>{__s.push(st);return Promise.resolve('x')};autoSt.cap=0.2;
      realAuto({f:0.2},false,[{sym:'ETH',side:'yes',conf:0.95,agree:0,opp:0}],Date.now()/1000+300);return __s}""")
    ok(sizes == [3.13], "real Auto sizes its bet under the cap: %s" % sizes)
    pg.evaluate("balClear()")
    sizes = pg.evaluate("()=>{__s.length=0;realAuto({f:0.2},false,[{sym:'ETH',side:'yes',conf:0.95,agree:0,opp:0}],Date.now()/1000+300);return __s}")
    ok(len(sizes) == 1 and sizes[0] > 20, "with no cap it sizes from the bankroll again: %s" % sizes)
    # ---- real Auto stakes: 2.5x on bets with a 6+ point shrunk edge, 0.5x on the rest (Max bet still caps it); practice Auto unchanged
    sk = pg.evaluate("""async()=>{const out={def:[stkHi,stkLo],box:[$("stkHi").value,$("stkLo").value]};
      const sv={rm:realMirror,fk:fakeKeep};const got=[];realMirror=(src,sym,side,st,meta)=>{got.push([st,meta.smax]);return Promise.resolve('x')};fakeKeep=()=>{};
      const w=Date.now()/1000+300,run=x=>{got.length=0;realAuto({f:0.04},false,[Object.assign({sym:'ETH',side:'yes',conf:0.97,agree:0,opp:0},x)],w);return got[0]};
      out.base=run({});out.hi=run({e:{p:0.97},cost:0.80});out.lo=run({e:{p:0.97},cost:0.95});out.ev=real.events[0];
      const b=budOf("auto","*");out.capped=(()=>{got.length=0;realAuto({f:0.2},false,[{sym:'ETH',side:'yes',conf:0.97,e:{p:0.97},cost:0.80,agree:0,opp:0}],w);return [got[0][0],Math.floor(b.avail*(autoSt.cap||0.2)*100)/100]})();
      realMirror=sv.rm;fakeKeep=sv.fk;return out}""")
    ok(sk["def"] == [2.5, 0.5] and sk["box"] == ["2.5", "0.5"], "real stake multipliers start at 2.5x (6+ point shrunk edge) and 0.5x (the rest): %s" % sk)
    ok(abs(sk["hi"][0] - sk["base"][0] * 2.5) <= 0.02 and sk["hi"][1] == 86 and abs(sk["lo"][0] - sk["base"][0] * 0.5) <= 0.02 and sk["lo"][1] is None and "real stake" in sk["ev"],
       "a 6+ bet gets 2.5x the stake and may pay at most 86c (still 6+ at the fill); the others get 0.5x: %s" % sk)
    ok(sk["capped"][0] <= sk["capped"][1] + 0.01, "Max bet still caps a 2.5x stake: %s" % sk["capped"])
    # ---- stake-split test on practice Auto (shadow only): every split booked on the same bets
    sp = pg.evaluate("""()=>{const sv=autoSt.sp2;autoSt.sp2={rows:[],since:Date.now()};
      spBook({p:0.97,mult:1/0.80,stake:10,pnl:2.5,px:"real"});spBook({p:0.97,mult:1/0.95,stake:10,pnl:-10});const booked=JSON.stringify(autoSt.sp2.rows);
      autoSt.sp2={rows:[[1,10,2,1],[0,10,-10,0],[1,10,3,1],[0,10,1,0]],since:Date.now()};renderSp();
      const tr=[...$("autoSp").querySelectorAll("tr")].map(r=>r.textContent);autoSt.sp2=sv;renderSp();return {booked,tr}}""")
    co = pg.evaluate("""()=>{const sv=[autoSt.cs,autoSt.csR3,JSON.stringify(sellRules)];autoSt.cs={};autoSt.csR3={lose:0,since:Date.now()};sellRules={f85:true};
      cashBook({stake:10,mult:1.2,pnl:-10,hit:false,px:"real",co:{g35t:{nb:0.4}}});cashBook({stake:10,mult:1.2,pnl:2,hit:true,co:{g35t:{nb:0.5}}});cashBook({stake:10,mult:1.2,pnl:-10,hit:false,px:"real",co:{}});
      renderCash();const rows=()=>[...$("autoCo").querySelectorAll("tr[data-r]")];const out={keys:rows().map(r=>r.dataset.r).join(","),all:autoSt.cs.n,real:autoSt.csR3.n,g:autoSt.csR3.g35t,txt:$("autoCo").textContent,row:rows()[0].textContent,hidden:rows().length};
      rows()[0].click();out.clicked=JSON.stringify(sellRules);out.row_after=rows()[0].textContent;rows()[0].click();out.clicked_twice=JSON.stringify(sellRules);
      out.boxes=!!document.getElementById("sellRuleBox");out.summary=$("autoFakeD").querySelector("summary").childNodes[0].textContent.trim();out.stats_hidden=$("autoStats").style.display;
      autoSt.cs=sv[0];autoSt.csR3=sv[1];sellRules=JSON.parse(sv[2]);renderCash();return out}""")
    ok(co["keys"] == "g35t,g35h3,g35,mf40,mf30" and co["hidden"] == 5 and co["all"] == 3 and co["real"] == 2 and co["g"]["saved"] == 1 and co["g"]["sold"] == 0 and co["txt"].startswith("Rule tests ·") and "2 real-fill bets since" in co["txt"] and "2 losers" in co["txt"],
       "the test card's sell rules are the top 5 from the replay plus Flip 85%%, counted on real-fill bets only: %s" % co)
    ok(co["row"].startswith("Bid 35+ points below the model's chance, under 2 min leftoff1110+$4.80") and co["clicked"] == '{"f85":true,"g35t":true}' and co["row_after"].startswith("Bid 35+ points below the model's chance, under 2 min leftON") and co["clicked_twice"] == '{"f85":true,"g35t":false}',
       "clicking a rule's row turns it on for real selling, clicking again turns it off: %s" % [co["row"], co["clicked"], co["clicked_twice"]])
    ok(co["boxes"] is False and co["summary"] == "Test card" and co["stats_hidden"] == "none", "the sell-rule boxes are gone and the practice version is now the Test card: %s" % [co["boxes"], co["summary"]])
    row = [r for r in sp["tr"] if r.startswith("2.5× / 0.5× (real now)")]
    ok(sp["booked"] == "[[1,10,2.5,1],[0,10,-10,0]]" and row and row[0].startswith("2.5× / 0.5× (real now)+$12.50$50.00+25.0%+$7.50") and any(r.startswith("Normal stakes+$5.00") for r in sp["tr"]) and any("Real-fill bets: 2 bets" in r for r in sp["tr"]) and not any("All practice" in r for r in sp["tr"]) and "half" not in sp["tr"][0],
       "practice Auto books every stake split on the same bets, marks the one real Auto uses, and shows only bets that followed a real fill: %s" % sp)
    # ---- Timed bets were removed from the page; the data they left is still carried along unchanged
    gone = pg.evaluate("['simCard','simOnBtn','simTbl','trTbl','simAt','simMin','simRealAll'].filter(i=>document.getElementById(i))")
    ok(gone == [], "the Timed bets card is gone from the page: %s" % gone)
    pg.evaluate("""()=>{const day=new Date().toLocaleDateString('en-CA'),o=(src,t,c,f)=>({filled:true,src,env:'prod',ticker:t,side:'yes',cost_total:c,fill_count:f,day});
      acct.info={env:'prod',ready:true,trading:true};acct.sum={ok:true,balance:225,positions:[]};sim=false;
      acct.orders=[o('auto','KXBTC15M-A',5,8),o('sim','KXSOL15M-C',4,6)];liveRes['KXBTC15M-A']='yes';liveRes['KXSOL15M-C']='yes';
      acct.bud={auto:{'*':{bank:227.89,avail:222,open:0,net:0,w:0,l:0,peak:230,since:1}}};real.auto=false;renderAcctCard()}""")
    rows = pg.evaluate("[...document.querySelectorAll('#acRes tr')].slice(1).map(r=>r.cells[0].innerText)")
    ok(rows == ["Auto mode"], "the Kalshi account card shows only the Auto mode row (no Timed bets row, no All row): %s" % rows)
    ok(pg.evaluate("realStats().all.n") == 2, "an old Timed fill still counts in the account totals")
    sent = pg.evaluate("""async()=>{simSt={start:{BTC:5},tr:{},ref:9};simDef=22.22;simMode='zero';simGain=10;hBase='http://x';let body=null;
      hpost=async(p,o)=>{body=o;return {}};await saveToHelper();const s=body&&body.simstate;return s&&{simSt:s.simSt,simDef:s.simDef,simMode:s.simMode,simGain:s.simGain}}""")
    ok(sent == {"simSt": {"start": {"BTC": 5}, "tr": {}, "ref": 9}, "simDef": 22.22, "simMode": "zero", "simGain": 10},
       "saving to the data folder still sends Timed's saved state unchanged: %s" % sent)
    # ---- the Kalshi live multipliers card stays on screen when Kalshi's price is late (window change, slow reply)
    pg.click("#simBtn"); pg.wait_for_timeout(6000)
    cards = pg.evaluate("""()=>{
      const s0=Object.assign({},lastS,{sim:false,quote:null});sim=false;const sym=s0.selected,wE=s0.tick-s0.elapsed+WINDOW,now=Date.now()/1000;
      const base={sym,tk:"X",yes_bid:0.89,yes_ask:0.90,no_bid:0.10,no_ask:0.11,last:0.9};
      const show=q=>{if(q)quoteBy[sym]=Object.assign({},base,q);else delete quoteBy[sym];render(s0);
        const c=[...document.querySelectorAll('#cards .card')].filter(x=>x.innerText.toLowerCase().includes('kalshi live multipliers'));
        return c.length?c[0].innerText.replace(/\\n+/g,' | ').toLowerCase():null};
      return {fresh:show({close:wE,ts:now}),old10:show({close:wE,ts:now-10}),old30:show({close:wE,ts:now-30}),
              prev:show({close:wE-900,ts:now-2}),none:show(null)}}""")
    ok(cards["fresh"] and "up 1.11x" in cards["fresh"] and "down 9.09x" in cards["fresh"] and "from" not in cards["fresh"], "a fresh Kalshi price shows UP and DOWN multipliers: %s" % cards["fresh"])
    ok(cards["old10"] and "up 1.11x" in cards["old10"] and "price from 10 s ago" in cards["old10"], "a 10 s old price still shows, with its age: %s" % cards["old10"])
    ok(cards["old30"] and "waiting for kalshi's price" in cards["old30"] and "1.11x" not in cards["old30"], "a price older than 20 s is not shown as live: %s" % cards["old30"])
    ok(cards["prev"] and "waiting for kalshi to open this window" in cards["prev"] and "1.11x" not in cards["prev"], "the last window's price is never shown for the new window: %s" % cards["prev"])
    ok(cards["none"] and "waiting for kalshi's price" in cards["none"], "with no price at all the card still shows, saying it is waiting: %s" % cards["none"])
    # ---- a new window's market is fetched by name right away (Kalshi's open-markets list only shows it ~28 s after it opens)
    bn = pg.evaluate("""async()=>{
      sim=false;const out={},real_get=kalshiGet;
      const mk=(tk,end,o)=>Object.assign({ticker:tk,close_time:new Date(end*1000).toISOString(),status:"active",floor_strike:"60000.5",yes_bid_dollars:"0.5000",yes_ask_dollars:"0.5200",no_bid_dollars:"0.4800",no_ask_dollars:"0.5000",last_price_dollars:"0.5100"},o||{});
      const run=async(label,ago,byName,listOf)=>{const sym="BTC",end=Date.now()/1000+900-ago,calls=[];delete quoteBy[sym];delete strike[sym];
        kalshiGet=async p=>{calls.push(p.startsWith("/markets/")?"by-name":"list");if(p.startsWith("/markets/")){const r=byName(p,end);if(r instanceof Error)throw r;return r}return {markets:listOf(end)}};
        let err=null;try{await refreshMarket(sym,end,true)}catch(e){err=e.message}
        const q=quoteBy[sym];out[label]={calls:calls.join("+"),err,got:!!q&&Math.abs(q.close-end)<=5,strike:strike[sym]&&strike[sym].v||null}};
      const prevOnly=end=>[mk("OLD",end-900)],both=end=>[mk("OLD",end-900),mk("NEW",end)];
      byNameOff.BTC=0;
      await run("a",10,(p,end)=>p==="/markets/"+windowTicker("BTC",end)?{market:mk(windowTicker("BTC",end),end)}:new Error("HTTP 404"),prevOnly);
      await run("b",2,(p,end)=>({market:mk(windowTicker("BTC",end),end,{status:"initialized",floor_strike:null})}),prevOnly);
      byNameOff.BTC=0;await run("c",10,()=>new Error("HTTP 404 not found"),both);await run("c2",11,()=>({market:null}),both);
      byNameOff.BTC=0;await run("d",100,()=>{throw new Error("by-name must not be used")},both);
      await run("e",10,()=>new Error("HTTP 429 too many requests"),prevOnly);
      out.ex=windowTicker("BTC",1795649400)+" "+windowTicker("ETH",Date.UTC(2026,10,26,5,0)/1000)+" "+windowTicker("SOL",Date.UTC(2026,2,8,7,15)/1000);
      kalshiGet=real_get;return out}""")
    ok(bn["a"] == {"calls": "by-name", "err": None, "got": True, "strike": 60000.5}, "10 s into a window the new market is found by name, with its strike, even though the list lacks it: %s" % bn["a"])
    ok(bn["b"]["calls"] == "by-name+list" and not bn["b"]["got"] and bn["b"]["err"] is None, "a market that is not open yet (no strike) is not used: %s" % bn["b"])
    ok(bn["c"]["calls"] == "by-name+list" and bn["c"]["got"] and bn["c2"]["calls"] == "list", "a failed by-name fetch falls back to the list and is not retried for a minute: %s / %s" % (bn["c"], bn["c2"]))
    ok(bn["d"]["calls"] == "list" and bn["d"]["got"], "after 45 s into the window only the list is used: %s" % bn["d"])
    ok(bn["e"]["err"] and "429" in bn["e"]["err"], "'too many requests' still reaches the slow-down handling: %s" % bn["e"])
    ok(bn["ex"] == "KXBTC15M-26NOV251830-30 KXETH15M-26NOV260000-00 KXSOL15M-26MAR080315-15", "market names are built in New York time, midnight and the March clock change included: %s" % bn["ex"])
    # ---- early selling of real Auto bets (rules, guards, accounting); every Kalshi call is faked, nothing real is sent
    SELLJS = """async()=>{
  sim=false;refreshBook=()=>{};const out={},TK="KXBTC15M-26NOV251830-30",now=()=>Date.now()/1000;let posts=[];
  // the page's own once-a-second work must not touch these checks while they run (it re-reads prices and calls these two itself), so only this test calls them
  const _rsw=realSellWatch,_acw=autoCashWatch,_ar=acctRefresh;realSellWatch=()=>{};autoCashWatch=()=>{};acctRefresh=async()=>{};      // acctRefresh would reload the order list (and wipe the faked one) after each sale
  apost=async(p,o)=>{posts.push([p,o]);return window.__ans||{ok:true,filled:true,fill_count:10,net:4.9,left:0}};
  const ord=(o)=>Object.assign({filled:true,src:"auto",env:"prod",order_id:"o1",ticker:TK,sym:"BTC",side:"yes",fill_count:10,cost_total:6.2,w:now()+300,t:now()-100},o||{});
  const setup=(o)=>{acct.info={env:"prod",ready:true,trading:true,selling:true,build:HELPER_EXPECT};acct.stale=false;acct.sum={ok:true,balance:100};acct.orders=[ord(o)];
    for(const k in sellSt)delete sellSt[k];sellRules={g35:true,g35t:true};posts=[];window.__ans=null};
  const book=(side,bid,age)=>bid==null?null:(side==="no"?{tk:TK,ts:now()-(age||0),ok:true,no:bid*100+2,yes:(1-bid)*100}:{tk:TK,ts:now()-(age||0),ok:true,yes:bid*100+2,no:(1-bid)*100});
  const go=async(label,o,pCal,bid,mod,age,lag)=>{setup(o);if(mod)mod();const tick=Math.floor(now()),side=(o&&o.side)||"yes";res.BTC={pCal,tick};delete bookBy.BTC;const bk=book(side,bid,age);if(bk)bookBy.BTC=bk;
    quoteBy.BTC=lag||{tk:TK,ts:now(),yes_bid:0.55,yes_ask:0.57,no_bid:0.43,no_ask:0.45};
    _rsw(tick);await new Promise(r=>setTimeout(r,60));out[label]=posts.map(p=>({url:p[0],side:p[1].side,min:p[1].min_price,rule:p[1].rule,ps:p[1].ps}))};
  await go("flip_yes",null,0.95,0.55);                           // bid 55c nets 53c, 42 points under the model's 95%: "35+ below, any time"
  await go("hidden_rule_never_sells",null,0.10,0.55,()=>{sellRules={f85:true}});
  await go("g35_late",{w:now()+100},0.80,0.40,()=>{sellRules={g35t:true}});                 // bid 40c, model 80%, 1:40 left: 35+ below the model under 2 min
  await go("g35_early_no_sale",null,0.80,0.40,()=>{sellRules={g35t:true}});                 // the same with 5 min left: held (that rule needs under 2 min)
  await go("near_miss",{w:now()+100},0.80,0.47);                // bid 47c nets 45.3c after the fee, just short of 35 below 80%
  await go("model_agrees_no_sale",null,0.90,0.93);
  await go("selling_off",null,0.95,0.55,()=>{acct.info.selling=false});
  await go("stale_book",null,0.95,0.55,null,5);
  await go("no_book_yet",null,0.95,null);
  await go("lagging_listed_quote_low_live_book_high",{w:now()+100},0.80,0.85,null,0,{tk:TK,ts:now(),yes_bid:0.38,yes_ask:0.40,no_bid:0.60,no_ask:0.62});
  await go("last_10_seconds",{w:now()+8},0.95,0.55);
  await go("dust_bid",null,0.95,0.04);
  await go("no_rules_on",null,0.95,0.55,()=>{sellRules={}});
  await go("already_sold_row",{closed:true,sold_count:10,sold_net:4.9},0.95,0.55);
  await go("settled_row",{res:"no"},0.95,0.55);
  await go("not_auto_row",{src:"manual"},0.95,0.55);
  await go("stale_helper",null,0.95,0.55,()=>{acct.stale=true});
  await go("live_book_low_listed_quote_high",{w:now()+100},0.80,0.40,null,0,{tk:TK,ts:now(),yes_bid:0.90,yes_ask:0.92,no_bid:0.08,no_ask:0.10});
  await go("flip_no",{side:"no"},0.05,0.50);
  // held 3 s in a row: the 3-second version fires on the third second, not before
  setup({w:now()+100});sellRules={g35h3:true};let t3=Math.floor(now());const put3=()=>{res.BTC={pCal:0.80,tick:t3};bookBy.BTC={tk:TK,ts:now(),ok:true,yes:42,no:60}};
  put3();_rsw(t3);t3++;put3();_rsw(t3);await new Promise(r=>setTimeout(r,30));out.held_2s=posts.length;t3++;put3();_rsw(t3);await new Promise(r=>setTimeout(r,40));out.held_3s=posts.map(p=>p[1].rule);
  // throttle: the same market is not hit twice within 2 s, and an unclear answer is never repeated
  // the page recalculates res.BTC every second, so the faked price and book are put back right before each call
  const fix=()=>{res.BTC={pCal:0.95,tick:Math.floor(now())};bookBy.BTC={tk:TK,ts:now(),ok:true,yes:57,no:45}};
  setup();fix();
  window.__ans={ok:true,filled:false};let t=Math.floor(now());_rsw(t);await new Promise(r=>setTimeout(r,40));fix();_rsw(t);await new Promise(r=>setTimeout(r,40));out.throttle_posts=posts.length;
  sellSt[TK].last-=3;window.__ans={ok:true,filled:false};fix();_rsw(t);await new Promise(r=>setTimeout(r,40));out.after_2s_posts=posts.length;
  setup();apost=async()=>{throw new Error("timeout")};fix();
  _rsw(t);await new Promise(r=>setTimeout(r,40));sellSt[TK].last-=3;fix();_rsw(t);await new Promise(r=>setTimeout(r,40));out.unclear_answer_done=sellSt[TK].done;
  // the fake-money cash-out test reads the same live order book; the table from before is kept aside
  refreshBook=()=>{};autoSt.cs={n:3,f65:{ex:1}};delete autoSt.csV;const fb={sym:"BTC",side:"UP",tk:TK,stake:10,mult:1.1};pendAuto=[fb];res.BTC={pCal:0.10,tick:t};
  bookBy.BTC={tk:TK,ts:now(),ok:true,yes:57,no:45};quoteBy.BTC={tk:TK,ts:now(),yes_bid:0.97,yes_ask:0.98,no_bid:0.02,no_ask:0.03};_acw(t,100);
  out.shadow_bid=fb.co&&fb.co.f85&&fb.co.f85.bid;out.shadow_old_table_kept=JSON.stringify(autoSt.cs0)===JSON.stringify({n:3,f65:{ex:1}})&&autoSt.cs===null&&autoSt.csV===2;pendAuto=[];
  // accounting
  liveRes[TK]="no";
  const full=ord({closed:true,sold_count:10,sold_net:4.9,res:"no"}),part=ord({sold_count:4,sold_net:2.0}),plain=ord({}),win=ord({res:"yes"});
  const oc=r=>{const x=outcome(r);return {won:x.won,net:x.net==null?null:Math.round(x.net*100)/100,pay:x.pay==null?null:Math.round(x.pay*100)/100}};
  out.sold_all_loss=oc(full);out.part_sold_lost_rest=oc(Object.assign({},part,{}));liveRes[TK]="yes";out.part_sold_won_rest=oc(part);out.unsold_won=oc(win);
  delete liveRes[TK];out.part_sold_waiting=oc(part);out.unsold_waiting=oc(plain);out.sold_all_profit=oc(ord({closed:true,sold_count:10,sold_net:7}));
  liveRes[TK]="yes";out.label_full_won=resTxt(full,false);liveRes[TK]="no";out.label_full_lost=resTxt(ord({closed:true,sold_count:10,sold_net:9}),true);delete liveRes[TK];out.label_full=resTxt(full,false);out.label_part=resTxt(part,true);out.label_plain=resTxt(plain,true);
  realSellWatch=_rsw;autoCashWatch=_acw;acctRefresh=_ar;
  return out}"""
    sv = pg.evaluate(SELLJS)
    one = lambda k: len(sv[k]) == 1 and sv[k][0]["url"] == "/account/sell"
    ok(one("flip_yes") and sv["flip_yes"][0]["side"] == "yes" and sv["flip_yes"][0]["rule"] == "g35" and sv["flip_yes"][0]["min"] == 45 and sv["hidden_rule_never_sells"] == [], "a bid 35+ below the model sells a YES bet at the bid minus 10c; a hidden rule (Flip 85%%) never sells even if switched on: %s" % sv["flip_yes"])
    ok(one("g35_late") and sv["g35_late"][0]["rule"] == "g35t" and sv["g35_early_no_sale"] == [], "a bid 35+ points below the model sells it with under 2 min left, not with 5 min left: %s" % sv["g35_late"])
    ok(sv["held_2s"] == 0 and sv["held_3s"] == ["g35h3"], "the 3-second version fires only on the third second in a row: %s" % [sv["held_2s"], sv["held_3s"]])
    ok(one("flip_no") and sv["flip_no"][0]["side"] == "no" and sv["flip_no"][0]["min"] == 40, "a NO bet is sold the same way, from the NO bid: %s" % sv["flip_no"])
    ok(all(sv[k] == [] for k in ("near_miss", "model_agrees_no_sale")), "no rule firing means no sale")
    ok(all(sv[k] == [] for k in ("selling_off", "stale_book", "no_book_yet", "last_10_seconds", "dust_bid", "no_rules_on", "already_sold_row", "settled_row", "not_auto_row", "stale_helper")),
       "nothing is sold when selling is off, the order-book price is stale or missing, under 10 s are left, the bid is dust, no rule is ticked, the bet is sold/settled/not Auto, or the helper is old")
    ok(sv["lagging_listed_quote_low_live_book_high"] == [] and one("live_book_low_listed_quote_high"), "sales are judged from the live order book, not the listed quote that lags by many seconds")
    ok(sv["shadow_bid"] == 0.55 and sv["shadow_old_table_kept"] is True, "the fake cash-out test also reads the live order book, and the table built from the lagging quote is kept aside: %s" % [sv["shadow_bid"], sv["shadow_old_table_kept"]])
    ok(sv["throttle_posts"] == 1 and sv["after_2s_posts"] == 2, "the same bet is not hit twice within 2 s, and is tried again after 2 s: %s then %s" % (sv["throttle_posts"], sv["after_2s_posts"]))
    ok(sv["unclear_answer_done"] is True, "when the answer to a sale is unclear it is never repeated")
    ok(sv["sold_all_loss"] == {"won": False, "net": -1.3, "pay": 4.9} and sv["sold_all_profit"]["won"] is True and sv["sold_all_profit"]["net"] == 0.8, "a bet sold in full is judged by the money it brought back: %s" % sv["sold_all_loss"])
    ok(sv["part_sold_won_rest"] == {"won": True, "net": 1.8, "pay": 8} and sv["part_sold_lost_rest"]["net"] == -4.2 and sv["part_sold_waiting"]["won"] is None, "a part-sold bet pays the sale plus only the contracts still held: %s" % sv["part_sold_won_rest"])
    ok(sv["unsold_won"] == {"won": True, "net": 3.8, "pay": 10} and sv["unsold_waiting"]["won"] is None, "a bet that was never sold is accounted exactly as before")
    ok((sv["label_full_won"], sv["label_full_lost"], sv["label_full"], sv["label_part"], sv["label_plain"]) == ("Sold early: loss · would have won if held", "Sold early: profit · would have lost if held", "Sold early: loss · market not settled yet", "Part sold: Won", "Won"),
       "a bet sold early shows its money result and how it would have ended if held: %s" % [sv["label_full_won"], sv["label_full_lost"], sv["label_full"]])
    # ---- the real bet history shows only bets that went through (attempts that didn't are still kept in the helper's log)
    hh = pg.evaluate("""()=>{const T="KXBTC15M-H",mk=(f,o)=>Object.assign({filled:f,src:"auto",env:"prod",ticker:T+Math.random(),sym:"BTC",side:"yes",cost_total:5,fill_count:8,time:"t",price_cents:60,count:8,order_id:f?"o":null,refused:f?null:"insufficient balance"},o||{});
      liveRes[T]="yes";acct.info={env:"prod",ready:true,trading:true};acct.sum={ok:true,balance:100};acct.orders=[mk(true,{ticker:T}),mk(true,{ticker:T}),mk(false),mk(false)];rhSrc="auto";$("rhw").style.display="block";renderRH();
      return {rows:document.querySelectorAll("#rhTbl tr").length-1,refusal:$("rhTbl").innerText.includes("insufficient"),sum:$("rhSum").innerText,kept:acct.orders.length}}""")
    ok(hh["rows"] == 2 and not hh["refusal"] and "not filled" not in hh["sum"] and hh["kept"] == 4 and "+$6.00" in hh["sum"], "the real bet history hides bets that didn't go through and its totals are unchanged: %s" % hh)
    # ---- bet history layout and the sale status (UP/DOWN, time left when bought, 12-hour times, a Selling column; the Auto card shows tries too)
    H2 = """()=>{const T="KXHYPE15M-26NOV251930-30",t0=1795652897;
  acct.info={env:"prod",ready:true,trading:true,selling:true};acct.sum={ok:true,balance:100};
  acct.orders=[{filled:true,src:"auto",env:"prod",ticker:T,sym:"HYPE",side:"no",cost_total:21.03,fill_count:22.48,time:"2026-11-25 19:28:17",t:t0,w:1795653000,price_cents:99,count:22,order_id:"o9"},
   {filled:true,src:"auto",env:"prod",ticker:"KXDOGE15M-X",sym:"DOGE",side:"yes",cost_total:12.34,fill_count:15,time:"2026-11-25 18:26:56",t:t0-3600,w:t0-3600+95,price_cents:85,count:15,order_id:"o8",closed:true,sold_count:15,sold_net:9.5},
   {filled:true,src:"auto",env:"prod",ticker:"KXBTC15M-Z",sym:"BTC",side:"yes",cost_total:5,fill_count:8,time:"x",t:t0-7200,w:t0-7200+400,price_cents:60,count:8,order_id:"o7"}];
  liveRes[T]="no";
  acct.sells=[{ticker:T,side:"no",env:"prod",t:t0+3,rule:"m10",filled:false,refused:"The bid is now 40¢, below the 88¢ minimum for this sale, so nothing was sold."},{ticker:T,side:"no",env:"prod",t:t0+6,rule:"m10",filled:false,refused:"The bid is now 54¢, below the 88¢ minimum for this sale, so nothing was sold."},
              {ticker:"KXDOGE15M-X",side:"yes",env:"prod",t:t0-3500,rule:"f65",filled:true,fill_count:15,net:9.5}];
  rhSrc="auto";$("rhw").style.display="block";renderRH();
  const head=[...document.querySelectorAll("#rhTbl tr:first-child th")].map(x=>x.innerText),rows=[...document.querySelectorAll("#rhTbl tr")].slice(1).map(r=>[...r.cells].map(c=>c.innerText));
  // the status line
  winStart=winStart||0;const o=acct.orders[0];sellStatus(o,"tried to sell early (Market +10 pts), not sold: The bid is now 54¢, below the 88¢ minimum for this sale; still held");acct.bud={auto:{'*':{bank:227.89,avail:222,open:0,net:0,w:0,l:0,peak:230,since:1}}};real.auto=true;renderRealAuto();
  return {head,rows,status:$("arStats").innerText.replace(/\\\\n+/g," | ")}}"""
    hv = pg.evaluate(H2)
    ok([x.upper() for x in hv["head"]] == ["WINDOW END", "COIN", "SIDE", "TIME LEFT WHEN BOUGHT", "CONTRACTS", "AVG PAID", "MULTIPLIER", "RESULT", "SELLING", "COST", "PAYOUT", "NET"], "the bet history columns: no Limit column, a time-left column and a Selling column: %s" % hv["head"])
    r0, r1, r2 = hv["rows"]
    ok((r0[2], r1[2], r2[2]) == ("DOWN", "UP", "UP"), "sides read UP / DOWN instead of YES / NO")
    ok(re.match(r"^[A-Z][a-z]{2} \d+, \d+:\d\d (AM|PM)$", r0[0]) is not None and r0[0].endswith("7:30 PM"), "each real bet shows the end time of the window it was bought in, on a 12-hour clock: %s" % r0[0])
    FH = """()=>{const sv=avRows;avRows=[{w:1795653000,sym:"HYPE",side:"DOWN",p:0.97,lb:0.95,tau:103,tgt:30,mult:1/0.9,stake:20,pnl:2.22,bank:500,up:false,split:false,res:"WIN"},
      {w:1795652100,sym:"BTC",side:"UP",p:0.95,lb:0.93,tau:95,tgt:1,mult:1.25,stake:10,pnl:-10,bank:480,up:false,split:true,res:"LOSS"},{w:1795653900,sym:"ETH",side:"UP",p:0.96,lb:0.94,tau:200,tgt:1,mult:1.1,stake:5,pnl:null,bank:null,up:null,split:false,res:"OPEN"}];
      $("avCoin").innerHTML='<option value="">All coins</option>';$("avRes").value="";$("avMin").value="0";renderAutoHistory();
      const head=[...document.querySelectorAll("#avTbl tr:first-child th")].map(x=>x.innerText),rows=[...document.querySelectorAll("#avTbl tr")].slice(1).map(r=>[...r.cells].map(c=>c.innerText));avRows=sv;return {head,rows}}"""
    fh = pg.evaluate(FH)
    ok([x.upper() for x in fh["head"]] == [x.upper() for x in hv["head"]], "the fake bet history has the same columns as the real one: %s" % fh["head"])
    f0, f1, f2 = fh["rows"]
    ok(f0 == [r0[0], "HYPE", "DOWN", "1:43", "22.22", "90\u00a2", "\u00d71.11", "Won", "\u2013", "$20.00", "$22.22", "+$2.22"] and f1[7] == "Lost" and f1[10] == "$0.00" and f1[9].endswith("(split)") and f2[7] == "Waiting" and f2[11] == "\u2013",
       "fake rows read like real ones: window, UP/DOWN, time left, contracts, price paid, multiplier, Won/Lost/Waiting, cost, payout, net: %s" % f0)
    ok((r0[3], r1[3], r2[3]) == ("1:43", "1:35", "6:40"), "time left in the window when each bet was bought (m:ss): %s" % [r0[3], r1[3], r2[3]])
    ok(r0[8].startswith("Tried 2") and "not sold" in r0[8] and "54" in r0[8] and r1[8].startswith("Sold 15.00 for $9.50") and r2[8] == "–", "the Selling column shows tries with the reason, sales with the cash back, or a dash: %s / %s" % (r0[8], r1[8]))
    ok("tried to sell early" in hv["status"] and "HYPE DOWN" in hv["status"], "the real Auto card's status line shows a try to sell")
    # ---- Auto prices a bet from the live order book; the listed price (which lags) is not needed and is never used on its own
    AB = """async()=>{
  sim=false;const out={},now=()=>Date.now()/1000,_rsw=realSellWatch,_acw=autoCashWatch,_rb=refreshBook,_rm=refreshMarket,_hb=hBase,_ra=real.auto;
  realSellWatch=()=>{};autoCashWatch=()=>{};let rb=[];refreshBook=(s,t)=>rb.push(t);refreshMarket=async()=>{};real.auto=false;
  const wEnd=Math.floor(now())+120,wStart=wEnd-900,TK=windowTicker("BTC",wEnd);
  const run=(label,o)=>{o=o||{};rb=[];pendAuto=[];autoDone=false;autoG=0;autoNote="";hBase=o.nohelper?null:"http://x";
    for(const s of syms)if(s!=="BTC")delete res[s];
    const tick=Math.floor(now());res.BTC={pCal:0.97,tick,tau:120,anchorLn:11,asrc:"kalshi"};autoStab.BTC={side:"UP",n:9,t:tick-1};
    delete quoteBy.BTC;if(o.q)quoteBy.BTC=Object.assign({tk:TK,close:wEnd,yes_ask:0.80,yes_bid:0.78,no_ask:0.22,no_bid:0.20},o.q);
    delete bookBy.BTC;if(o.bk)bookBy.BTC=Object.assign({tk:TK,ts:now(),ok:true,yes:90,no:12},o.bk);
    autoStep(tick,120,wStart,wEnd);
    out[label]={bets:pendAuto.map(b=>({tk:b.tk,mult:Math.round(b.mult*1000)/1000,ask:b.ask,bid:b.bid})),book_reads:rb.length,note:autoNote}};
  run("stale_listed_fresh_book",{q:{ts:now()-60},bk:{}});
  run("no_listed_fresh_book",{bk:{}});
  run("fresh_listed_no_book",{q:{ts:now()},bk:null});
  run("fresh_listed_book_unreadable",{q:{ts:now()},bk:{ok:false}});
  run("book_nothing_for_sale",{q:{ts:now()},bk:{yes:null}});
  run("no_helper_fresh_listed",{nohelper:true,q:{ts:now()}});
  run("no_helper_stale_listed",{nohelper:true,q:{ts:now()-60}});
  pendAuto=[];autoDone=false;
  // lvPlan for an Auto bet: the order book only
  hBase="http://x";acct.sum={ok:true,balance:100};rb=[];
  bookBy.BTC={tk:TK,ts:now(),ok:true,yes:90,no:12};quoteBy.BTC={tk:TK,close:wEnd,ts:now()-60,yes_ask:0.50,yes_bid:0.48,no_ask:0.52,no_bid:0.50};
  const p1=lvPlan("BTC","UP",20,{cushion:3,max:96,tk:TK,end:wEnd});out.lv_book={ticker:p1.ticker,ask:p1.ask,price:p1.price,err:p1.err||null};
  bookBy.BTC.ts=now()-5;const p2=lvPlan("BTC","UP",20,{cushion:3,max:96,tk:TK,end:wEnd});out.lv_stale_book={err:p2.err,reads:rb.length};
  bookBy.BTC={tk:TK,ts:now(),ok:true,yes:97,no:4};const p3=lvPlan("BTC","UP",20,{cushion:3,max:96,tk:TK,end:wEnd});out.lv_book_too_dear=p3.err;
  quoteBy.BTC.ts=now();const p4=lvPlan("BTC","UP",20,{cushion:3});out.lv_click_listed={ticker:p4.ticker,ask:p4.ask};
  realSellWatch=_rsw;autoCashWatch=_acw;refreshBook=_rb;refreshMarket=_rm;hBase=_hb;real.auto=_ra;delete res.BTC;delete bookBy.BTC;delete quoteBy.BTC;autoDone=false;pendAuto=[];
  return out}"""
    ab = pg.evaluate(AB)
    ok(len(ab["stale_listed_fresh_book"]["bets"]) == 1 and ab["stale_listed_fresh_book"]["bets"][0]["ask"] == 0.9 and len(ab["no_listed_fresh_book"]["bets"]) == 1,
       "Auto bets from a fresh order book even when the listed price is a minute old or missing, at the book's price: %s" % ab["stale_listed_fresh_book"])
    ok(ab["no_listed_fresh_book"]["bets"][0]["tk"] == ab["stale_listed_fresh_book"]["bets"][0]["tk"], "without a listed price the market is found by its name")
    ok(ab["fresh_listed_no_book"]["bets"] == [] and ab["fresh_listed_no_book"]["book_reads"] == 1 and ab["fresh_listed_book_unreadable"]["bets"] == [] and ab["book_nothing_for_sale"]["bets"] == [],
       "a fresh listed price alone never places an Auto bet: no order book means it reads one and waits, an unreadable or empty book means no bet")
    ok(len(ab["no_helper_fresh_listed"]["bets"]) == 1 and ab["no_helper_stale_listed"]["bets"] == [], "with no helper running (fake money only) the fresh listed price is still used, and a stale one is not")
    ok(ab["lv_book"] == {"ticker": ab["lv_book"]["ticker"], "ask": 90, "price": 93, "err": None} and ab["lv_click_listed"]["ask"] == 50, "a real Auto order is sized from the order book (90c), not the listed 50c; a manual click still uses the listed quote: %s" % ab["lv_book"])
    ok(ab["lv_stale_book"]["err"].endswith("stale") and ab["lv_stale_book"]["reads"] == 1 and "above the 96" in ab["lv_book_too_dear"], "a stale book refreshes and retries instead of falling back; a book price above what the bet is worth is refused")
    # ---- exit log: each Auto position's path (model, live book, listed quote) and a snapshot of every sale, sent to the helper after the result
    EX = """async()=>{
  const out={},now=()=>Date.now()/1000,sv={rb:refreshBook,kg:kalshiGet,hp:hpost,hb:hBase,rsw:realSellWatch,acw:autoCashWatch,ew:exitWatch};
  realSellWatch=()=>{};autoCashWatch=()=>{};refreshBook=()=>{};hBase="http://x";sim=false;kalshiSlowUntil=0;
  const ew=exitWatch;exitWatch=()=>{};      // the page's own once-a-second work must not run the exit log while these checks do
  for(const k in exitPos)delete exitPos[k];exitQ=[];exitSent=0;exitErr="";
  const end=Math.floor(now())+100,TK=windowTicker("BTC",end),T=Math.floor(now());
  acct.info={env:"prod",ready:true,trading:true,selling:true,build:HELPER_EXPECT};
  acct.orders=[{filled:true,src:"auto",env:"prod",order_id:"o1",ticker:TK,sym:"BTC",side:"yes",fill_count:10,cost_total:9,w:end,t:T-30}];
  pendAuto=[{w:end-900,sym:"BTC",side:"UP",tk:TK,rk:end+"|BTC|UP",tau:130,stake:9,mult:1/0.9}];
  const put=(p,yb)=>{res.BTC={pCal:p,pRaw:p+0.01,tick:T,P:60000.5,tau:100,an:{sigma:0.0005},q:[59900,59950,60000,60060,60100]};bookBy.BTC={tk:TK,ts:now(),ok:true,yes:100-(100-yb)+2,no:100-yb};quoteBy.BTC={tk:TK,ts:now()-12,yes_bid:0.95,no_bid:0.04,yes_ask:0.96,no_ask:0.05,close:end}};
  put(0.90,94);res.BTC.tick=T-30;ew(T-30);put(0.85,93);res.BTC.tick=T-15;ew(T-15);put(0.80,93);ew(T);ew(T);
  const e=exitPos["real|o1"],f=exitPos["fake|"+end+"|BTC|UP"];
  out.rows=e&&e.rows.length;out.row=e&&e.rows[2];out.fake_rows=f&&f.rows.length;out.fake_entry=f&&Math.round(f.entry*1000)/1000;
  const x=exitSale("real|o1","m10",0.80,0.93);out.snap=x;
  // after the sale the bid goes up to 97c, then the window closes
  put(0.95,97);res.BTC.tick=Math.floor(now())+1;ew(Math.floor(now())+1);
  for(const k in exitPos)exitPos[k].end=now()-3;
  let posted=null;hpost=async(p,o)=>{posted=[p,o.rows.length];return {ok:true,added:o.rows.length}};exitBusy=false;
  let asks=0;kalshiGet=async p=>{asks++;return {market:{ticker:TK,result:"yes",expiration_value:"60010.25",floor_strike:60000}}};
  exitClose(now());await new Promise(r=>setTimeout(r,30));exitClose(now());
  out.queued=exitQ.length;out.asks=asks;const q=exitQ.find(r=>r.key==="real|o1");
  out.final=q&&{res:q.res,won:q.won,settle_value:q.settle_value,strike:q.strike,max_after:q.sales[0].max_bid_after,contracts:q.contracts};
  await new Promise(r=>setTimeout(r,30));
  out.posted=posted;out.after_flush={q:exitQ.length,sent:exitSent};
  // an old helper (no /data/exits): the positions stay queued and the note says why
  exitQ=[{key:"k1"}];hpost=async()=>{throw new Error("HTTP 404")};exitLastFlush=0;exitBusy=false;exitFlush(now());await new Promise(r=>setTimeout(r,30));out.old_helper={q:exitQ.length,err:exitErr};
  // nothing is recorded in a practice run
  for(const k in exitPos)delete exitPos[k];sim=true;ew(T);out.sim_rows=Object.keys(exitPos).length;sim=false;
  // the fake cash-out test leaves a snapshot when a rule fires
  pendAuto=[{w:end-900,sym:"BTC",side:"UP",tk:TK,rk:end+"|BTC|UP",tau:130,stake:9,mult:1/0.9}];for(const k in exitPos)delete exitPos[k];for(const k in exitPos)exitPos[k].end=end;
  Object.assign(pendAuto[0],{end});res.BTC={pCal:0.90,tick:T};bookBy.BTC={tk:TK,ts:now(),ok:true,yes:42,no:60};sv.acw(T,100);
  const fe=exitPos["fake|"+end+"|BTC|UP"];out.fake_snap_rules=fe?fe.sales.map(s=>s.rule).sort().join(","):null;
  realSellWatch=sv.rsw;autoCashWatch=sv.acw;exitWatch=sv.ew;refreshBook=sv.rb;kalshiGet=sv.kg;hpost=sv.hp;hBase=sv.hb;pendAuto=[];acct.orders=[];exitQ=[];exitSent=0;exitErr="";for(const k in exitPos)delete exitPos[k];delete res.BTC;delete bookBy.BTC;delete quoteBy.BTC;
  return out}"""
    ex = pg.evaluate(EX)
    ok(ex["rows"] == 3 and ex["fake_rows"] == 3 and ex["row"][2] == 0.8 and ex["row"][4] == 93 and ex["row"][5] == 5 and ex["row"][7] == 0.95 and len(ex["row"]) == 15 and ex["row"][11] == 0.0005 and abs(ex["row"][12] - 55 / 60000.5) < 1e-6 and ex["row"][13] is not None and ex["fake_entry"] == 0.9, "every second of a real and a fake Auto position is recorded once (model chance, live bids, listed quote, volatility, model range and uncertainty): %s" % ex["row"])
    sn = ex["snap"]
    ok(sn and sn["model"] == 0.8 and sn["bid"] == 0.93 and sn["gap"] == 0.125 and sn["left"] >= 98 and sn["upnl_per"] == 0.025 and sn["upnl"] == 0.254 and sn["move15"] == -0.05 and sn["move30"] == -0.1,
       "a sale's snapshot has the model chance, the market price, the gap, time left, unrealized P&L and how the model moved: %s" % sn)
    ok(ex["final"] == {"res": "yes", "won": True, "settle_value": 60010.25, "strike": 60000, "max_after": 0.97, "contracts": 10} and ex["queued"] == 2, "after the close it adds the highest bid after the sale and Kalshi's result and settlement value: %s" % ex["final"])
    ok(ex["posted"] == ["/data/exits", 2] and ex["after_flush"] == {"q": 0, "sent": 2}, "finished positions go to the helper's exit log: %s" % ex["posted"])
    ok(ex["old_helper"]["q"] == 1 and "updated helper" in ex["old_helper"]["err"], "with the old helper they wait in the browser and the note says why")
    ok(ex["sim_rows"] == 0 and ex["fake_snap_rules"] == "g35,g35t", "nothing is recorded in a practice run; the fake cash-out test leaves a snapshot for each rule that fires: %s" % ex["fake_snap_rules"])
    # ---- skip log: every 2 s while Auto looks, each coin at 70%+ with the first check that stopped it; saved after Kalshi's results, never shown
    SK = """async()=>{
  const out={},now=()=>Date.now()/1000,sv={rb:refreshBook,kg:kalshiGet,hp:hpost,hb:hBase,learn:autoSt.learn};
  hBase="http://x";sim=false;kalshiSlowUntil=0;autoSt.learn={};skipW=null;skipDone=[];skipQ=[];for(const k in skipRead)delete skipRead[k];
  let reads=[];refreshBook=(s,t)=>reads.push(s);
  const wEnd=Math.floor(now()/900)*900+900,wStart=wEnd-900,T=Math.floor(now()/2)*2,TK=windowTicker("BTC",wEnd);
  for(const s of syms)delete res[s];
  res.BTC={pCal:0.97,tick:T,tau:120,asrc:"kalshi"};res.ETH={pCal:0.15,tick:T,tau:120,asrc:"kalshi"};res.DOGE={pCal:0.75,tick:T,tau:120,asrc:"kalshi"};res.SOL={pCal:0.55,tick:T,tau:120,asrc:"kalshi"};
  autoStab.BTC={side:"UP",n:9,t:T};autoStab.ETH={side:"DOWN",n:9,t:T};
  bookBy.BTC={tk:TK,ts:now(),ok:true,yes:90,no:12};delete bookBy.ETH;
  pendAuto=[{w:wStart,sym:"BTC",side:"UP",tau:120,edge:0.05,lb:0.95,mult:1/0.906,stake:10,tk:TK,rk:wEnd+"|BTC|UP",rw:0}];
  autoNote="Best so far: BTC UP";
  skipWatch(T,120,wStart,wEnd);skipWatch(T,120,wStart,wEnd);skipWatch(T+1,119,wStart,wEnd);
  const w=skipW;out.rows=w.rows.map(x=>[x[2],x[3],x[4],x[5],x[7],x[13]]);out.reads=reads.slice();out.bets=w.bets.map(b=>b.sym+" "+b.side);out.notes=w.notes.length;out.btc=w.rows.find(x=>x[2]==="BTC");
  skipWatch(T+2,300,wStart,wEnd);out.too_early=w.rows.length;      // more than 4:00 left: nothing recorded
  // the window ends: the record waits for Kalshi's result for each coin, then goes to the helper
  w.end=now()-3;let asks=[];kalshiGet=async p=>{asks.push(p);return {market:{result:p.includes("BTC")?"yes":"no",expiration_value:"1.5",floor_strike:1}}};
  let posted=null;hpost=async(p,o)=>{posted=[p,o.rows.length,o.rows[0]];return {ok:true}};
  skipWatch(T+4,890,wStart+900,wEnd+900);
  for(let i=0;i<4;i++){skipDone.forEach(x=>x.lastAsk=0);skipClose(now());await new Promise(r=>setTimeout(r,20))}
  skipLastFlush=0;skipClose(now());await new Promise(r=>setTimeout(r,20));
  out.asks=asks.length;out.posted=posted&&{path:posted[0],n:posted[1],res:posted[2].res,coins:posted[2].coins,bets:posted[2].bets.length,key:posted[2].key.startsWith("skip|")};out.queue_after=skipQ.length;
  // practice runs record nothing
  skipW=null;sim=true;skipWatch(T,120,wStart,wEnd);out.sim=skipW===null;sim=false;
  refreshBook=sv.rb;kalshiGet=sv.kg;hpost=sv.hp;hBase=sv.hb;autoSt.learn=sv.learn;skipW=null;skipDone=[];skipQ=[];pendAuto=[];for(const s of ["BTC","ETH","DOGE","SOL"]){delete res[s];delete autoStab[s];delete bookBy[s]}
  return out}"""
    sk = pg.evaluate(SK)
    ok(sk["rows"] == [["BTC", 1, 0.97, 1, 90, "ok"], ["ETH", 0, 0.85, 0, None, "band"], ["DOGE", 1, 0.75, 0, None, "band"]] and sk["btc"][11] == 0.906,
       "each coin at 70 percent or more is recorded once per 2 s with its confidence, band, live ask, cost, edge and the check that stopped it (coins under 70 percent are left out): %s" % sk["rows"])
    ok(sk["reads"] == ["ETH"] and sk["bets"] == ["BTC UP"] and sk["too_early"] == 3, "an 80 percent coin with no order-book price gets one read; Auto's bet is kept; nothing is recorded with more than 4:00 left")
    ok(sk["posted"] and sk["posted"]["path"] == "/data/skips" and sk["posted"]["res"]["BTC"]["res"] == "yes" and sk["posted"]["coins"] == ["BTC", "ETH", "DOGE"] and sk["queue_after"] == 0,
       "after the close each coin gets Kalshi's result and the window goes to the helper's skip log: %s" % sk["posted"])
    ok(sk["sim"] is True, "nothing is recorded in a practice run")
    # ---- the real early-selling table on the bet history: only real fills, only ticked rules, judged on Kalshi's result
    ST = """()=>{
  const sv={s:acct.sells,i:acct.info,r:Object.assign({},liveRes),rules:sellRules,src:rhSrc};
  acct.info=Object.assign({},acct.info||{},{env:"prod"});sellRules={f65:true,m10:true};
  liveRes["T1"]="no";liveRes["T2"]="yes";liveRes["T3"]="yes";delete liveRes["T4"];
  acct.sells=[
    {env:"prod",src:"auto",rule:"m10",filled:true,fill_count:10,net:9.2,gross:9.3,ticker:"T1",side:"yes",buy_oid:"b1"},      // loser saved: +9.20
    {env:"prod",src:"auto",rule:"m10",filled:true,fill_count:5,net:4.7,gross:4.75,ticker:"T2",side:"yes",buy_oid:"b2"},      // winner sold in two parts: 4.70+4.60-10 = -0.70
    {env:"prod",src:"auto",rule:"m10",filled:true,fill_count:5,net:4.6,gross:4.65,ticker:"T2",side:"yes",buy_oid:"b2"},
    {env:"prod",src:"auto",rule:"f65",filled:true,fill_count:8,net:2.4,gross:2.45,ticker:"T3",side:"yes",buy_oid:"b3"},      // flip sold a winner cheap: 2.40-8 = -5.60
    {env:"prod",src:"auto",rule:"m10",filled:true,fill_count:4,net:3.6,gross:3.62,ticker:"T4",side:"no",buy_oid:"b4"},       // market not settled yet
    {env:"prod",src:"auto",rule:"m10",filled:false,fill_count:0,ticker:"T1",side:"yes",buy_oid:"b1"},                       // a try that didn't fill: not a sale
    {env:"prod",src:"auto",rule:"m05",filled:true,fill_count:3,net:2.8,ticker:"T1",side:"yes",buy_oid:"b9"},                 // a rule that is off now
    {env:"demo",src:"auto",rule:"m10",filled:true,fill_count:3,net:2.8,ticker:"T1",side:"yes",buy_oid:"b8"}];               // the other account
  const st=sellStats();rhSrc="auto";renderRHSell();
  const out={S:st.S,off:st.off,rows:[...document.querySelectorAll("#rhSellTbl tr")].map(tr=>[...tr.children].map(td=>td.textContent)),txt:$("rhSellTxt").textContent,shown:$("rhSell").style.display};
  sellRules={};renderRHSell();out.none=$("rhSellTxt").textContent;
  acct.sells=sv.s;acct.info=sv.i;for(const k in liveRes)delete liveRes[k];Object.assign(liveRes,sv.r);sellRules=sv.rules;rhSrc=sv.src;renderRHSell();
  return out}"""
    st = pg.evaluate(ST)
    rows = {r[0]: r for r in st["rows"][1:]}
    ok(rows["Market +10 pts"] == ["Market +10 pts", "3", "1", "+$9.20", "1", "-$0.70", "93\u00a2", "+$8.50", "1"] and rows["Flip 65%+"][1:] == ["1", "0", "\u2013", "1", "-$5.60", "31\u00a2", "-$5.60", "0"],
       "per ticked rule: bets sold, losers saved and winners sold (a sale in two parts counts once), money per bet, price sold at, net vs holding, unsettled: %s" % st["rows"][1:])
    ok(len(st["rows"]) == 3 and st["off"] == 1 and "not counted" in st["txt"] and st["shown"] == "block", "a try that didn't fill, the other account and a rule that is off now are left out")
    ok("No early-selling rule is ticked" in st["none"], "with no rule ticked the table says so")
    # ---- nothing for sale: that coin is dropped and Auto looks for another one in the same window
    pg.evaluate("()=>{if(window.__rm)realMirror=window.__rm}")      # an earlier check stands in for realMirror
    NS = """async()=>{
  const out={},now=()=>Date.now()/1000,sv={ap:apost,ai:acct.info,rb:refreshBook,ra:real.auto,hb:hBase,ar:acctRefresh,learn:autoSt.learn,bank:autoSt.bank,peak:autoSt.peak};
  sim=false;hBase="http://x";refreshBook=()=>{};acctRefresh=async()=>{};acct.info=Object.assign({},acct.info||{},{ready:true,trading:true,env:"prod",build:HELPER_EXPECT});real.auto=false;
  const wEnd=Math.floor(now())+120,wS=wEnd-900,TK=s=>windowTicker(s,wEnd);
  winStart=wS;
  // a. how a refusal is classified
  bookBy.BTC={tk:TK("BTC"),ts:now(),ok:true,yes:90,no:12};acct.sum={ok:true,balance:500};
  const ask=async ans=>{apost=async()=>ans;return realMirror("auto","BTC","UP",20,{w:wEnd,p:0.97,tk:TK("BTC")})};
  out.zero_fill=await ask({ok:true,filled:false,fill_count:0});
  out.nothing=await ask({ok:false,error:"Nothing is for sale at 93¢ or better right now, so nothing was bought."});
  out.resting=await ask({ok:false,error:"Kalshi returned HTTP 409: fill or kill insufficient resting volume"});
  out.price=await ask({ok:false,error:"The price is now 95¢, above the 93¢ this bet is worth, so it wasn't placed."});
  bookBy.BTC={tk:TK("BTC"),ts:now(),ok:true,yes:null,no:12};out.empty_book=await realMirror("auto","BTC","UP",20,{w:wEnd,p:0.97,tk:TK("BTC")});
  // b. the coin is dropped and Auto picks another one in the same window
  autoSt.learn={};autoSt.bank=1000;autoSt.peak=1000;autoNS={w:0,s:new Set()};
  for(const s of syms)delete res[s];
  const T=Math.floor(now());
  res.BTC={pCal:0.99,tick:T,tau:120,anchorLn:11,asrc:"kalshi"};res.ETH={pCal:0.03,tick:T,tau:120,anchorLn:7,asrc:"kalshi"};
  autoStab.BTC={side:"UP",n:9,t:T-1};autoStab.ETH={side:"DOWN",n:9,t:T-1};
  bookBy.BTC={tk:TK("BTC"),ts:now(),ok:true,yes:90,no:12};bookBy.ETH={tk:TK("ETH"),ts:now(),ok:true,yes:16,no:85};
  pendAuto=[{w:wS,sym:"BTC",side:"UP",rk:wEnd+"|BTC|UP",stake:10,mult:1.1,tk:TK("BTC")}];autoDone=true;
  autoNoSale("BTC","UP",wS,wEnd);
  out.after_drop={pend:pendAuto.length,done:autoDone,note:autoNote,excl:[...autoNS.s]};
  autoStep(T,120,wS,wEnd);
  out.new_pick=pendAuto.map(b=>b.sym+" "+b.side);out.stamp=pendAuto.map(b=>[b.conf,b.mk,b.bp,b.be]);out.size=pendAuto.map(b=>[b.sf,b.ss,b.stake]);
  // c. with the window's other bet still standing, nothing new is picked
  pendAuto=[{w:wS,sym:"ETH",side:"DOWN",rk:wEnd+"|ETH|DOWN",stake:10,mult:1.1},{w:wS,sym:"SOL",side:"UP",rk:wEnd+"|SOL|UP",stake:10,mult:1.1}];autoDone=true;
  autoNoSale("SOL","UP",wS,wEnd);out.other_leg={pend:pendAuto.map(b=>b.sym),done:autoDone};
  // d. too late in the window
  pendAuto=[{w:wS,sym:"ETH",side:"DOWN",rk:wEnd+"|ETH|DOWN",stake:10,mult:1.1}];autoDone=true;
  autoNoSale("ETH","DOWN",wS,now()+20);out.too_late={pend:pendAuto.length,done:autoDone};
  apost=sv.ap;acct.info=sv.ai;refreshBook=sv.rb;real.auto=sv.ra;hBase=sv.hb;acctRefresh=sv.ar;autoSt.learn=sv.learn;autoSt.bank=sv.bank;autoSt.peak=sv.peak;
  pendAuto=[];autoDone=false;autoNS={w:0,s:new Set()};for(const s of ["BTC","ETH"]){delete res[s];delete autoStab[s];delete bookBy[s]}
  return out}"""
    ns = pg.evaluate(NS)
    ok([ns[k] for k in ("zero_fill", "nothing", "resting", "empty_book")] == ["nosale"] * 4 and ns["price"] == "retry",
       "no contracts at the price (unfilled, nothing for sale, not enough resting, empty book) stops that coin; a price above what the bet is worth still retries: %s" % ns)
    ok(ns["after_drop"]["pend"] == 0 and ns["after_drop"]["done"] is False and ns["after_drop"]["excl"] == ["BTC"] and ns["new_pick"] == ["ETH DOWN"],
       "the coin's fake bet is dropped and Auto picks another coin that passes every check, never the dropped one: %s" % ns["new_pick"])
    ok(ns["stamp"] == [[0.97, 0.85, 0.892, 0.033]], "each fake Auto bet is stamped with the market's chance, the blended chance and its edge: %s" % ns["stamp"])
    ok(ns["other_leg"] == {"pend": ["ETH"], "done": True} and ns["too_late"] == {"pend": 1, "done": True}, "no new pick while the window's other bet stands, or under 25 s left")
    # ---- market-blend test (shadow only): books what "only bet when the blended chance beats the price" would have kept and dropped
    BL = """()=>{
  const sv=autoSt.bl,out={};autoSt.bl={};
  // a bet the blend keeps (market agrees) and one it drops (market far below the model)
  blBook({be:0.03,conf:0.97,bp:0.95,mk:0.94,hit:true,stake:10,pnl:0.5,px:"real"});
  blBook({be:-0.06,conf:0.95,bp:0.87,mk:0.83,hit:false,stake:10,pnl:-10});
  blBook({be:null,conf:0.95,hit:true,stake:10,pnl:1});      // no market price recorded: not counted
  const a=autoSt.bl.all;out.n=a.n;out.b0=a.b0;out.b2=a.b2;out.real=autoSt.bl.real.n;
  renderBl();out.html=$("autoBl").textContent;
  autoSt.bl=sv;renderBl();return out}"""
    bl = pg.evaluate(BL)
    ok(bl["n"] == 2 and bl["real"] == 1 and bl["b0"] == {"kn": 1, "kw": 1, "ks": 10, "kp": 0.5, "dn": 1, "dw": 0, "ds": 10, "dp": -10} and bl["html"].startswith("Market blend ·") and "real-fill bets" in bl["html"],
       "the market-blend table keeps the bet whose blended chance beats the price and drops the other; bets with no market price are left out: %s" % bl["b0"])
    # ---- the signal popup shows only a fired signal, as it was when it fired
    SF = """()=>{const base=Object.assign({},lastS),sel=base.selected,out={},w=1795800000;dismissed.clear();
  const rows=()=>[...document.querySelectorAll('#sig .sigrow.up,#sig .sigrow.dn')].filter(e=>!e.classList.contains('leaving')).map(e=>e.textContent.replace(/\s+/g," ").trim());
  const live={w,sym:sel,side:"UP",p:0.93,tau:200,final:1,lo:1,hi:1,target:1,price:1};
  render(Object.assign({},base,{signals:[live],fired:[]}));out.above_not_fired=rows();
  render(Object.assign({},base,{signals:[live],fired:[{w,sym:sel,side:"UP",p:0.912,tau:205}]}));out.fired=rows();
  render(Object.assign({},base,{signals:[],fired:[{w,sym:sel,side:"UP",p:0.912,tau:205}]}));out.after_drop=rows();
  render(Object.assign({},base,{signals:[live],fired:[{w,sym:"ZZZ",side:"UP",p:0.95,tau:100}]}));out.other_coin=rows();
  dismissed.add(w+"|"+sel+"|UP");render(Object.assign({},base,{signals:[live],fired:[{w,sym:sel,side:"UP",p:0.912,tau:205}]}));out.closed=rows();
  dismissed.clear();render(base);return out}"""
    sf = pg.evaluate(SF)
    ok(sf["above_not_fired"] == [] and len(sf["fired"]) == 1 and "fired with 03:25 left" in sf["fired"][0] and "91.2%" in sf["fired"][0] and sf["after_drop"] == sf["fired"],
       "no popup for a coin that is above the threshold but hasn't fired; a fired one shows its time and confidence at firing and stays when the live confidence drops: %s" % sf["fired"])
    ok(sf["other_coin"] == [] and sf["closed"] == [], "another coin's signal and a closed one don't show")
    ok(ns["size"] and ns["size"][0][0] == 0.0379 and 0 < ns["size"][0][1] < ns["size"][0][2], "each fake bet records a corrected Kelly fraction and a smaller shadow stake when the market is below the model: %s" % ns["size"])
    # ---- sizing test (shadow only): profit with the current stakes vs the corrected stakes
    SZ = """()=>{const sv=autoSt.sz,out={};autoSt.sz={rows:[]};
  szBook({ss:2,stake:10,pnl:1,px:"real"});      // a winner: current +1.00, corrected +0.20
  szBook({ss:0,stake:20,pnl:-20});               // a loser the corrected sizing wouldn't have bet: current -20, corrected 0
  szBook({ss:null,stake:5,pnl:1});               // no market price recorded: left out
  out.rows=autoSt.sz.rows;renderSz();out.txt=$("autoSz").textContent;
  autoSt.sz=sv;renderSz();return out}"""
    sz = pg.evaluate(SZ)
    ok(sz["rows"] == [[1, 0.2, 10, 2, 1], [-20, 0, 20, 0, 0]] and "$10.00+$1.00" in sz["txt"] and "$2.00+$0.20" in sz["txt"] and "All fake bets" not in sz["txt"],
       "the sizing table books each bet's profit at its current stake and at the corrected stake; bets with no market price are left out: %s" % sz["rows"])
    # ---- display clean-up: removed boxes, labels and columns stay removed
    cu = pg.evaluate("""()=>({minbox:!!document.getElementById("sellMin"),realtag:!!document.querySelector("#autoK + .modetag"),free:$("arStats").innerText.includes("Free to bet"),
      summ:$("autoFakeD").querySelector("summary").childNodes[0].textContent.trim(),acct:document.querySelector("#acctCard .k").textContent,
      pickhead:[...document.querySelectorAll("#pickTbl th")].map(x=>x.textContent),diag:document.querySelector("#diagBox summary").textContent,tbl:document.querySelector("#tblBox summary").textContent})""")
    ok(not cu["minbox"] and not cu["realtag"] and not cu["free"] and cu["summ"].startswith("Test card") and "(" not in cu["summ"] and cu["acct"] == "Kalshi account",
       "the Auto card has no minimum-bid box, no Real money tag, no Free to bet; the Auto fake part reads Test card; the account card title has no (real money): %s" % cu)
    ok("Old ranking, net per $1" not in cu["pickhead"] and cu["diag"] == "Data sources & diagnostics" and cu["tbl"] == "All coins: prices, targets, moves and forecasts", "the old-ranking column and the bracketed title notes are gone")
    # ---- Early bot: buys the coin priced nearest 40c in the first 5 minutes, cashes out the first second it shows the profit target
    EB = """async()=>{
  const out={},now=()=>Date.now()/1000,sv={rb:refreshBook,kg:kalshiGet,ap:apost,hb:hBase,ar:acctRefresh,eb:JSON.parse(JSON.stringify(ebSt)),bud:acct.bud,info:acct.info,sum:acct.sum,re:real.early,sth:saveToHelper};
  refreshBook=()=>{};hBase="http://x";sim=false;kalshiSlowUntil=0;acctRefresh=async()=>{};saveToHelper=()=>{};
  out.defaults=[ebNew().cap,ebNew().tgt];ebSt=ebNew();ebSt.bank=100;ebSt.cap=0.10;ebSt.tgt=0.5;ebCur={w:0,coins:{}};ebDone=[];
  const wEnd=Math.floor(now())+890,wS=wEnd-900;
  for(const s of syms){delete res[s];delete bookBy[s]}
  let posts=[];apost=async(p,b)=>{posts.push([p,b]);return p==="/account/order"?{ok:true,filled:true,fill_count:12,cost:5.0016,order_id:"e1"}:{ok:true,filled:true,fill_count:12,net:7.7}};
  acct.info=Object.assign({},acct.info||{},{ready:true,trading:true,env:"prod",build:HELPER_EXPECT});acct.bud={early:{"*":{bank:50,avail:50,open:0,w:0,l:0,net:0,peak:50}}};acct.sum={ok:true,balance:200};real.early=true;const svo=acct.orders;
  const put=(sym,ti,ya,na)=>{res[sym]={pCal:0.45,tick:wEnd-ti,tau:ti};bookBy[sym]={tk:windowTicker(sym,wEnd),ts:now(),ok:true,yes:ya,no:na}};
  put("BTC",880,40,62);put("ETH",880,30,72);put("SOL",880,52,50);      // BTC YES at 40c is nearest 40c
  ebWatch(wEnd-880,880,wS,wEnd);await new Promise(r=>setTimeout(r,20));
  out.pos=ebSt.pos&&{sym:ebSt.pos.sym,side:ebSt.pos.side,stake:ebSt.pos.stake,cost:Math.round(ebSt.pos.cost*10000)/10000};
  out.realbuy=posts.filter(p=>p[0]==="/account/order").map(p=>({src:p[1].src,side:p[1].side,price:p[1].price,max:p[1].max_price,slack:p[1].slack,budget:p[1].budget}));
  out.linked=!!ebSt.pos.rf;acct.orders=[{filled:true,src:"early",env:"prod",ticker:windowTicker("BTC",wEnd),side:"yes",w:wEnd}];      // the helper's order log now holds the real buy
  put("BTC",870,47,55);ebWatch(wEnd-870,870,wS,wEnd);out.held=!!ebSt.pos;      // bid 45c: +4% after fees, under the +50% target
  put("BTC",501,68,34);ebWatch(wEnd-501,501,wS,wEnd);await new Promise(r=>setTimeout(r,20));      // bid 66c: +54% after fees
  out.sold=ebSt.pos===null;out.hist=ebSt.hist[0]&&{res:ebSt.hist[0].res,pnl:ebSt.hist[0].pnl,sell:ebSt.hist[0].sell};
  out.realsell=posts.filter(p=>p[0]==="/account/sell").map(p=>({src:p[1].src,side:p[1].side,min:p[1].min_price}));
  put("ETH",700,40,62);ebWatch(wEnd-700,700,wS,wEnd);out.second=!!ebSt.pos;
  // a new window: nothing between 35 and 45c means no bet
  ebCur={w:0,coins:{}};const w2=wEnd+900;for(const s of syms)delete bookBy[s];
  const put2=(sym,ya,na)=>{res[sym]={pCal:0.5,tick:w2-880,tau:880};bookBy[sym]={tk:windowTicker(sym,w2),ts:now(),ok:true,yes:ya,no:na}};
  put2("BTC",20,82);put2("ETH",60,48);ebWatch(w2-880,880,w2-900,w2);out.no_bet_outside_band=!(ebSt.pos&&ebSt.pos.w===w2);renderEB();out.stats=$("ebStats").textContent;
  // a third window: the soft way out. A price dip alone never sells; the model under the Cut line (15%) must last 30 s
  ebCur={w:0,coins:{}};const w3=w2+900;for(const s of syms){delete bookBy[s];delete res[s]}
  const put3=(ti,p,ya,na)=>{res.BTC={pCal:p,tick:w3-ti,tau:ti};bookBy.BTC={tk:windowTicker("BTC",w3),ts:now(),ok:true,yes:ya,no:na}};
  put3(880,0.45,40,62);ebWatch(w3-880,880,w3-900,w3);out.cut_bought=!!(ebSt.pos&&ebSt.pos.w===w3);
  put3(860,0.45,12,90);ebWatch(w3-860,860,w3-900,w3);out.dip_held=!!ebSt.pos&&!ebSt.pos.low;      // bid 10c but the model still gives YES 45%
  put3(850,0.10,12,90);ebWatch(w3-850,850,w3-900,w3);out.cut_wait=!!ebSt.pos&&!!ebSt.pos.low;      // the model drops to 10%: the 30 s clock starts
  ebSt.pos.low-=31;put3(819,0.10,12,90);ebWatch(w3-819,819,w3-900,w3);await new Promise(r=>setTimeout(r,20));
  out.cut=ebSt.pos===null&&ebSt.hist[0]&&ebSt.hist[0].sell;out.cut_default=ebNew().cut;
  refreshBook=sv.rb;kalshiGet=sv.kg;apost=sv.ap;hBase=sv.hb;acctRefresh=sv.ar;ebSt=sv.eb;acct.bud=sv.bud;acct.info=sv.info;acct.sum=sv.sum;real.early=sv.re;saveToHelper=sv.sth;acct.orders=svo;ebCur={w:0,coins:{}};ebDone=[];for(const s of syms){delete res[s];delete bookBy[s]}renderEB();
  return out}"""
    eb = pg.evaluate(EB)
    ok(eb["defaults"] == [0.1, 1] and eb["pos"] == {"sym": "BTC", "side": "yes", "stake": 10, "cost": 0.4168} and eb["realbuy"] == [{"src": "early", "side": "yes", "price": 43, "max": 45, "slack": 3, "budget": 5}] and eb["linked"],
       "it buys the side priced nearest 40c with Bet %% of its bankroll (10%% to start, target +100%%); the real order pays up to 3c over the live ask, never over 45c, and the practice bet takes the real fill: %s %s" % (eb["pos"], eb["realbuy"]))
    ok(eb["held"] and eb["sold"] and eb["hist"] == {"res": "WIN", "pnl": 5.46, "sell": "Sold at 66\u00a2 with 08:21 left"} and eb["realsell"] == [{"src": "early", "side": "yes", "min": 56}],
       "it holds at +4%%, then cashes out the moment the bid after fees is +54%% over a +50%% target, and sells the real position too: %s" % eb["hist"])
    ok(eb["cut_default"] == 0.15 and eb["cut_bought"] and eb["dip_held"] and eb["cut_wait"] and str(eb["cut"]).startswith("Cut at 10"), "the way out on the losing side: a price dip alone holds, the model under 15 percent starts a 30 s clock, and it cuts after 30 s: %s" % {k: eb.get(k) for k in ("cut_default", "cut_bought", "dip_held", "cut_wait", "cut")})
    ok(not eb["second"] and eb["no_bet_outside_band"] and "Cashed out early1" in eb["stats"], "one bet per window, and none when no price is between 35 and 45c")
    # ---- 2026-12-01 fix: a bet waiting for Kalshi's result is no longer overwritten by the next window's bet, and stuck bets are repaired
    E3 = """async()=>{
  const out={},now=()=>Date.now()/1000,sv={rb:refreshBook,hb:hBase,eb:JSON.parse(JSON.stringify(ebSt)),re:real.early,sth:saveToHelper,kg:kalshiGet};
  refreshBook=()=>{};hBase="http://x";sim=false;real.early=false;saveToHelper=()=>{};ebSt=ebNew();ebSt.bank=200;ebSt.rep1=true;ebCur={w:0,coins:{}};ebDone=[];for(const s of syms){delete res[s];delete bookBy[s]}
  const w1=Math.floor(now())-20,w2=w1+900;
  ebSt.pos={w:w1,sym:"BTC",side:"yes",tk:windowTicker("BTC",w1),cost:0.4168,stake:20,ctr:20/0.4168,tau:885,p:0.45,f:0.1};
  ebSt.hist.unshift({w:w1,sym:"BTC",side:"UP",tau:885,mult:1/0.4168,stake:20,res:"OPEN",pnl:null});
  res.ETH={pCal:0.45,tick:w2-885,tau:885};bookBy.ETH={tk:windowTicker("ETH",w2),ts:now(),ok:true,yes:40,no:62};
  ebWatch(w2-885,885,w2-900,w2);await new Promise(r=>setTimeout(r,20));out.after_buy=[ebSt.pos&&ebSt.pos.sym,(ebSt.wait||[]).map(x=>x.sym).join(",")];
  ebDone=[{w:w1,coins:{},closedAt:now()-5,res:{BTC:"no"},left:["BTC"],done:false}];ebClose(now());
  const h=ebSt.hist.find(x=>x.w===w1);out.booked=[h.res,h.pnl,ebSt.bank,ebSt.l,(ebSt.wait||[]).length,ebSt.pos&&ebSt.pos.sym];
  // the repair: two stuck bets settled from Kalshi's results, bankroll replayed at 10%% of the running bankroll
  ebSt=ebNew();delete ebSt.rep1;ebSt.bank=999;ebSt.w=5;ebSt.l=0;const o=Math.floor(now())-4000;
  ebSt.hist=[{w:o+900,sym:"SOL",side:"DOWN",mult:1/0.4,stake:50,res:"OPEN",pnl:null},{w:o,sym:"ETH",side:"UP",mult:1/0.4,stake:20,res:"WIN",pnl:20,sell:"Sold at 80¢"}];
  const asked=[];kalshiGet=async p=>{asked.push(p);return {market:{result:"yes"}}};
  await ebRepair();out.rep=[asked.length,ebSt.hist.map(h=>[h.res,h.stake,h.pnl]),Math.round(ebSt.bank*100)/100,ebSt.w,ebSt.l,ebSt.rep1];
  refreshBook=sv.rb;hBase=sv.hb;ebSt=sv.eb;real.early=sv.re;saveToHelper=sv.sth;kalshiGet=sv.kg;ebCur={w:0,coins:{}};ebDone=[];for(const s of syms){delete res[s];delete bookBy[s]}renderEB();
  return out}"""
    e3 = pg.evaluate(E3)
    ok(e3["after_buy"] == ["ETH", "BTC"] and e3["booked"] == ["LOSS", -20, 180, 1, 0, "ETH"], "last window's bet waits for Kalshi's result and is booked (a loss here) even after the next window's bet: %s" % e3)
    ok(e3["rep"][0] == 1 and e3["rep"][1] == [["LOSS", 11, -11], ["WIN", 10, 10]] and e3["rep"][2] == 99 and e3["rep"][3:] == [1, 1, True], "the repair settles stuck bets from Kalshi's results and replays the bankroll from the start: %s" % e3["rep"])
    E2 = """async()=>{
  const out={},now=()=>Date.now()/1000,sv={rb:refreshBook,ap:apost,hb:hBase,ar:acctRefresh,eb:JSON.parse(JSON.stringify(ebSt)),bud:acct.bud,info:acct.info,sum:acct.sum,re:real.early,sth:saveToHelper,ord:acct.orders};
  refreshBook=()=>{};hBase="http://x";sim=false;acctRefresh=async()=>{};saveToHelper=()=>{};ebSt=ebNew();ebSt.bank=100;ebCur={w:0,coins:{}};ebDone=[];ebNS={w:0,s:new Set()};
  acct.info=Object.assign({},acct.info||{},{ready:true,trading:true,env:"prod",build:HELPER_EXPECT});acct.bud={early:{"*":{bank:50,avail:50,open:0,w:0,l:0,net:0,peak:50}}};acct.sum={ok:true,balance:200};real.early=true;acct.orders=[];
  const w=Math.floor(now())+890;for(const s of syms){delete res[s];delete bookBy[s]}
  const put=(sym,ti,ya,na)=>{res[sym]={pCal:0.45,tick:w-ti,tau:ti};bookBy[sym]={tk:windowTicker(sym,w),ts:now(),ok:true,yes:ya,no:na}};
  let posts=[],answers=[];apost=async(p,b)=>{posts.push([p,b]);return answers.length?answers.shift():{ok:true,filled:true,fill_count:10,cost:4.17}};
  // 1) nothing for sale on BTC: BTC is dropped (practice too) and the bot picks ETH right away
  put("BTC",880,40,62);put("ETH",880,42,60);answers=[{ok:true,filled:false}];
  ebWatch(w-880,880,w-900,w);await new Promise(r=>setTimeout(r,30));out.ns=[ebSt.pos,ebSt.hist.length,ebNS.s.has("BTC")];
  ebWatch(w-879,879,w-900,w);await new Promise(r=>setTimeout(r,30));
  out.next=[ebSt.pos&&ebSt.pos.sym,posts.map(p=>p[1].sym).join(","),!!(ebSt.pos&&ebSt.pos.rf)];
  // 2) a new window: the price moved, so it looks again a second later, then fills
  const w2=w+900;ebCur={w:0,coins:{}};for(const s of syms){delete res[s];delete bookBy[s]}posts=[];
  const put2=(sym,ti,ya,na)=>{res[sym]={pCal:0.45,tick:w2-ti,tau:ti};bookBy[sym]={tk:windowTicker(sym,w2),ts:now(),ok:true,yes:ya,no:na}};
  put2("BTC",880,40,62);answers=[{ok:false,error:"Kalshi's price is now 47c, above the 45c limit"}];
  ebWatch(w2-880,880,w2-900,w2);await new Promise(r=>setTimeout(r,30));out.wait=[posts.length,!!ebSt.pos,!!(ebSt.pos&&ebSt.pos.rf)];
  bookBy.BTC.ts=now();await new Promise(r=>setTimeout(r,RETRY_MS+300));out.retried=[posts.length,!!(ebSt.pos&&ebSt.pos.rf)];
  // 3) a refused order (insufficient balance) drops the practice bet too
  const w3=w2+900;ebCur={w:0,coins:{}};for(const s of syms){delete res[s];delete bookBy[s]}posts=[];
  res.SOL={pCal:0.45,tick:w3-880,tau:880};bookBy.SOL={tk:windowTicker("SOL",w3),ts:now(),ok:true,yes:40,no:62};answers=[{ok:false,error:"insufficient balance"}];
  ebWatch(w3-880,880,w3-900,w3);await new Promise(r=>setTimeout(r,30));out.refused=[ebSt.pos,ebSt.hist.filter(h=>h.w===w3).length];
  // 4) real betting off: the practice bet keeps its own price and nothing is sent
  real.early=false;const w4=w3+900;ebCur={w:0,coins:{}};for(const s of syms){delete res[s];delete bookBy[s]}posts=[];
  res.SOL={pCal:0.45,tick:w4-880,tau:880};bookBy.SOL={tk:windowTicker("SOL",w4),ts:now(),ok:true,yes:40,no:62};
  ebWatch(w4-880,880,w4-900,w4);await new Promise(r=>setTimeout(r,30));out.off=[!!ebSt.pos,posts.length];real.early=true;
  // 5) a sale that doesn't fill is tried again, and the request survives a reload (it is saved with the bot and read from the helper's order log)
  posts=[];answers=[{ok:true,filled:false},{ok:true,filled:true,fill_count:10,net:6}];
  acct.orders=[{filled:true,src:"early",env:"prod",ticker:windowTicker("SOL",w4),side:"yes",w:w4}];ebSt.sellReq={w:w4,tk:windowTicker("SOL",w4),side:"yes",sym:"SOL",cv:null,tries:0,last:0};
  bookBy.SOL={tk:windowTicker("SOL",w4),ts:now(),ok:true,yes:70,no:32};
  const saved=JSON.parse(JSON.stringify(ebSt));ebSt=saved;      // as if the page had been reloaded
  await ebSellWatch();out.sale1=[posts.length,!!ebSt.sellReq];ebSt.sellReq.last-=3;await ebSellWatch();out.sale2=[posts.length,ebSt.sellReq,posts.map(p=>p[1].min_price).join(",")];
  refreshBook=sv.rb;apost=sv.ap;hBase=sv.hb;acctRefresh=sv.ar;ebSt=sv.eb;acct.bud=sv.bud;acct.info=sv.info;acct.sum=sv.sum;real.early=sv.re;saveToHelper=sv.sth;acct.orders=sv.ord;ebCur={w:0,coins:{}};ebDone=[];ebNS={w:0,s:new Set()};for(const s of syms){delete res[s];delete bookBy[s]}renderEB();
  return out}"""
    e2 = pg.evaluate(E2)
    ok(e2["ns"] == [None, 0, True] and e2["next"] == ["ETH", "BTC,ETH", True], "nothing for sale on a coin: it and its practice bet are dropped, and the bot buys another coin right away: %s" % e2)
    ok(e2["wait"] == [1, True, False] and e2["retried"] == [2, True], "a price that moved is tried again a second later, and the practice bet takes the fill when it comes: %s" % e2)
    ok(e2["refused"] == [None, 0] and e2["off"] == [True, 0], "a refused real bet drops its practice bet; with real betting off the practice bet keeps its own price: %s" % e2)
    ok(e2["sale1"] == [1, True] and e2["sale2"][0] == 2 and e2["sale2"][1] is None and e2["sale2"][2] == "58,58", "a real sale that doesn't fill is tried again, from the saved request and the helper's order log (so a reload doesn't lose it): %s" % e2)
    eh = pg.evaluate("""()=>{const sv=ebSt.hist;ebSt.hist=[{w:1795653000,sym:"ETH",side:"DOWN",tau:840,mult:1/0.3,stake:5,pnl:2.5,res:"WIN",p:0.4,sell:"Sold at 46\u00a2 with 9:30 left"}];
      openAutoHistory("early");const t=$("avTitle").textContent,row=[...document.querySelectorAll("#avTbl tr")][1];const cells=row?[...row.cells].map(c=>c.textContent):[];
      $("avw").style.display="none";ebSt.hist=sv;return {t,cells}}""")
    ok(eh["t"] == "Early bot practice bet history" and eh["cells"][1:4] == ["ETH", "DOWN", "14:00"] and eh["cells"][7] == "Sold early: profit" and eh["cells"][8].startswith("Sold at 46"),
       "the practice history opens in the same table as Auto's, with the cash-out shown: %s" % eh["cells"])
    # ---- Early bot entry-filter test: practice-only shadow bets, one per filter per window, scored three ways at settlement
    FT = """async()=>{
  const out={},now=()=>Date.now()/1000,sv={rb:refreshBook,hb:hBase,eb:JSON.parse(JSON.stringify(ebSt)),re:real.early,sth:saveToHelper,ap:apost};
  refreshBook=()=>{};hBase="http://x";sim=false;real.early=false;saveToHelper=()=>{};apost=async()=>({ok:false});
  ebSt=ebNew();ebSt.bank=100;ebCur={w:0,coins:{}};ebDone=[];for(const s of syms){delete res[s];delete bookBy[s];delete ebBids[s]}
  const w=Math.floor(now())+890,put=(sym,ti,p,ya,na)=>{res[sym]={pCal:p,tick:w-ti,tau:ti};bookBy[sym]={tk:windowTicker(sym,w),ts:now(),ok:true,yes:ya,no:na}};
  put("BTC",880,0.45,40,62);      // nearest 40c: BTC YES
  put("ETH",880,0.60,30,72);ebBids.ETH=[[now()-60,0.20,0.78]];      // model 60% vs 31c cost, bid 28c up from 20c a minute ago
  put("SOL",880,0.40,80,22);      // market 80c vs model 40%: fade
  ebWatch(w-880,880,w-900,w);const ft=ebSt.ft;
  out.picks=ft.open.map(b=>b.f+":"+b.sym+":"+b.side).sort().join(",");out.bank_untouched=ebSt.bank===100;
  put("BTC",870,0.45,92,10);ebWatch(w-870,870,w-900,w);out.tg=(ft.open.find(b=>b.f==="base")||{}).tg;      // bid 90c: +100% reached
  ebWatch(w-860,860,w-900,w);out.once=ft.open.filter(b=>b.f==="base").length;
  ebFiltSettle({w,res:{BTC:"yes",ETH:"no",SOL:"yes"}});
  const st=ft.st;out.st=Object.fromEntries(Object.keys(st).map(k=>[k,[st[k].n,st[k].w,Math.round(st[k].h*1000)/1000,Math.round(st[k].t*1000)/1000]]));out.open_left=ft.open.length;
  renderEBFilt();out.rows=$("ebFiltTbl").querySelectorAll("tr").length;out.row1=$("ebFiltTbl").querySelectorAll("tr")[1].textContent;
  Object.assign(ebSt,{bank:ebSt.start,peak:ebSt.start,w:0,l:0,net:0,pos:null});out.kept_after_reset=!!(ebSt.ft&&ebSt.ft.st.base);
  refreshBook=sv.rb;hBase=sv.hb;ebSt=sv.eb;real.early=sv.re;saveToHelper=sv.sth;apost=sv.ap;ebCur={w:0,coins:{}};ebDone=[];for(const s of syms){delete res[s];delete bookBy[s];delete ebBids[s]}renderEB();
  return out}"""
    TT = """async()=>{
  const out={},now=()=>Date.now()/1000,sv={rb:refreshBook,hb:hBase,eb:JSON.parse(JSON.stringify(ebSt)),re:real.early,sth:saveToHelper,ap:apost};
  refreshBook=()=>{};hBase="http://x";sim=false;real.early=false;saveToHelper=()=>{};apost=async()=>({ok:false});
  ebSt=ebNew();ebSt.bank=100;ebCur={w:0,coins:{}};ebDone=[];for(const s of syms){delete res[s];delete bookBy[s];delete ebBids[s]}
  const w=Math.floor(now())+890,put=(ti,p,ya,na)=>{res.BTC={pCal:p,tick:w-ti,tau:ti};bookBy.BTC={tk:windowTicker("BTC",w),ts:now(),ok:true,yes:ya,no:na}};
  put(880,0.45,40,62);ebWatch(w-880,880,w-900,w);out.open=ebSt.tt.open.length;
  put(870,0.45,62,40);ebWatch(w-870,870,w-900,w);out.r=JSON.stringify(ebSt.tt.open[0].r);      // bid 60c: +39.9% after the fee, so +25% is reached
  ebTtSettle({w,res:{BTC:"no"}});renderEBTgt();out.rows=[...$("ebTgtTbl").querySelectorAll("tr")].map(r=>r.textContent);out.left=ebSt.tt.open.length;
  refreshBook=sv.rb;hBase=sv.hb;ebSt=sv.eb;real.early=sv.re;saveToHelper=sv.sth;apost=sv.ap;ebCur={w:0,coins:{}};ebDone=[];for(const s of syms){delete res[s];delete bookBy[s];delete ebBids[s]}renderEB();
  return out}"""
    tt = pg.evaluate(TT)
    ok(tt["open"] == 1 and tt["r"] == '{"0.25":0.3992}' and tt["left"] == 0 and tt["rows"][1].startswith("+25%1100%+39.9%+$3.99") and tt["rows"][4].startswith("+100% (current setting)10%-100.0%-$10.00") and tt["rows"][5].startswith("Hold to the end1–-100.0%"),
       "the practice Early bot scores every bet at +25/50/75/100%% and held to the end, on the same bets: %s" % tt)
    ft = pg.evaluate(FT)
    ok(ft["picks"] == "base:BTC:yes,e12r:ETH:yes,e15r:ETH:yes,fade20:SOL:yes" and ft["bank_untouched"] and ft["once"] == 1,
       "each filter makes its own practice-only shadow bet (the 90 s filter waits for 90 s of prices), one per window, without touching the bankroll: %s" % ft)
    ok(ft["tg"] and ft["tg"] > 1 and ft["st"]["base"][:2] == [1, 1] and ft["st"]["base"][2] == 1.399 and ft["st"]["e12r"][:3] == [1, 0, -1.0] and ft["st"]["fade20"][:2] == [1, 1] and ft["open_left"] == 0,
       "at settlement each filter's bet is booked held to the end, with the cut and with the +100%% cash-out: %s" % ft["st"])
    ok(ft["rows"] == 6 and ft["row1"].startswith("Nearest 40") and "+139.9%" in ft["row1"] and "1 / 1" in ft["row1"] and ft["kept_after_reset"],
       "the Entry filter test table shows every filter, and Reset bankroll keeps it: %s" % ft["row1"])
    f8 = pg.evaluate("""()=>[CASH_RULES.g35t[1](0.80,0.45,100,0.47,{}),CASH_RULES.g35t[1](0.80,0.45,130,0.47,{}),CASH_RULES.mf40[1](0.5,0.38,50,0.40,{}),CASH_RULES.mf40[1](0.5,0.38,70,0.40,{}),CASH_RULES.mf30[1](0.5,0.38,50,0.40,{}),CASH_RULES.g35h3[1](0.8,0.4,100,0.42,{g:3}),CASH_RULES.g35h3[1](0.8,0.4,100,0.42,{g:2}),SELL_LAB.m10,CASH_RULES.jh[1](0.8,0.39,50,0.41,{}),CASH_RULES.jh[1](0.8,0.39,70,0.41,{}),CASH_RULES.qh[1](0.5,0.44,50,0.46,{},0.9),CASH_RULES.qh[1](0.5,0.46,50,0.48,{},0.9),[CASH_RULES.f85[3],CASH_RULES.jh[3],CASH_RULES.qh[3],CASH_RULES.g35t[3]||0]]""")
    ok(f8 == [True, False, True, False, False, True, False, "Market +10 pts", True, False, True, False, [1, 1, 1, 0]], "the sell rules fire exactly as tested in the replay (the three hidden ones collect data only), and old rule names still label past sales: %s" % f8)
    ui = pg.evaluate("""()=>({size:$("ebTgt").type,cut:$("ebCut").type,card:!!$("ebCard"),btn:$("ebOnBtn").textContent,alloc:!!$("ebRealStart"),cap:!!$("ebCap"),hist:!!$("ebRealHist"),fake:$("ebFakeD").querySelector("summary").childNodes[0].textContent.trim(),start:!!$("ebStart"),reset:!!$("ebReset")})""")
    ok(ui.pop("size") == "number" and ui.pop("cut") == "number" and ui == {"card": True, "btn": "Start real betting", "alloc": True, "cap": True, "hist": True, "fake": "Practice version", "start": True, "reset": True}, "the Early bot card has Auto's layout: Start real betting, Allocated $, Bet percent, Cash out target, real history, and a Practice version dropdown: %s" % ui)
    # ---- live Kalshi prices for every coin twice a second, from one order-book request through the helper
    BK = """async()=>{const sv={ag:aget,hb:hBase,q:Object.assign({},quoteBy),b:Object.assign({},bookBy)},out={};
  hBase="http://x";sim=false;kalshiSlowUntil=0;booksOffUntil=0;booksBusy=false;
  const now=Date.now()/1000,end=(Math.floor(now/WINDOW)+1)*WINDOW,tk=windowTicker("BTC",end);
  quoteBy.BTC={sym:"BTC",tk,close:end,ts:now-20,yes_bid:0.40,yes_ask:0.42,no_bid:0.58,no_ask:0.60,last:0.41};
  let asked=null;aget=async p=>{asked=p;const books={};for(const s of syms)books[windowTicker(s,end)]={ok:true,yes_ask:55,no_ask:47,yes_qty:10,no_qty:20,yes_lv:[[55,10]],no_lv:[[47,20]]};books[tk]={ok:true,yes_ask:55,no_ask:47,yes_qty:10,no_qty:20,yes_lv:[[55,10]],no_lv:[[47,20]]};return {ok:true,books}};
  booksLoop();await new Promise(r=>setTimeout(r,60));
  out.n_tickers=asked?decodeURIComponent(asked.split("tickers=")[1]).split(",").length:0;
  out.book=bookBy.BTC&&{tk:bookBy.BTC.tk===tk,yes:bookBy.BTC.yes,no:bookBy.BTC.no};
  out.quote={yes_ask:quoteBy.BTC.yes_ask,yes_bid:quoteBy.BTC.yes_bid,no_ask:quoteBy.BTC.no_ask,no_bid:quoteBy.BTC.no_bid,src:quoteBy.BTC.src,fresh:Date.now()/1000-quoteBy.BTC.ts<1,last:quoteBy.BTC.last};
  out.live=booksLive();
  aget=async()=>{throw new Error("HTTP 404")};booksOffUntil=0;booksBusy=false;await new Promise(r=>setTimeout(r,600));out.off=Math.round(booksOffUntil-Date.now()/1000);
  aget=sv.ag;hBase=sv.hb;for(const k in quoteBy)delete quoteBy[k];Object.assign(quoteBy,sv.q);for(const k in bookBy)delete bookBy[k];Object.assign(bookBy,sv.b);booksOkUntil=0;
  return out}"""
    bk = pg.evaluate(BK)
    ok(bk["n_tickers"] == 9 and bk["book"] == {"tk": True, "yes": 55, "no": 47} and bk["quote"] == {"yes_ask": 0.55, "yes_bid": 0.53, "no_ask": 0.47, "no_bid": 0.45, "src": "book", "fresh": True, "last": 0.41} and bk["live"],
       "one request prices all 9 coins; the order book's live prices replace the lagging listed ones: %s" % bk["quote"])
    ok(bk["off"] >= 295, "an older helper without the batch read (404) falls back to the listed price for 5 minutes")
    # ---- a new best pick notification replaces the old one
    pk = pg.evaluate("""()=>{const mk=T=>({w:77,T,tau:T,min:0.9,top:null,more:[],closest:null});const cnt=()=>[...document.querySelectorAll('#sig .sigrow.pick')].filter(e=>!e.classList.contains('leaving')).map(e=>e.innerText);
      const base=Object.assign({},lastS),o={};render(Object.assign({},base,{picks:[mk(300)]}));o.a=cnt();render(Object.assign({},base,{picks:[mk(300),mk(180)]}));o.b=cnt();render(Object.assign({},base,{picks:[mk(300),mk(180),mk(60)]}));o.c=cnt();return o}""")
    ok(len(pk["a"]) == 1 and len(pk["b"]) == 1 and len(pk["c"]) == 1 and "03:00" in pk["b"][0] and "01:00" in pk["c"][0], "a new best pick notification replaces the old one (1, 1, 1 on screen, always the newest): %s" % [len(pk["a"]), len(pk["b"]), len(pk["c"])])
    # closing the newest pick (X, or Switch to, which does the same dismissal) must not bring the older one back; a newer pick still shows
    pc = pg.evaluate("""()=>{const mk=T=>({w:77,T,tau:T,min:0.9,top:null,more:[],closest:null});const cnt=()=>[...document.querySelectorAll('#sig .sigrow.pick')].filter(e=>!e.classList.contains('leaving')).length;
      const base=Object.assign({},lastS),o={};dismissed.clear();render(Object.assign({},base,{picks:[mk(300),mk(180)]}));o.before=cnt();
      dismissed.add("pick|77|180");render(Object.assign({},base,{picks:[mk(300),mk(180)]}));o.after_close=cnt();render(Object.assign({},base,{picks:[mk(300),mk(180)]}));o.again=cnt();
      render(Object.assign({},base,{picks:[mk(300),mk(180),mk(60)]}));o.newer=cnt();dismissed.clear();return o}""")
    ok(pc == {"before": 1, "after_close": 0, "again": 0, "newer": 1}, "closing the newest best pick does not bring the older one back, and a newer pick still appears: %s" % pc)
    ok(not errs, "no script errors during the checks: %s" % errs[:1])
    b.close()

print("\n%d failed" % len(FAILS) if FAILS else "\nall passed")
sys.exit(1 if FAILS else 0)
