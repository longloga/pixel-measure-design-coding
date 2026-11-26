#!/usr/bin/env python3
"""VS Code の Live Sass Compile と同じ結果になるように SCSS をコンパイルする（dart-sass + autoprefixer）。

  python3 sassbuild.py data/themes/<案件>/sass/import.scss data/themes/<案件>/css/import.css --match
      → 既存 CSS と同じ出力になる設定（style / browserslist）を探して表示。一致した設定は ~/.cache/pixel-measure-sass/configs.json に CSS のパスごとに保存（プロジェクトには何も書かない）
  python3 sassbuild.py <scss> <css> --install          # 保存済み（または既定）設定でコンパイルして css を上書き
  python3 sassbuild.py <scss> <css>                    # 一時ファイルに出力して既存 CSS との差分だけ表示（上書きしない）

既存 CSS と一致しない状態で上書きすると、自分の変更と無関係な差分（ベンダープレフィックス等）がコミットに混ざる（L-SHOT-09）。
必ず最初に --match で既存 CSS を再現できることを確認してから --install する。
node_modules は ~/.cache/pixel-measure-sass に一度だけインストール（npm が必要、初回のみネットワーク）。
候補の browserslist: VS Code 設定（liveSassCompile.settings.autoprefix）→ よく使う組み合わせ。
"""
import argparse, glob, json, os, re, subprocess, sys, tempfile

CACHE = os.path.expanduser('~/.cache/pixel-measure-sass')
AP_JS = r"""const fs=require('fs'),postcss=require('postcss'),ap=require('autoprefixer');
const [,,src,dst,bl]=process.argv; const css=fs.readFileSync(src,'utf8');
if(bl==='none'){fs.writeFileSync(dst,css);process.exit(0)}
postcss([ap({overrideBrowserslist:JSON.parse(bl)})]).process(css,{from:undefined}).then(r=>fs.writeFileSync(dst,r.css)).catch(e=>{console.error(e.message);process.exit(1)});"""
CANDIDATES = [
    ['last 2 versions', 'ie >= 11'],
    ['last 2 versions', 'ie >= 11', 'Android >= 4', 'ios_saf >= 8'],
    ['last 2 versions'],
    ['> 0.5%', 'last 2 versions', 'Firefox ESR', 'not dead'],
    ['defaults'],
]


def ensure_modules():
    if os.path.exists(os.path.join(CACHE, 'node_modules', '.bin', 'sass')) and os.path.exists(os.path.join(CACHE, 'node_modules', 'autoprefixer')):
        return
    os.makedirs(CACHE, exist_ok=True)
    if not os.path.exists(os.path.join(CACHE, 'package.json')):
        open(os.path.join(CACHE, 'package.json'), 'w').write('{"name":"pm-sass","private":true}')
    print('初回のみ: sass / postcss / autoprefixer を', CACHE, 'にインストール…')
    subprocess.run(['npm', 'i', '--silent', 'sass', 'postcss', 'autoprefixer'], cwd=CACHE, check=True)


def vscode_lists(start):
    out = []
    paths = [os.path.expanduser('~/Library/Application Support/Code/User/settings.json'),
             os.path.expanduser('~/.config/Code/User/settings.json')]
    d = os.path.abspath(start)
    while d != '/':
        paths.append(os.path.join(d, '.vscode', 'settings.json')); d = os.path.dirname(d)
    for p in paths:
        if not os.path.exists(p):
            continue
        txt = re.sub(r'//[^\n]*', '', open(p, encoding='utf-8', errors='ignore').read())
        m = re.search(r'"liveSassCompile\.settings\.autoprefix"\s*:\s*\[([^\]]*)\]', txt)
        if m:
            lst = re.findall(r'"([^"]+)"', m.group(1))
            if lst and lst not in out:
                out.append(lst)
    return out


def compile_css(scss, style, browsers):
    tmp = tempfile.mkdtemp(prefix='sassbuild_')
    raw, out = os.path.join(tmp, 'raw.css'), os.path.join(tmp, 'out.css')
    r = subprocess.run([os.path.join(CACHE, 'node_modules', '.bin', 'sass'), '--no-source-map', f'--style={style}', scss, raw],
                       capture_output=True, text=True)
    if r.returncode:
        print(r.stderr.strip()); sys.exit(1)
    js = os.path.join(CACHE, 'ap.js'); open(js, 'w').write(AP_JS)
    r = subprocess.run(['node', js, raw, out, 'none' if browsers is None else json.dumps(browsers)], capture_output=True, text=True, cwd=CACHE)
    if r.returncode:
        print(r.stderr.strip()); sys.exit(1)
    return open(out, encoding='utf-8-sig').read()


def norm(s):
    return s.lstrip('﻿').rstrip('\n')


def diff_summary(old, new):
    rx = re.compile(r'[^{}]+\{[^{}]*\}')
    a, b = set(rx.findall(old)), set(rx.findall(new))
    return len(a - b), len(b - a)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('scss'); ap.add_argument('css')
    ap.add_argument('--match', action='store_true', help='既存 CSS を再現する設定を探す')
    ap.add_argument('--install', action='store_true', help='コンパイル結果で css を上書き')
    ap.add_argument('--style', choices=['compressed', 'expanded'])
    ap.add_argument('--browsers', help='カンマ区切りの browserslist（"none" で autoprefixer なし）')
    a = ap.parse_args()
    ensure_modules()
    conf_p = os.path.join(CACHE, 'configs.json')
    allc = json.load(open(conf_p)) if os.path.exists(conf_p) else {}
    key = os.path.abspath(a.css)
    conf = allc.get(key, {})
    old = norm(open(a.css, encoding='utf-8-sig').read()) if os.path.exists(a.css) else ''
    if a.match:
        styles = [a.style] if a.style else (['compressed', 'expanded'] if old.count('\n') > 50 else ['compressed'])
        lists = vscode_lists(a.scss) + [c for c in CANDIDATES] + [None]
        seen = []
        for st in styles:
            for bl in lists:
                if bl in seen and st == styles[0]:
                    continue
                seen.append(bl)
                new = norm(compile_css(a.scss, st, bl))
                ok = new == old
                ga, gb = diff_summary(old, new)
                print(f"{'一致' if ok else '不一致'}  style={st} browsers={bl if bl is not None else 'なし'}  "
                      f"（既存のみ {ga} ルール / 新規のみ {gb} ルール、{len(old)}→{len(new)} 文字）")
                if ok:
                    allc[key] = dict(style=st, browsers=bl)
                    json.dump(allc, open(conf_p, 'w'), ensure_ascii=False, indent=1)
                    print('→ 設定を保存（プロジェクトには書かない）:', conf_p); return
        print('→ 完全一致なし。差分の少ない設定を --style / --browsers で指定し、差分内容を確認してから使う。'); sys.exit(1)
    style = a.style or conf.get('style', 'compressed')
    browsers = (None if a.browsers == 'none' else a.browsers.split(',')) if a.browsers else conf.get('browsers', CANDIDATES[0])
    new = compile_css(a.scss, style, browsers)
    ga, gb = diff_summary(old, norm(new))
    print(f'style={style} browsers={browsers}: 既存のみ {ga} ルール / 新規のみ {gb} ルール')
    if a.install:
        bom = '﻿' if any(ord(c) > 127 for c in new[:20000]) and style == 'compressed' else ''
        open(a.css, 'w', encoding='utf-8').write(bom + new.lstrip('﻿'))
        print('書き込み:', a.css)


if __name__ == '__main__':
    main()
