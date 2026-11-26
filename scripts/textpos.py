#!/usr/bin/env python3
"""テキストの縦位置を spec（xdspec.py / figspec.py）と DOM で比較する — xdpos.py の対応付けとは独立したクロスチェック。

  python3 textpos.py URL spec.json --ab "下層_PC" --vp 1280x900
  python3 textpos.py URL spec.json --ab "下層_PC" --xmax 860 --y0 300 --y1 6000 --tol 2 --json out.json

方式: spec の各テキスト（先頭 8 文字）と DOM のテキストノードを、デザインの y に最も近いものから対応付ける。
DOM 側は先頭文字の Range 上端に、同じフォント設定の一時ブロックで実測した「Range 上端→ベースライン」の距離を足してベースラインを求める
（要素を本文に差し込まないので flex / grid の親でも位置が変わらない）。
グリフ上端 = ベースライン − 0.88 × font-size（xdspec.py の y と同じ定義）→ フォント固有の推定誤差がない。
出力の dy = DOM − デザイン（+ は下にずれている）、Δloc = 直前の行からの dy の変化（= その間の margin / padding の誤差）。
|Δloc| > --tol の行に <== を付け、終了コード 1。目次やナビと同じ文言が先に見つかる場合は --xmax / --y0 で範囲を絞る。
"""
import argparse, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
from _page import launch, open_page

