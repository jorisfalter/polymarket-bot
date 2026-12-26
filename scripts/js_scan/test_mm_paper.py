"""Fill rules of backend/mm_paper.py. Run from the repo root: python scripts/js_scan/test_mm_paper.py"""
import pathlib, sys, tempfile, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import backend.mm_paper as m

d = pathlib.Path(tempfile.mkdtemp()); m.J = d / "j"; m.STATE = d / "s"; m._load()
C = "io:GOOGL"; F, B = "front|" + C, "back|" + C
m._fees[C] = {"maker": .3, "taker": .9}
book = lambda b, a: m.on_book({"coin": C, "levels": [[{"px": str(b), "sz": "10"}], [{"px": str(a), "sz": "10"}]]})
def tr(s, p, z, dt=2000): m.on_trade({"coin": C, "side": s, "px": str(p), "sz": str(z), "time": time.time() * 1000 + dt})
pos = lambda k: round(m._acct[k]["pos"], 4)
later = lambda: m._requote(F, time.time() * 1000 - 5000)

book(100, 100.5)
tr("A", 99, 1, 0); assert pos(F) == 0, "a quote younger than the latency must not fill"
tr("A", 100.01, 1); assert pos(F) == 0, "a trade at our price must not fill"
tr("A", 100, .1); assert pos(F) == .1 and pos(B) == 0, "through front only, partial"
tr("A", 99.9, 5); assert abs(pos(F) * 100.01 - 50) < .1 and abs(pos(B) * 100 - 50) < .1, "capped at order size"
tr("A", 99.9, 5); assert abs(pos(F) * 100.01 - 50) < .1, "no refill before a new quote"
for _ in range(12): later(); tr("A", 99.9, 50)
assert 190 < pos(F) * 100 <= 205, "inventory cap"
later(); q = m._quotes[F]; assert q[1][-1][1] is None and q[-1][-1][1] == 100.49
tr("B", 100.6, .2); a = m._acct[F]
eq0 = a["cash"] + a["pos"] * 100
a["since"] = time.time() - 5 * 3600; m._housekeeping()
assert pos(F) == 0 and a["forced"] == 1, "old inventory is closed at the bid"
assert 0 < eq0 - a["cash"] < .03, "exit costs only the taker fee versus the bid mark"
m.on_bbo({"coin": C, "bbo": [{"px": "100.2", "sz": "3"}, {"px": "100.6", "sz": "1"}]})
assert m._books[C]["bids"][:2] == [(100.2, 3.0), (100.0, 10.0)] and m._books[C]["asks"] == [(100.6, 1.0)]
m.on_book({"coin": C, "levels": [[], [{"px": "1", "sz": "1"}]]}); assert m._quotes[F] == {1: [], -1: []}
m._save(); m._acct.clear(); m._load(); assert m._acct[F]["forced"] == 1, "state survives a restart"
print("OK", m.get_status()["front"]["fills"], "fills;", m.weekly_line())
