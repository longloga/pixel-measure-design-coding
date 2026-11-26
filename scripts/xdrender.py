#!/usr/bin/env python3
"""Adobe XD（.xd）のアートボードを PNG に描画する（XD アプリ・書き出し不要）。デザイン画像が手元にないときの比較用。

  python3 xdrender.py design.xd --out renders/                    # 全アートボード → renders/<名前>.png（+ .svg）
  python3 xdrender.py design.xd --out renders/ --ab "TOP_PC" --ab "下層_PC"
  python3 xdrender.py design.xd --out renders/ --slice 1100       # 読みやすいよう縦 1100px ごとに分割（renders/<名前>/）
  python3 xdrender.py design.xd --out renders/ --scale 2          # @2x（画像の切り出し・細部の確認用）

仕組み: agc（JSON）→ SVG → Playwright（Chrome）でスクリーンショット。シンボル（syncRef）は _xd.py で展開。
対応: 矩形（角丸・個別角丸）/ 円 / 楕円 / 線 / パス / 複合パス、単色・線形グラデーション・画像塗り（cover）、線（破線）、
ドロップシャドウ、グループの不透明度・描画モード・クリップ（マスクグループ）、テキスト（範囲ごとのフォント・色・字間・下線、
左/中央/右揃え）。
未対応・注意（数値は必ず xdspec.py の spec.json を使い、この画像は配置・見た目の確認だけに使う）:
- フォントは表示する Mac にインストール済みのものだけ（未インストールは代替フォント）。
- アイコンフォント（Font Awesome 等、私用領域 U+E000–U+F8FF の文字）は描けないため ● で代用し、件数を警告する
  → 実装ではアイコンフォントのまま使う（画像化しない）。
- ぼかし・内側シャドウ・放射グラデーション・角度付きグラデーションは近似/省略。
- 画像塗りの位置（offsetX/Y・scale）は無視して cover で中央合わせ。
"""
import argparse, html, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _xd

PUA = re.compile('[-]')
WMAP = {'Thin': 100, 'ExtraLight': 200, 'Light': 300, 'Regular': 400, 'Medium': 500, 'SemiBold': 600,
        'Bold': 700, 'ExtraBold': 800, 'Black': 900, 'Heavy': 900, 'W3': 300, 'W6': 600}


