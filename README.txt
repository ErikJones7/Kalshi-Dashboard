KALSHI DASHBOARD
================
Tracks Kalshi's 15-minute crypto markets (BTC, ETH, SOL, XRP, DOGE, BNB, HYPE, NEAR, ZEC), predicts where each coin ends the
window, and runs Auto mode: fake-money bets always, real-money bets on your Kalshi account when you switch them on.
Statistical estimates, not financial advice.


SETUP AND UPDATES
-----------------
First time (Windows)
  1. Put this folder somewhere permanent.
  2. Double-click "Add Desktop Shortcuts.vbs" once.
  3. Open "Kalshi Dashboard" from your Desktop. It opens in its own window; closing that window closes everything.
  Python 3 must be installed (python.org, tick "Add Python to PATH"). No extra packages are needed.
  Mac / Linux: double-click "Kalshi Dashboard.command".

Updates
  Menu > Updates > "Check for updates" downloads a newer version from the update address and installs it. Your data folder,
  keys folder and settings are never touched. The files being replaced are copied to backup\ first (the newest two copies
  are kept). When the helper's own file changes it restarts itself and the page reloads to match. If the page says the helper
  is out of date, close and reopen the app.

Files
  kalshi_dashboard_v4.html   the dashboard page
  kalshi_helper.py           the helper: talks to Kalshi, places and sells real orders, saves your data
  settings.json              your settings (Key ID, betting on/off, allocations); created by the helper
  keys\                      your Kalshi private key file. Never share this folder or a copy of this folder.
  data\                      everything the app records (see SAVED DATA below)
  backup\                    the files replaced by the last two updates
  app_profile\               the app window's browser profile
  build_exe.bat              optional: builds a single KalshiDashboard.exe


KALSHI ACCOUNT (optional)
-------------------------
Menu > Kalshi account walks you through it: create an API key on kalshi.com (Profile > API Keys), put the private key file
in the keys folder (button in the panel) and paste the Key ID. The private key never leaves this computer and is never sent
to the page. A Demo account option lets you try everything with Kalshi's fake money first. If a key is ever exposed, delete
it on Kalshi's API Keys page.

Real betting is off until you allow it in the Kalshi account panel and then press "Start real betting" on the Auto card.
Both are remembered across restarts and updates; "Stop all real betting" turns everything off at once and nothing restarts
by itself after that. The panel shows your cash, what is allocated, what is currently bet, real wins and losses, the order
list, and an "Activity log" of everything the real-money side did.


AUTO MODE
---------
How a bet is chosen
  - Every second the model gives each coin a probability of finishing the window above Kalshi's target. It simulates price
    paths to the end of the window and averages each path's last 60 seconds, the way Kalshi settles (inside the last minute
    the seconds already gone are real prices). The result is corrected against what has really happened (calibration).
  - Auto bets only against Kalshi's own target for the window, only with 4 minutes or less left, and only when the signal
    has been steady. It pulls the model's number toward how often similar situations really won and subtracts one standard
    error (the "safe estimate").
  - The price is Kalshi's live order book (what an order would really match against), read through the helper, never the
    listed price on the market page, which can lag by 10-25 seconds. If the book can't be read or nothing is for sale, no bet.
  - It bets when the safe estimate beats the price plus Kalshi's fee by enough. Stakes are a fraction of the bankroll (Kelly
    sizing), capped by "Max bet %", and smaller while the bankroll is below its peak.
  - At most two coins per window, and the second must point the opposite way (one UP, one DOWN). The two share 1.3 times the
    one-bet size.