JS = r"""([items, root])=>{
  const R = document.querySelector(root) || document.body;
  const norm = s => s.replace(/\s+/g, '');
  const nodes = []; const w = document.createTreeWalker(R, NodeFilter.SHOW_TEXT); let n;
  while (n = w.nextNode()) { if (norm(n.textContent).length && n.parentElement && n.parentElement.offsetParent !== null) nodes.push(n); }
  const used = new Set(); const out = [];
  for (const it of items) {
    let best = null, bd = 1e9;
    for (let ni = 0; ni < nodes.length; ni++) {
      const nd = nodes[ni]; const t = norm(nd.textContent); const i = t.indexOf(it.key); if (i < 0) continue;
      const raw = nd.textContent; let c = 0, pos = 0;
      for (; pos < raw.length; pos++) { if (!/\s/.test(raw[pos])) { if (c === i) break; c++; } }
      const r = document.createRange(); r.setStart(nd, pos); r.setEnd(nd, Math.min(pos + 1, raw.length));
      const b = r.getBoundingClientRect(); if (!b.height) continue;
      const d = Math.abs(b.top + scrollY - it.y) + Math.abs(b.left - it.x) * 0.3 + (used.has(ni + ':' + pos) ? 5000 : 0);
      if (d < bd) { bd = d; best = { nd, pos, ni }; }
    }
    if (!best) { out.push(null); continue; }
    used.add(best.ni + ':' + best.pos);
    const { nd, pos } = best; const el = nd.parentElement; const cs = getComputedStyle(el); const fs = parseFloat(cs.fontSize);
    const r = document.createRange(); r.setStart(nd, pos); r.setEnd(nd, Math.min(pos + 1, nd.textContent.length));
    const rr = r.getBoundingClientRect();
    // 親が flex / grid だと差し込んだ要素がアイテム化して位置が変わる → 同じフォントの一時ブロックで「範囲上端→ベースライン」を測って換算
    const tmp = document.createElement('div');
    tmp.style.cssText = 'position:absolute;left:-9999px;top:0;display:block;white-space:nowrap';
    for (const k of ['fontFamily', 'fontSize', 'fontWeight', 'fontStyle', 'lineHeight', 'letterSpacing', 'fontFeatureSettings']) tmp.style[k] = cs[k];
    const tn = document.createTextNode(nd.textContent.slice(pos, pos + 1) || 'あ'); const probe = document.createElement('span');
    probe.style.cssText = 'display:inline-block;width:0;height:0;vertical-align:baseline';
    tmp.appendChild(probe); tmp.appendChild(tn); document.body.appendChild(tmp);
    const tr = document.createRange(); tr.selectNodeContents(tn); const off = probe.getBoundingClientRect().top - tr.getBoundingClientRect().top;
    tmp.remove();
    const base = rr.top + scrollY + off; const left = rr.left;
    out.push({ y: base - 0.88 * fs, x: left, fs, el: el.tagName.toLowerCase() + (typeof el.className === 'string' && el.className.trim() ? '.' + el.className.trim().split(/\s+/)[0] : '') });
  }
  return out; }"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('url'); ap.add_argument('spec'); ap.add_argument('--ab', required=True)
    ap.add_argument('--vp', default='1280x900'); ap.add_argument('--mobile', action='store_true')
    ap.add_argument('--root', default='main', help='対応付けの対象範囲（CSS セレクタ、既定 main）')
    ap.add_argument('--xmax', type=float, default=1e9, help='これより右のテキストは除外（サイドバー等）')
    ap.add_argument('--y0', type=float, default=0); ap.add_argument('--y1', type=float, default=1e9)
    ap.add_argument('--tol', type=float, default=2); ap.add_argument('--settle', type=int, default=2000)
    ap.add_argument('--json')
    a = ap.parse_args()
    spec = json.load(open(a.spec))
    X = [t for t in spec['texts'] if t['ab'] == a.ab and t['x'] < a.xmax and a.y0 <= t['y'] <= a.y1
         and len(re.sub(r'\s+', '', t['text'])) >= 3 and t.get('size')]
    X.sort(key=lambda t: (t['y'], t['x']))
    items = [dict(key=re.sub(r'\s+', '', t['text'])[:8], x=t['x'], y=t['y'] - t['size'] * 0.12) for t in X]
    w, h = map(int, a.vp.split('x'))
    with sync_playwright() as p:
        b = launch(p); pg = b.new_page(viewport={'width': w, 'height': h}, is_mobile=a.mobile, has_touch=a.mobile)
        open_page(pg, a.url, a.settle); pg.wait_for_timeout(800)
        D = pg.evaluate(JS, [items, a.root]); b.close()
    rows, prev, bad = [], None, 0
    for t, d in zip(X, D):
        if not d:
            rows.append(dict(y=t['y'], text=t['text'][:28], miss=True)); continue
        dy = round(d['y'] - t['y']); dx = round(d['x'] - t['x'])
        if abs(dy) > 60:
            rows.append(dict(y=t['y'], text=t['text'][:28], el=d['el'], dy=dy, skip=True)); continue
        loc = None if prev is None else dy - prev
        flag = loc is not None and abs(loc) > a.tol
        bad += flag
        rows.append(dict(y=t['y'], x=t['x'], size=t['size'], text=t['text'][:28], el=d['el'], dy=dy, dx=dx, loc=loc, flag=flag))
        prev = dy
    ok = [r for r in rows if 'dy' in r and not r.get('skip')]
    print(f"{a.ab}: {len(ok)} 行を比較（対応なし {sum(1 for r in rows if r.get('miss'))}、|dy|>60 で除外 {sum(1 for r in rows if r.get('skip'))}）"
          f"  dy 範囲 {min((r['dy'] for r in ok), default=0):+d}〜{max((r['dy'] for r in ok), default=0):+d}、|Δloc|>{a.tol:g}: {bad}")
    print('     y     x  size    dy   Δloc  要素                    テキスト')
    for r in rows:
        if r.get('miss') or r.get('skip'):
            continue
        loc = '' if r['loc'] is None else f"{r['loc']:+d}"
        print(f"{r['y']:6d} {r['x']:5d} {r['size']:>5} {r['dy']:+5d} {loc:>6}  {r['el'][:22]:22s}  {r['text']}{'  <==' if r['flag'] else ''}")
    if a.json:
        json.dump(rows, open(a.json, 'w'), ensure_ascii=False, indent=1)
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