class R:
    def __init__(self, root, no_clip=False):
        self.root, self.no_clip = root, no_clip
        self.defs, self.uid, self.pua = [], 0, 0

    def nid(self):
        self.uid += 1
        return 'i%d' % self.uid

    @staticmethod
    def col(c):
        if not c:
            return 'none', 1
        v = c.get('value')
        if isinstance(v, int):
            a = ((v >> 24) & 255) / 255 if v >> 24 else 1
            return '#%06x' % (v & 0xffffff), a
        v = v or {}
        return '#%02x%02x%02x' % (v.get('r', 0), v.get('g', 0), v.get('b', 0)), c.get('alpha', 1)

    def paint(self, f, bbox):
        if not f or f.get('type') in (None, 'none'):
            return 'none', ''
        t = f['type']
        if t == 'solid':
            c, a = self.col(f.get('color'))
            return c, (f' fill-opacity="{a:.3f}"' if a < 1 else '')
        if t == 'gradient':
            g = f['gradient']
            st = g.get('meta', {}).get('ux', {}).get('gradientResources', {}).get('stops', [])
            i = self.nid()
            stops = ''.join(f'<stop offset="{s["offset"]}" stop-color="{self.col(s["color"])[0]}" '
                            f'stop-opacity="{self.col(s["color"])[1]:.3f}"/>' for s in st)
            units = 'userSpaceOnUse' if g.get('units') == 'userSpaceOnUse' else 'objectBoundingBox'
            self.defs.append(f'<linearGradient id="{i}" gradientUnits="{units}" x1="{g.get("x1", 0)}" y1="{g.get("y1", 0)}" '
                             f'x2="{g.get("x2", 1)}" y2="{g.get("y2", 0)}">{stops}</linearGradient>')
            return f'url(#{i})', ''
        if t == 'pattern':
            uid = f['pattern'].get('meta', {}).get('ux', {}).get('uid')
            fp = os.path.join(self.root, 'resources', uid or '')
            if not uid or not os.path.exists(fp):
                return '#cccccc', ''
            x, y, w, h = bbox
            i = self.nid()
            self.defs.append(f'<pattern id="{i}" patternUnits="userSpaceOnUse" x="{x}" y="{y}" width="{w}" height="{h}">'
                             f'<image href="file://{fp}" x="{x}" y="{y}" width="{w}" height="{h}" preserveAspectRatio="xMidYMid slice"/></pattern>')
            return f'url(#{i})', ''
        return '#cccccc', ''

    @staticmethod
    def tf(n):
        t = n.get('transform')
        if not t:
            return ''
        return ' transform="matrix(%g,%g,%g,%g,%g,%g)"' % (t.get('a', 1), t.get('b', 0), t.get('c', 0), t.get('d', 1), t.get('tx', 0), t.get('ty', 0))

    @staticmethod
    def shape_el(sh, attrs):
        t = sh.get('type')
        if t == 'rect':
            x, y, w, h = sh['x'], sh['y'], sh['width'], sh['height']
            r = sh.get('r')
            if isinstance(r, list) and len(set(r)) > 1:
                tl, tr, br, bl = [min(v, w / 2, h / 2) for v in r]
                d = (f'M{x + tl},{y} H{x + w - tr} A{tr},{tr} 0 0 1 {x + w},{y + tr} V{y + h - br} A{br},{br} 0 0 1 {x + w - br},{y + h} '
                     f'H{x + bl} A{bl},{bl} 0 0 1 {x},{y + h - bl} V{y + tl} A{tl},{tl} 0 0 1 {x + tl},{y} Z')
                return f'<path d="{d}"{attrs}/>'
            rv = (r[0] if isinstance(r, list) else r) or 0
            rr = f' rx="{min(rv, w / 2, h / 2)}"' if rv else ''
            return f'<rect x="{x}" y="{y}" width="{w}" height="{h}"{rr}{attrs}/>'
        if t == 'circle':
            return f'<circle cx="{sh["cx"]}" cy="{sh["cy"]}" r="{sh["r"]}"{attrs}/>'
        if t == 'ellipse':
            return f'<ellipse cx="{sh["cx"]}" cy="{sh["cy"]}" rx="{sh["rx"]}" ry="{sh["ry"]}"{attrs}/>'
        if t == 'line':
            return f'<line x1="{sh["x1"]}" y1="{sh["y1"]}" x2="{sh["x2"]}" y2="{sh["y2"]}"{attrs}/>'
        if t in ('path', 'compound'):
            return f'<path d="{sh.get("path", "")}" fill-rule="evenodd"{attrs}/>'
        return ''

    @staticmethod
    def bbox(sh):
        t = sh.get('type')
        if t == 'rect':
            return sh['x'], sh['y'], sh['width'], sh['height']
        if t == 'circle':
            return sh['cx'] - sh['r'], sh['cy'] - sh['r'], 2 * sh['r'], 2 * sh['r']
        if t == 'ellipse':
            return sh['cx'] - sh['rx'], sh['cy'] - sh['ry'], 2 * sh['rx'], 2 * sh['ry']
        return 0, 0, 1, 1

    @staticmethod
    def font(fam, sty, size, ls):
        w = WMAP.get((sty or 'Regular').split()[0], 400)
        it = ' font-style="italic"' if 'Italic' in (sty or '') else ''
        return (f' font-family="{html.escape(fam or "Noto Sans JP")}, Noto Sans JP, sans-serif" font-weight="{w}"{it} '
                f'font-size="{size}" letter-spacing="{(ls or 0) / 1000 * size:.2f}"')

    def esc(self, s):
        n = len(PUA.findall(s))
        if n:
            self.pua += n
            s = PUA.sub('●', s)
        return html.escape(s)

    def text(self, n):
        st = n.get('style') or {}
        fo, ta = st.get('font', {}), st.get('textAttributes', {})
        raw = n['text'].get('rawText', '')
        ranges = n.get('meta', {}).get('ux', {}).get('rangedStyles') or []
        base = self.col((st.get('fill') or {}).get('color'))[0] if st.get('fill') else '#000'
        spans, pos = [], 0
        for r in ranges:
            spans.append((pos, pos + r['length'], r)); pos += r['length']

        def at(i):
            for a, b, r in spans:
                if a <= i < b:
                    return r
            return None
        align = ta.get('paragraphAlign', 'left')
        frame = n['text'].get('frame', {})
        fw = frame.get('width') if frame.get('type') in ('area', 'autoHeight') else None
        anchor, ax = '', None
        if align == 'center':
            anchor, ax = ' text-anchor="middle"', (fw / 2 if fw else 0)
        elif align == 'right':
            anchor, ax = ' text-anchor="end"', (fw if fw else 0)
        out = []
        for para in n['text'].get('paragraphs', []):
            for line in para.get('lines', []):
                if not line:
                    continue
                x0 = line[0].get('x', 0) if ax is None else ax
                y0 = line[0].get('y', 0)
                ts = []
                for run in line:
                    i = run['from']
                    while i < run['to']:
                        r = at(i); j = i + 1
                        while j < run['to'] and at(j) is r:
                            j += 1
                        s = self.esc(raw[i:j])
                        if r:
                            fv = (r.get('fill') or {}).get('value')
                            c = '#%06x' % (fv & 0xffffff) if isinstance(fv, int) else base
                            deco = ' text-decoration="underline"' if r.get('underline') else ''
                            ts.append(f'<tspan{self.font(r.get("fontFamily"), r.get("fontStyle"), r.get("fontSize", fo.get("size", 16)), r.get("charSpacing", ta.get("letterSpacing", 0)))} fill="{c}"{deco}>{s}</tspan>')
                        else:
                            ts.append(f'<tspan>{s}</tspan>')
                        i = j
                out.append(f'<text x="{x0}" y="{y0}"{anchor} xml:space="preserve"'
                           f'{self.font(fo.get("family"), fo.get("style"), fo.get("size", 16), ta.get("letterSpacing", 0))} fill="{base}">{"".join(ts)}</text>')
        return ''.join(out)

    @staticmethod
    def mul(p, t):
        """2 つのアフィン変換（dict a,b,c,d,tx,ty）の合成 p×t。"""
        if not t:
            return p
        if not p:
            return t
        g = lambda m, k, d: m.get(k, d)
        a1, b1, c1, d1, e1, f1 = g(p, 'a', 1), g(p, 'b', 0), g(p, 'c', 0), g(p, 'd', 1), g(p, 'tx', 0), g(p, 'ty', 0)
        a2, b2, c2, d2, e2, f2 = g(t, 'a', 1), g(t, 'b', 0), g(t, 'c', 0), g(t, 'd', 1), g(t, 'tx', 0), g(t, 'ty', 0)
        return dict(a=a1 * a2 + c1 * b2, b=b1 * a2 + d1 * b2, c=a1 * c2 + c1 * d2, d=b1 * c2 + d1 * d2,
                    tx=a1 * e2 + c1 * f2 + e1, ty=b1 * e2 + d1 * f2 + f1)

    def clip_el(self, n, parent=None):
        # <clipPath> の子に <g> は使えない（使うとクリップが空になり中身が全部消える）→ transform を図形に直接付ける
        t = self.mul(parent, n.get('transform'))
        if n.get('type') == 'shape':
            return self.shape_el(n['shape'], self.tf({'transform': t}) if t else '')
        if n.get('type') == 'group':
            return ''.join(self.clip_el(c, t) for c in (n.get('group') or {}).get('children', []))
        return ''

    def node(self, n):
        if not isinstance(n, dict) or n.get('visible') is False:
            return ''
        t, st = n.get('type'), n.get('style') or {}
        op = st.get('opacity')
        opa = f' opacity="{op}"' if op is not None and op < 1 else ''
        bm = st.get('blendMode')
        bl = f' style="mix-blend-mode:{bm}"' if bm and bm not in ('normal', 'pass-through') else ''
        if t == 'group':
            clip = ''
            cp = n.get('meta', {}).get('ux', {}).get('clipPathResources')
            if cp and not self.no_clip:
                i = self.nid()
                self.defs.append(f'<clipPath id="{i}">' + ''.join(self.clip_el(c) for c in cp.get('children', [])) + '</clipPath>')
                clip = f' clip-path="url(#{i})"'
            inner = ''.join(self.node(c) for c in (n.get('group') or {}).get('children', []))
            # クリップはグループ自身の座標系で評価させるため、transform の内側の <g> に付ける
            return f'<g{self.tf(n)}{opa}{bl}><g{clip}>{inner}</g></g>'
        if t == 'shape':
            sh = n['shape']
            fill, fop = self.paint(st.get('fill'), self.bbox(sh))
            s = st.get('stroke') or {}
            stroke = ''
            if s.get('type') == 'solid' and s.get('width', 0) > 0:
                c, a = self.col(s.get('color'))
                stroke = f' stroke="{c}" stroke-width="{s["width"]}"'
                if a < 1:
                    stroke += f' stroke-opacity="{a:.3f}"'
                if s.get('dash'):
                    stroke += f' stroke-dasharray="{",".join(map(str, s["dash"]))}"'
                if s.get('cap'):
                    stroke += f' stroke-linecap="{s["cap"]}"'
            filt = ''
            for fx in st.get('filters') or []:
                if fx.get('type') == 'dropShadow' and fx.get('visible', True) is not False:
                    p = (fx.get('params') or {}).get('dropShadows') or []
                    if not p:
                        continue
                    p = p[0]; c, a = self.col(p.get('color')); i = self.nid()
                    self.defs.append(f'<filter id="{i}" x="-20%" y="-20%" width="140%" height="160%"><feDropShadow dx="{p.get("dx", 0)}" '
                                     f'dy="{p.get("dy", 0)}" stdDeviation="{p.get("r", 0) / 2}" flood-color="{c}" flood-opacity="{a:.3f}"/></filter>')
                    filt = f' filter="url(#{i})"'
            return f'<g{self.tf(n)}{opa}{bl}{filt}>' + self.shape_el(sh, f' fill="{fill}"{fop}{stroke}') + '</g>'
        if t == 'text':
            return f'<g{self.tf(n)}{opa}>' + self.text(n) + '</g>'
        return ''

    def svg(self, tree, ab):
        self.defs = []
        a = tree['children'][0]
        bg = self.paint((a.get('style') or {}).get('fill'), (0, 0, 1, 1))[0]
        body = ''.join(self.node(c) for c in a['artboard']['children'])
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{ab["w"]}" height="{ab["h"]}" viewBox="0 0 {ab["w"]} {ab["h"]}">'
                f'<defs>{"".join(self.defs)}</defs><rect width="100%" height="100%" fill="{bg if bg != "none" else "#fff"}"/>'
                f'<g transform="translate({-ab["x"]},{-ab["y"]})">{body}</g></svg>')