Real money
  - Type an amount in "Allocated $" and press Set. That money is Auto's real bankroll: it moves with its wins and losses, and
    the rest of your Kalshi cash is never touched. Type a smaller number to send money back to your cash, 0 to take it all
    back. It can't go below what is in an unsettled bet.
  - A real bet is placed when the fake-money Auto bets, sized from the real bankroll. Its price limit is the estimated chance
    minus 1 cent, plus "Pay up to N cents extra" (default 1). Orders are immediate-or-cancel: they buy what is for sale at that limit, up to the size, and cancel the rest, so a thin
    book gives a smaller bet instead of none. Hand-placed orders stay fill-or-kill. Fractions of a contract can be bought.
    A bet refused only on price is tried again every second while the signal holds, until about 15 seconds are left.
  - Real stake by shrunk edge (2026-11-30): "Real stake: +6 shrunk edge x 2.5, others x 0.5". Auto's chance is shrunk
    (0.78 x logit - 0.08, so 95% counts as about 90%); a real bet whose shrunk chance beats the price plus Kalshi's fee by 6+
    points gets 2.5x its normal stake and its order may only fill at a price that keeps the 6 points; every other real bet
    gets 0.5x. Max bet still caps every stake. On 317 real fills: -$48.66 became +$31.08, better in both halves, worst dip
    $184 vs $99, range -$138 to +$285 (still crosses zero). Practice Auto keeps normal stakes, for comparison. 1 and 1 = off.
  - Stake-split test (practice Auto card, 2026-11-30): for every settled practice bet it books what each split would have made
    (normal, 2x/1x, 2x/0.75x, 2x/0.5x, 2.5x/0.75x, 2.5x/0.5x, 3x/0.5x): profit, staked, return, gain vs normal, worst
    dip, for bets that followed a real fill; the split real Auto uses is marked. Started from scratch 2026-11-30 (no first /
    second half columns); Reset bankroll keeps it.
  - If nothing was for sale (the order filled nothing, or Kalshi had no contracts at the price), Auto stops on that coin for the
    rest of the window, drops its fake twin, and looks for another coin straight away. Every usual check still applies to the new
    pick. It doesn't do this with under 25 seconds left, or when the window's other bet went through.
  - If Kalshi refuses a bet for "insufficient balance", real bets are capped below that size and a red warning appears on the
    Auto card until a bet that big goes through ("Clear this limit" clears it by hand).
  - Contracts you buy yourself in the same market are not counted toward Auto's bankroll or results.
  - Daily and weekly goals: Auto aims for at least +2% a day and +15% a week (Monday to Sunday); both can be changed in the
    real bet history. They never stop betting. After day 5, if the week is behind the straight-line pace, bets are 1.5 times
    normal size until it is back on pace ("Catch-up bet size", 1 turns it off). Bigger bets can lose more.

Test card (Auto)
  - The Auto practice version was removed on 2026-11-30: no practice bankroll, bets, history or alerts are shown. Its place is
    the Test card, whose tables are shadow tests counted only on bets that followed a real fill. (A hidden shadow copy of each
    real bet still records what each rule would have done; it never bets and never shows a bankroll.)
  - Fake bets settle on Kalshi's own result for the market. If Kalshi has no result after 15 minutes, the app's own estimate is
    used and the bet is marked.
  - Market-blend test (table on the fake Auto card, shadow only, nothing is skipped): the model is overconfident exactly when Auto
    bets, because Auto only buys when Kalshi's price is well below the model, and there the market is usually closer to right. Each
    fake bet records the market's chance (the ask for its side), a blended chance (0.65 x market + 0.35 x model) and that minus the
    price paid with the fee. At settlement the table shows what "only bet when the blend beats the price by 0/2/4 points" would have
    kept and dropped, with hit rates and returns, for all fake bets and for those that followed a real fill.
  - Sizing test (table on the fake Auto card, shadow only, no stake changes): the biggest stakes go on 95-99c bets, which win about as
    often as their price needs, because the sizing rule is fed the model's too-confident chance. Each fake bet also records the stake
    the same quarter-Kelly rule gives when fed 0.65 x Kalshi's price + 0.35 x the model's safe estimate. The table compares profit
    with the current stakes and with those corrected stakes, for all fake bets and those that followed a real fill, and by half.
  - The tables and what Auto has learned are kept across updates.


