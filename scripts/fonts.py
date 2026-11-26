#!/usr/bin/env python3
"""spec.json（xdspec.py / figspec.py）から使用フォントを洗い出し、Google Fonts の提供有無・ベースフォント候補・設定コードを出す。

  python3 fonts.py spec.json                          # 全アートボード
  python3 fonts.py spec.json --ab "TOP_PC" --ab "TOP_SP"
  python3 fonts.py spec.json --project /path/to/project --theme data/themes/<案件名>   # 既存設定との差分も表示
  python3 fonts.py spec.json --offline                # Google Fonts への問い合わせをしない

出力:
  1. 一覧: フォント名 / ウェイト / 文字数 / 使用箇所（アートボード・例文） / Google Fonts 提供有無
  2. ベースフォント候補 = 本文サイズ（13〜18px）で使われた文字数が最も多いフォント
  3. <link>（使用ウェイトのみ、preconnect + display=swap）、$base-font の先頭に追加する値、$f-xxx 変数案
  4. --project 指定時: HTML の Google Fonts 読み込み・_variable.scss / _settings.scss の既存定義との差分
Google Fonts にないフォント（ヒラギノ、Adobe Fonts、游ゴシック等）は代替を自己判断しない → ユーザーに確認する。
Google Fonts の有無は fonts.googleapis.com/css2 に問い合わせて判定（ネットワーク不可なら「不明」）。
"""
import argparse, json, os, re, sys, glob, urllib.parse, urllib.request
from collections import defaultdict

SERIF_HINT = re.compile(r'mincho|明朝|serif|garamond|times|playfair|shippori|zen old|noto serif|yu mincho', re.I)
MONO_HINT = re.compile(r'mono|code|courier', re.I)


def generic(fam):
    if MONO_HINT.search(fam):
        return 'monospace'
    if SERIF_HINT.search(fam) and not re.search(r'sans', fam, re.I):
        return 'serif'
    return 'sans-serif'


def var_name(fam):
    s = re.sub(r'\b(JP|Pro|Std|Text|Display)\b', '', fam, flags=re.I)
    s = re.sub(r'[^A-Za-z0-9 ]', ' ', s).strip().lower().split()
    if not s:
        return 'f-font'
    return 'f-' + s[0]