def safe(name):
    return re.sub(r'[\\/:*?"<>|\s]+', '_', name).strip('_') or 'artboard'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('xd'); ap.add_argument('--out', required=True)
    ap.add_argument('--ab', action='append', help='アートボード名（複数可、省略時は全部）')
    ap.add_argument('--scale', type=float, default=1)
    ap.add_argument('--slice', type=int, default=0, help='縦 N px（CSS px）ごとに分割して <名前>/ に保存')
    ap.add_argument('--no-clip', action='store_true', help='マスクグループのクリップを無視（クリップで中身が消える場合の確認用）')
    a = ap.parse_args()
    root, abs_, idx = _xd.load(a.xd)
    os.makedirs(a.out, exist_ok=True)
    targets = [(p, v) for p, v in abs_.items() if not a.ab or v['name'] in a.ab]
    if a.ab:
        miss = set(a.ab) - {v['name'] for _, v in targets}
        if miss:
            print('見つからないアートボード:', ', '.join(miss), '（--list は xdspec.py design.xd --list）'); sys.exit(1)
    from playwright.sync_api import sync_playwright
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    with sync_playwright() as pw:
        try:
            b = pw.chromium.launch(channel='chrome')
        except Exception:
            b = pw.chromium.launch()
        for path, ab in targets:
            r = R(root, a.no_clip)
            svg = r.svg(_xd.artboard_tree(root, path, idx), ab)
            name = safe(ab['name'])
            sp = os.path.join(a.out, name + '.svg'); open(sp, 'w').write(svg)
            w, h = int(round(ab['w'])), int(round(ab['h']))
            pg = b.new_page(viewport={'width': w, 'height': h}, device_scale_factor=a.scale)
            pg.goto('file://' + os.path.abspath(sp)); pg.wait_for_timeout(500)
            pp = os.path.join(a.out, name + '.png'); pg.screenshot(path=pp); pg.close()
            msg = f'{ab["name"]}: {w}x{h} → {pp}'
            if r.pua:
                msg += f'  ※アイコンフォント文字 {r.pua} 個を ● で代用（実装はアイコンフォントで）'
            print(msg)
            if a.slice:
                im = Image.open(pp); d = os.path.join(a.out, name); os.makedirs(d, exist_ok=True)
                step = int(a.slice * a.scale)
                for k, y in enumerate(range(0, im.height, step)):
                    im.crop((0, y, im.width, min(im.height, y + step))).save(os.path.join(d, f'{name}_{k:02d}.png'))
        b.close()


if __name__ == '__main__':
    main()