EARLY BOT
---------
  - A second bot with its own card, laid out like Auto: real money (its own Allocated $, Start real betting, Max bet %, real bet
    history) and a Practice version dropdown (Start $, bet history, Reset bankroll) that always runs. Real is off until you start it.
  - How it bets (your rules, 2026-11-30): in the first 5 minutes of a window it buys the coin and side whose live price is nearest 40c
    (35-45c), one bet per window, using Bet % of its bankroll (10% to start). It then waits and cashes out the first second the bid,
    after Kalshi's selling fee, is the Cash out target above what it paid (+100% to start).
  - The way out on the losing side (2026-11-30) is not a price stop: it cuts the bet only when the model gives the bet's side under
    the Cut line (15% to start, 0 = off) for 30 seconds in a row. A price dip alone never sells. Otherwise it holds to the end.
  - Tested on your price log (534 bets, prices shifted 25 s to match the order book), return per $ without / with the 15% cut:
    +50% target -7.3% / -5.2%, +100% target -5.9% / -4.4%, hold to the end -4.0% / -2.4%. Of the bets the cut sold, about 1 in 13
    would have won. Days swing about +/-20%, so all of these are within the noise. Treat it as an experiment.
  - Real orders (2026-11-30) go through the same order path and fixes as Auto: one at a time in Auto's queue; priced from the live
    order book, and the helper re-prices from Kalshi's live ask at send time, paying up to 3c over it but never above 45c; capped
    by the cash really in the account; a price that moved is tried again every second until 10:00 left; if nothing is for sale
    the coin is dropped and another is picked right away. The practice bet takes the real fill's price and stake share, or is
    dropped when the real bet didn't happen (it keeps its own price only while real betting is off or the account isn't ready).
    Real sales are read from the helper's order log, so a reload doesn't lose them, and an unfilled sale is tried again every
    2 seconds until the window closes.
  - Cash-out target test (practice dropdown, 2026-11-30): every practice Early bot bet is also scored as if it had cashed out
    at +25 / +50 / +75 / +100% the first second the live bid after the selling fee reached it, or held to the end (no cut),
    so the targets are compared on the same bets: reached, return per $, profit on its stakes, days up. Reset keeps it.
  - Entry filter test (practice dropdown, 2026-11-30): five entry rules each place their own $1 practice-only bet per window and
    are scored held to the end, with the 15% cut, and with a +100% cash-out, plus how many days each made money. Nearest 40c (the
    current rule); model beats the price by 12+ or 15+ pts with the price rising over 60 s; 12+ pts rising over 90 s; market above
    the model by 20+ pts. None of these beat its price on the past log on days it wasn't picked on, so a filter counts as real only
    after about 150 bets and money made on most days. Reset bankroll does not clear it.
  - It keeps a learned value table from v1 (not used for decisions now) and keeps adding every coin's live price paths to it.
  - From now on it reads Kalshi's live order book for every coin every 15 s across the whole window, and when Kalshi settles a window
    it adds every coin's path to what it has learned. Its real bets and sales go through the helper as the "Early bot" mode, with
    their own bankroll; its cash-outs don't depend on Auto's Early selling switch. It pauses during a practice run and needs the
    helper running.


