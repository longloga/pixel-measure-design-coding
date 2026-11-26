#!/usr/bin/env python3
"""コーディング済みページの文字スタイルを xdspec.py または figspec.py の spec と比較する（size / weight / letter-spacing / line-height / 色）。

  python3 xdcmp.py http://localhost:8765/index.html spec.json --ab "TOP_PC" --vp 1280x740
  python3 xdcmp.py URL spec.json --ab "TOP_SP" --vp 375x740 --mobile --json out.json

XD の各テキストを、内容（先頭 8 文字）が同じページ上のテキストノードと対応付け、XD 座標に最も近いノードを選ぶ
（座標が近くなるよう、KV/先頭ブロックがデザインと同じ高さになる --vp を指定する）。--lh-multiline オプションで
line-height のズレを無視（既定では XD に lineHeight がある場合のみ lh を報告）。「誤対応」の行はたいてい size が大きくずれる — 目視で確認すること。
--prep "JS" で計測前に追加の JS を実行（アコーディオンを開く、モーダルを閉じる等）。
--y0 / --y1 でデザインの y 範囲（section）に絞る。--table で section ごとの対照表（要素 / 項目 / デザイン値 / CSS 値 / 判定）を
Markdown で出力（一致した項目も含む。「デザイン通りです」等の自己申告の代わりに提出する — L-FLOW-01）。--md FILE で保存。
"""
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
from _page import launch, open_page