def gf_check(fam, weights, offline):
    if offline:
        return None
    q = urllib.parse.quote(fam) + ':wght@' + ';'.join(str(w) for w in sorted(weights))
    url = 'https://fonts.googleapis.com/css2?family=' + q + '&display=swap'
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (fonts-check)'})
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            return r.status == 200
    except urllib.error.HTTPError as e:
        if e.code == 400:
            # ウェイトの一部が無い場合も 400 → ファミリー単体で再確認
            try:
                with urllib.request.urlopen(urllib.request.Request(
                        'https://fonts.googleapis.com/css2?family=' + urllib.parse.quote(fam),
                        headers={'User-Agent': 'Mozilla/5.0 (fonts-check)'}), timeout=8) as r2:
                    return 'partial' if r2.status == 200 else False
            except Exception:
                return False
        return False
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('spec'); ap.add_argument('--ab', action='append')
    ap.add_argument('--project', help='プロジェクトのルート（HTML の <head> を確認）')
    ap.add_argument('--theme', help='テーマのパス（プロジェクトからの相対、例 data/themes/xxx）')
    ap.add_argument('--offline', action='store_true')
    a = ap.parse_args()
    spec = json.load(open(a.spec))
    T = [t for t in spec['texts'] if (not a.ab or t['ab'] in a.ab) and t.get('family')]
    if not T:
        print('テキストがありません（--ab を確認）'); sys.exit(1)
    info = defaultdict(lambda: dict(weights=defaultdict(int), chars=0, body=0, abs=set(), sample=[]))
    for t in T:
        f = info[t['family']]
        n = len(re.sub(r'\s+', '', t['text']))
        w = t['weight'] if isinstance(t['weight'], int) else 400
        f['weights'][w] += n; f['chars'] += n; f['abs'].add(t['ab'])
        if t.get('size') and 13 <= t['size'] <= 18:
            f['body'] += n
        if len(f['sample']) < 3 and n >= 2:
            f['sample'].append(f"{t['text'][:14]}（{t['ab']} y{t.get('y')} {t.get('size')}px/{w}）")
    rows = sorted(info.items(), key=lambda kv: -kv[1]['chars'])
    print('== 使用フォント一覧')
    print('フォント名 | ウェイト（文字数） | 合計文字数 | 本文サイズ文字数 | Google Fonts | 使用箇所の例')
    gf = {}
    for fam, f in rows:
        gf[fam] = gf_check(fam, f['weights'].keys(), a.offline)
        st = {True: 'あり', 'partial': 'あり（一部ウェイトなし）', False: 'なし → 要確認', None: '不明'}[gf[fam]]
        ws = ', '.join(f'{w}({n})' for w, n in sorted(f['weights'].items()))
        print(f"{fam} | {ws} | {f['chars']} | {f['body']} | {st} | {' / '.join(f['sample'])}")
    base = max(rows, key=lambda kv: kv[1]['body'])[0]
    print(f'\n== ベースフォント候補: {base}（本文サイズ 13〜18px の文字数が最多）')
    tie = [fam for fam, f in rows if fam != base and f['body'] >= info[base]['body'] * 0.8]
    if tie:
        print('   ※ 拮抗: ' + ', '.join(tie) + ' → ユーザーに確認')
    ok = [(fam, f) for fam, f in rows if gf[fam] in (True, 'partial')]
    if ok:
        fams = '&'.join('family=' + urllib.parse.quote_plus(fam).replace('+', '+') + ':wght@' + ';'.join(str(w) for w in sorted(f['weights'])) for fam, f in ok)
        print('\n== <head>（全 HTML。既存の読み込みがあれば置き換え、重複させない）')
        print('<link rel="preconnect" href="https://fonts.googleapis.com">')
        print('<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>')
        print(f'<link rel="stylesheet" href="https://fonts.googleapis.com/css2?{fams}&display=swap">')
    print('\n== _settings.scss: $base-font の先頭に追加（既存の指定は削除せず後ろに残す）')
    print(f'"{base}",')
    print('\n== _variable.scss「// 文字フォント」に追加（$base-font は使わず「フォント名, 総称」）')
    used = set()
    for fam, f in rows:
        v = var_name(fam)
        while v in used:
            v += '2'
        used.add(v)
        print(f'${v}: "{fam}", {generic(fam)};' + ('' if gf[fam] in (True, 'partial') else '  // Google Fonts なし → 読み込み方法を確認'))
    ng = [fam for fam, _ in rows if gf[fam] is False]
    if ng:
        print('\n== 要確認（代替を自己判断しない）: ' + ', '.join(ng))
    if a.project:
        print('\n== プロジェクトの現状')
        htmls = sorted(glob.glob(os.path.join(a.project, '*.html')))
        links = defaultdict(list)
        for h in htmls:
            for m in re.findall(r'fonts\.googleapis\.com/css2\?[^"\']+', open(h, encoding='utf-8', errors='ignore').read()):
                links[m].append(os.path.basename(h))
        if not links:
            print('HTML: Google Fonts の読み込みなし')
        for u, fs in links.items():
            have = set(urllib.parse.unquote_plus(x.split(':')[0]) for x in re.findall(r'family=([^&]+)', u))
            miss = [fam for fam, _ in ok if fam not in have]
            print(f"HTML（{len(fs)} ファイル）: {', '.join(sorted(have))}" + (f"  → 不足: {', '.join(miss)}" if miss else ''))
        if len(htmls) and sum(len(v) for v in links.values()) < len(htmls):
            nol = [os.path.basename(h) for h in htmls if not any(os.path.basename(h) in v for v in links.values())]
            print('読み込みのない HTML: ' + ', '.join(nol[:20]))
        if a.theme:
            sd = os.path.join(a.project, a.theme, 'sass')
            for f in glob.glob(os.path.join(sd, '**', '_variable.scss'), recursive=True) + glob.glob(os.path.join(sd, '**', '_settings.scss'), recursive=True):
                txt = open(f, encoding='utf-8').read()
                defs = re.findall(r'^\s*\$(f-[\w-]+|base-font)\s*:\s*([^;]+);', txt, re.M)
                for k, v in defs:
                    print(f"{os.path.relpath(f, a.project)}: ${k}: {v.strip()[:80]}")
                for fam, _ in rows:
                    if fam not in txt and os.path.basename(f) == '_variable.scss':
                        print(f"  → {os.path.basename(f)} に「{fam}」の変数なし")


if __name__ == '__main__':
    main()