EARLY SELLING (real Auto bets)
------------------------------
  - Off until you press "Early selling" on the real Auto card. Rules are turned on or off by clicking their row in the Test card's
    sell-rule table (2026-11-30: the tick boxes were removed). If more than one is on, the first to fire sells. The rules are the
    top 5 from the replay on 255 real positions (live order-book bids, each sale filled 6 s later), plus Flip 85%:
      Bid 35+ below the model, under 2 min left       +$94 vs never selling (7 winners sold, 24 of 38 losers saved)  ON
      Bid 35+ below the model for 3 s, under 2 min    +$77
      Bid 35+ below the model, any time               +$75
      Market flip: bid 40c or less, under 1 min       +$71 (34 losers saved)
      Market flip: bid 30c or less, under 1 min       +$71
      Flip 85%+ (the model gives the other side 85%+)  +$26 (0 winners sold)  ON (his rule until now)
    "Bid 35+ below the model" = what a contract nets at the live bid, after the fee, is 35+ points under the model's win chance.
    About 75 versions were tried on the same positions, so the replay numbers are somewhat flattered; the table counts new bets.
  - Sales are judged from the live order book, once a second. Nothing is sold in the last 10 seconds, when the book price is
    over 3 seconds old, or when a contract would net under 5 cents. The order is reduce-only (it can only close what Auto's bet
    holds) and immediate-or-cancel, with a safety floor 10 cents under the bid. A sale that doesn't fill is tried again every
    2 seconds, up to 4 times. A sale whose answer is unclear (a timeout) is never repeated; check Kalshi's own order history.
  - The helper enforces this too: no sale while Early selling is off, it switches off with real betting, and it only sells
    contracts one of this app's own Auto bets bought.
  - Money: a fully sold bet is settled at once by the cash it brought back (a win if more than it cost). A part-sold bet keeps
    the rest until the market settles. The bet history shows "Sold early: profit/loss · would have won/lost if held".
  - The real bet history has an "Early selling, real bets" table: for each rule ticked now, only the sales Auto really made, after
    fees: bets sold, losers saved and winners sold (judged on Kalshi's result), money per bet, the average price sold at, net
    against holding, and how many markets haven't settled yet.
  - The Test card's sell-rule table counts, for every settled real-fill bet since 2026-11-30, what each rule would have done:
    would have sold, losers saved, losers not sold, winners sold early, and the money change vs holding. It never sells.


ON SCREEN
---------
  - Kalshi live multipliers card: always shown. It shows the listed price's age when it is 6-20 s old, and "waiting for
    Kalshi's price" when there is none for this window.
  - Signal: a notification for the selected coin only when its signal fires (confidence reaches the threshold), showing the time left
    and confidence at that moment and Kalshi's current multiplier. It stays until you close it or the window ends, and doesn't come and
    go with the live confidence.
  - Best pick: a notification at your chosen times left. A new one replaces the old one, and closing it (X or "Switch to")
    never brings an older one back. The Best pick record card keeps every pick.
  - Real bet history (one per card): only bets that went through, with the end time of the window each was bought in (12-hour clock), UP/DOWN,
    time left when bought, contracts, price paid, multiplier, result, a Selling column (sold, tried and why, or a dash), cost,
    payout and net. The fake Auto bet history uses the same columns (its price paid includes the fee; fake bets never sell),
    and its CSV download has them too. Every attempt is still in data\live_orders.jsonl.
  - While real Auto betting is on, the Auto popup and sound come from the real bet once it is bought.
  - Kalshi prices: with the helper running, the page reads every coin's live order book twice a second, all window long, in ONE request
    (Kalshi's batch order-book read), and those prices replace Kalshi's listed price everywhere: the multipliers card, Auto, the Early
    bot, selling and the price log. The listed price lags the order book by about 25 s, so price-log rows from 11-30 15:xx on are the
    live order book; older rows are the listed price. The listed market is still read every 5 s per coin for its target and status.
    Without the helper (or if the batch read fails) it falls back to the listed price, twice a second in the last 4 minutes.
  - Prices: Coinbase whenever it has had a price in the last 15 seconds; Kraken, OKX or Hyperliquid only while it hasn't.
    Each coin is corrected by its own small, learned gap to Kalshi's reference index (CF Benchmarks). The graph's green dotted
    line is the 60-second average Kalshi settles on.
  - Menu > Kalshi account also has "Check CF Benchmarks access" (read-only) and "Correct prices with Kalshi's index (live)",
    which is off by default.
  - If something in the page fails it is caught and the page keeps running; a "problems caught" note appears next to the build
    number (click it to copy the details).


SAVED DATA (data\ folder)
-------------------------
  live_orders.jsonl          every real order attempt, filled or not, with Kalshi's reason and timing (ms per step)
  live_sells.jsonl           every early sale or try to sell
  exit_log.jsonl             one line per Auto position (real and fake): every second from buy to close (model chance, live
                             order-book bids, listed quote, coin price, volatility, model range and uncertainty), a snapshot
                             at every sale or rule firing, the highest bid after it, and Kalshi's result and settlement value.
                             It changes no decision; it exists to test better sell rules on the prices the bot really saw.
  skip_log.jsonl             one line per window: every 2 s while Auto is looking (4:00 to 0:25 left), each coin the model gives
                             70%+ (confidence, whether its band is trusted, steadiness, live order-book price, learned estimate,
                             cost, edge, and the first check that stopped a bet), Auto's notes and bets, and Kalshi's result per coin.
                             Saved only, never shown; it exists to test which checks can be loosened so fewer windows are skipped.
  sim_trades.jsonl / .csv    fake bets (Auto, and the old Timed bets), with each cash-out rule's firing ("co")
  sim_state.json             fake bankrolls and what Auto has learned
  signals, final_calls, calibration (.csv/.jsonl, calibration_summary.json)   model records used for calibration
  prices-YYYYMMDD.csv.gz     one row per coin per second (exchange prices, top of book, Kalshi's listed quote); kept 14 days.
                             Its Kalshi quote is the lagging listed price (often unchanged for 30 s), so don't judge sell rules
                             on it; use exit_log.jsonl. To stop it: localStorage.setItem("k15pricelog","false") in the console.
  cfb-YYYYMMDD.csv.gz        Kalshi's CF Benchmarks index values; kept 14 days

Timed bets were removed on 2026-11-25. Their saved data is kept unchanged in sim_trades and sim_state.


CHANGELOG (newest first; details are in the GitHub history)
---------
2026-12-01a   Early bot fix: a bet waiting for Kalshi's result was overwritten by the next window's bet, so held bets (all losses) were never booked; stuck bets are now settled from Kalshi's results and the practice bankroll replayed from the start
2026-11-30s   Rule tests: also collect data for Flip 85%, "bid at or under half the model's chance, under 1 min" and "bid at or under half of what you paid, under 1 min" (rows not shown; hidden rules never sell); Flip 85% turned off for real selling
2026-11-30r   Test card: the sell-rule table is titled Rule tests and no longer has the replay column
2026-11-30q   Test card: test names in the main text color (white in the dark theme)
2026-11-30p   Test card: its title styled like the other card titles, each test name in bold, shorter notes
2026-11-30l   Auto practice version removed (now the Test card); sell rules replaced by the top 5 from the replay plus Flip 85%, switched by clicking their row; "Bid 35+ below the model, under 2 min" turned on
2026-11-30k   Cash-out test: a "Losers not sold" column (losers each rule never tried to sell)
2026-11-30j   Early bot: real orders use all of Auto's fixes (re-pricing, retries, next coin, cash cap, one queue, practice linked to real fills, reload-safe sales)
2026-11-30i   Stake-split test restarted from scratch, without the first / second half column
2026-11-30h   Practice Auto tables (cash-out, shrink-and-edge, market blend, sizing, stake split) show only bets that followed a real fill
2026-11-30g   Early bot: cash-out target test (+25/50/75/100% and hold) in the practice version
2026-11-30f   Auto: stake-split test on the practice card (every split booked on the same bets)
2026-11-30e   Auto: real stakes 2.5x on bets with a 6+ point shrunk edge, 0.5x on the rest (boxes on the Auto card)
2026-11-30d   Auto: the shrunk-edge rule is off by default (he wants higher stakes on those bets instead; being compared)
2026-11-30c   Auto: real bets need a 6+ point shrunk edge (box on the Auto card); practice Auto unchanged
2026-11-30b   Early bot: entry filter test in the practice version (5 filters, practice only)
2026-11-30a   Early bot: a soft way out on the losing side (Cut box); Auto: Flip 80%+ selling rule, also tested on fake Auto bets
2026-11-26av  Early bot: buys nearest 40c, cashes out at a profit target (Bet % and Cash out boxes)
2026-11-26au  live Kalshi order-book prices for every coin twice a second, all window (helper 2026-11-26p); Early bot bet size control, 2x to start
2026-11-26at  Early bot (helper 2026-11-26o)
2026-11-26as  display clean-up: minimum-bid box, Real money / Fake money labels, Free to bet, the All row and the old-ranking column removed
2026-11-26ar  sizing test on fake Auto (shadow only)
2026-11-26aq  bet histories show just the window's end time
2026-11-26ap  fake bet history laid out like the real one; both show the window bought
2026-11-26ao  signal notification shows only fired signals
2026-11-26an  market-blend test on fake Auto (shadow only)
2026-11-26am  nothing for sale: Auto drops that coin and looks for another one at once
2026-11-26al  real early-selling table on the bet history
2026-11-26ak  skip log saved for every window; Auto buys take what is for sale instead of all-or-nothing (helper 2026-11-26n)
2026-11-26aj  exit log also records volatility, the model's range and its uncertainty
2026-11-26ai  exit log for every Auto position (helper 2026-11-26m)
2026-11-26ah  Auto prices and sizes bets from the live order book; no fresh listed price needed
2026-11-26ag  minimum bid for early selling
2026-11-26af  closing the best pick notification no longer brings the old one back
2026-11-26ae  sold-early result shows how the bet would have ended if held
2026-11-26ad  only the newest best pick notification stays on screen
2026-11-26ac  bet history shows sales, UP/DOWN, time left when bought, 12-hour times
2026-11-26ab  early-sale safety floor 10 cents under the bid
2026-11-26aa  sales and the fake cash-out test read the live order book (the old cash-out table is kept aside)
2026-11-26z   bet history shows only bets that went through
2026-11-26y   early selling of real Auto bets (helper 2026-11-26l)
2026-11-26x   Kalshi live multipliers card no longer disappears; new markets fetched by name
2026-11-26w   Timed bets removed (data kept)