JS = """([needle,X,Y])=>{
 const norm=s=>s.replace(/\\s+/g,''); const n=norm(needle); const key=n.slice(0,Math.min(8,n.length));
 const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT); let best=null,bd=1e9,bn=null;
 while(w.nextNode()){const t=w.currentNode,el=t.parentElement; if(!el)continue; const tx=norm(t.data); if(!tx)continue;
   if(!(tx.includes(key)||(tx.length>=2&&n.startsWith(tx))))continue;
   const rg=document.createRange(); rg.selectNodeContents(t); const r=rg.getBoundingClientRect(); if(!r.width)continue;
   const d=Math.abs(r.top+scrollY-Y)+Math.abs(r.left-X)*0.5; if(d<bd){bd=d;best=el;bn=r}}
 if(!best) return null; const c=getComputedStyle(best); const fs=parseFloat(c.fontSize);
 const rgb=(c.color.match(/\\d+/g)||[]).slice(0,3).map(v=>(+v).toString(16).padStart(2,'0')).join('');
 return {tag:best.tagName.toLowerCase()+(typeof best.className=='string'&&best.className?'.'+best.className.trim().split(/\\s+/)[0]:''),
   fs, fw:+c.fontWeight, ls:(c.letterSpacing=='normal'?0:parseFloat(c.letterSpacing))/fs,
   lh:c.lineHeight=='normal'?null:parseFloat(c.lineHeight), color:'#'+rgb, dist:Math.round(bd)}}"""

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('url'); ap.add_argument('spec'); ap.add_argument('--ab', required=True)
    ap.add_argument('--vp', default='1280x740'); ap.add_argument('--mobile', action='store_true')
    ap.add_argument('--prep', default=''); ap.add_argument('--json'); ap.add_argument('--settle', type=int, default=2000)
    ap.add_argument('--y0', type=float, default=-1e9); ap.add_argument('--y1', type=float, default=1e9)
    ap.add_argument('--table', action='store_true', help='対照表（Markdown）を出力'); ap.add_argument('--md', help='対照表の保存先')
    a = ap.parse_args()
    spec = json.load(open(a.spec))
    segs = [t for t in spec['texts'] if t['ab'] == a.ab and len(t['text']) >= 2 and a.y0 <= t['y'] <= a.y1]
    w, h = map(int, a.vp.split('x'))
    rows, seen = [], set()
    with sync_playwright() as p:
        b = launch(p); pg = b.new_page(viewport={'width': w, 'height': h}, is_mobile=a.mobile, has_touch=a.mobile)
        open_page(pg, a.url, a.settle); pg.wait_for_timeout(1000)
        if a.prep: pg.evaluate('()=>{' + a.prep + '}'); pg.wait_for_timeout(600)
        for s in segs:
            k = (s['text'][:12], s['y'] // 200)
            if k in seen: continue
            seen.add(k); rows.append(dict(s, r=pg.evaluate(JS, [s['text'], s['x'], s['y']])))
        b.close()
    bad, miss = [], []
    for x in rows:
        r = x['r']
        if not r: miss.append(x); continue
        d = []
        if x['size'] and abs(r['fs'] - x['size']) >= 0.5: d.append(f"size {r['fs']:g}→{x['size']}")
        if isinstance(x['weight'], int) and r['fw'] != x['weight']: d.append(f"weight {r['fw']}→{x['weight']}")
        if abs(r['ls'] - x['ls']) > 0.011: d.append(f"ls {r['ls']:.2f}→{x['ls']:.2f}em")
        if x['lh'] and r['lh'] and abs(r['lh'] - x['lh']) > 1.5: d.append(f"lh {r['lh']:g}→{x['lh']}")
        if x['color'] and r['color'] != x['color']: d.append(f"color {r['color']}→{x['color']}")
        if d: bad.append(dict(y=x['y'], text=x['text'][:24], el=r['tag'], diff=', '.join(d)))
    print(f"{a.ab}: so sánh {len(rows)}, lệch {len(bad)}, không tìm thấy {len(miss)}  (giá trị: đang code→XD)")
    for b_ in sorted(bad, key=lambda z: z['y']): print(f"  y{b_['y']:>6} {b_['text']:26s} {b_['el']:22s} {b_['diff']}")
    if miss: print('  không tìm thấy:', ', '.join(m['text'][:14] for m in miss[:20]))
    if a.json: json.dump(dict(bad=bad, miss=[m['text'] for m in miss]), open(a.json, 'w'), ensure_ascii=False)
    if a.table or a.md:
        L = [f'### {a.ab}（y {a.y0:g}〜{a.y1:g}）', '', '| 要素 | 項目 | デザイン | CSS | 判定 |', '|---|---|---|---|---|']
        nok = 0
        for x in sorted(rows, key=lambda z: z['y']):
            r = x['r']; name = f"{x['text'][:18]}（y{x['y']}）"
            if not r:
                L.append(f'| {name} | — | 見つからない | — | ✗ |'); nok += 1; continue
            items = [('font-size', f"{x['size']}px", f"{r['fs']:g}px", not x['size'] or abs(r['fs'] - x['size']) < 0.5),
                     ('font-weight', str(x['weight']), str(r['fw']), not isinstance(x['weight'], int) or r['fw'] == x['weight']),
                     ('letter-spacing', f"{x['ls']:.2f}em", f"{r['ls']:.2f}em", abs(r['ls'] - x['ls']) <= 0.011),
                     ('line-height', f"{x['lh']:g}px" if x['lh'] else 'auto', f"{r['lh']:g}px" if r['lh'] else 'normal',
                      not (x['lh'] and r['lh']) or abs(r['lh'] - x['lh']) <= 1.5),
                     ('color', x['color'] or '—', r['color'], not x['color'] or r['color'] == x['color'])]
            for k, dv, cv, ok in items:
                L.append(f"| {name} | {k} | {dv} | {cv} | {'○' if ok else '✗'} |"); name = ''
                nok += not ok
        L += ['', f'不一致 {nok} 項目 / 比較 {len(rows)} テキスト（位置・余白は xdpos.py / textpos.py の結果を併記すること）']
        out = '\n'.join(L)
        if a.md: open(a.md, 'w').write(out + '\n'); print('対照表:', a.md)
        if a.table: print(out)

if __name__ == '__main__':
    main()
