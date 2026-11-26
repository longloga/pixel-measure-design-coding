"""Adobe XD（.xd）読み込みの共通処理: 展開・アートボード一覧・シンボル（syncRef）の解決・テキストの範囲補正。

xdspec.py / xdrender.py から使う。
- アートボード名が重複する場合（PC と SP が同名など）は「名前_幅」に自動で改名し、警告を出す。
- syncRef（シンボルのインスタンス）: syncSourceGuid（マスター。id のほか syncRef の guid も索引）の transform / style を使い、
  インスタンス側に group.children があれば中身だけを上書きする。子を持たない syncRef はマスターをそのまま描く。
- アートボード直下の transform はペーストボード基準の絶対座標 → アートボードの x, y を引いて使う。
- rangedStyles の長さ合計が rawText より短いテキスト（シンボルで文言だけ上書きした場合に起きる）は、
  最後の範囲を末尾まで延ばす（延ばさないと文言が途中で切れる）。
"""
import json, os, glob, tempfile, zipfile


def extract(xd):
    tmp = tempfile.mkdtemp(prefix='xd_')
    zipfile.ZipFile(xd).extractall(tmp)
    return tmp


def artboards(root):
    """{path: {name, x, y, w, h}}。重複名は「名前_幅」（それでも重複なら連番）に改名。"""
    man = json.load(open(os.path.join(root, 'manifest')))
    out = {}

    def mw(n):
        for c in n.get('children', []) or []:
            b = c.get('uxdesign#bounds')
            if b and c.get('path', '').startswith('artboard-'):
                out[c['path']] = dict(name=c.get('name'), x=b['x'], y=b['y'], w=b['width'], h=b['height'])
            mw(c)
    mw(man)
    seen = {}
    for v in out.values():
        seen.setdefault(v['name'], []).append(v)
    for name, vs in seen.items():
        if len(vs) < 2:
            continue
        used = set()
        for v in vs:
            nn = f"{name}_{int(v['w'])}"
            k = 2
            while nn in used:
                nn = f"{name}_{int(v['w'])}_{k}"; k += 1
            used.add(nn)
            print(f"警告: アートボード名の重複「{name}」→「{nn}」に改名（{int(v['w'])}x{int(v['h'])}）")
            v['name'] = nn
    return out


def build_index(root):
    idx = {}

    def walk(n):
        if isinstance(n, dict):
            if 'id' in n and isinstance(n.get('type'), str):
                idx.setdefault(n['id'], n)
            if n.get('type') == 'syncRef' and 'guid' in n:
                idx.setdefault(n['guid'], n)
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)
    res = os.path.join(root, 'resources', 'graphics', 'graphicContent.agc')
    if os.path.exists(res):
        walk(json.load(open(res)))
    for f in glob.glob(os.path.join(root, 'artwork', '*', 'graphics', 'graphicContent.agc')):
        walk(json.load(open(f)))
    return idx


def fix_ranges(n):
    """rangedStyles の合計長を rawText に合わせる（テキストノードを直接書き換える）。"""
    if n.get('type') != 'text':
        return n
    raw = (n.get('text') or {}).get('rawText', '')
    ux = n.get('meta', {}).get('ux', {})
    rs = ux.get('rangedStyles') or []
    if rs:
        total = sum(r.get('length', 0) for r in rs)
        if total < len(raw):
            rs = [dict(r) for r in rs]
            rs[-1]['length'] += len(raw) - total
            n = dict(n, meta=dict(n.get('meta', {}), ux=dict(ux, rangedStyles=rs)))
    return n


def resolve(n, idx, d=0):
    """syncRef を展開したノードツリーを返す（元データは変更しない）。"""
    if d > 60:
        return n
    if isinstance(n, list):
        return [resolve(c, idx, d + 1) for c in n]
    if not isinstance(n, dict):
        return n
    if n.get('type') == 'syncRef':
        src = idx.get(n.get('syncSourceGuid'))
        kids = (n.get('group') or {}).get('children')
        if kids:
            m = dict(src) if src is not None and src.get('type') == 'group' else {'type': 'group'}
            m['group'] = {'children': kids}
            if n.get('transform'):
                m['transform'] = n['transform']
            n = m
        elif src is not None:
            n = dict(src, transform=n['transform']) if n.get('transform') else src
        else:
            return n
        return resolve(n, idx, d + 1)
    n = fix_ranges(n)
    return {k: (resolve(v, idx, d + 1) if k in ('children', 'group', 'artboard') else v) for k, v in n.items()}


def load(xd):
    """(root, artboards, index) を返す。"""
    root = extract(xd)
    return root, artboards(root), build_index(root)


def artboard_tree(root, path, idx):
    g = json.load(open(os.path.join(root, 'artwork', path, 'graphics', 'graphicContent.agc')))
    return resolve(g, idx)
