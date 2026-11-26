#!/usr/bin/env python3
"""Figma のローカル保存ファイル（.fig = ZIP）から画像アセットを取り出す。Figma MCP の download_assets 等がネットワーク制限で
失敗するときの代替手段。

  python3 figassets.py design.fig --out figimg/                 # 全画像を拡張子付きで書き出し + 一覧 + 目視用コンタクトシート
  python3 figassets.py design.fig --out figimg/ --min 200       # 長辺 200px 未満（アイコン等）を除外
  python3 figassets.py design.fig --out figimg/ --hash 3f2a… --hash 9b1c…   # imageHash（Figma の imageRef）を指定して取り出す

.fig の images/ フォルダには画像の実データがハッシュ名（拡張子なし）で入っている。ハッシュは Figma の画像塗り
（imageHash / get_design_context の imageRef）と同じ値。
出力: <out>/<ハッシュ先頭12桁>.<拡張子>、<out>/index.tsv（ハッシュ / 種類 / 幅x高さ / バイト数）、<out>/_sheet_NN.png（番号付きサムネイル）。
採用する画像は必ずコンタクトシートで内容を目視確認する（グラデーション素材・文字入りバナー・アイコンセットを写真と誤認しない）。
"""
import argparse, io, os, sys, zipfile

SIG = [(b'\x89PNG', 'png'), (b'\xff\xd8\xff', 'jpg'), (b'GIF8', 'gif'), (b'RIFF', 'webp'), (b'<svg', 'svg'), (b'<?xml', 'svg')]


def kind(data):
    for s, k in SIG:
        if data[:len(s)] == s:
            return k
    return 'bin'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('fig'); ap.add_argument('--out', required=True)
    ap.add_argument('--min', type=int, default=0, help='長辺がこの px 未満の画像を除外')
    ap.add_argument('--hash', action='append', help='取り出す imageHash（前方一致可、複数可）')
    ap.add_argument('--no-sheet', action='store_true')
    a = ap.parse_args()
    try:
        z = zipfile.ZipFile(a.fig)
    except zipfile.BadZipFile:
        print('ZIP ではありません。Figma の「ローカルコピーを保存」で書き出した .fig を使ってください。'); sys.exit(1)
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    names = [n for n in z.namelist() if n.startswith('images/') and not n.endswith('/')]
    if not names:
        print('images/ に画像がありません（埋め込み画像なし）。'); sys.exit(1)
    os.makedirs(a.out, exist_ok=True)
    rows = []
    for n in names:
        h = os.path.basename(n)
        if a.hash and not any(h.startswith(x) for x in a.hash):
            continue
        data = z.read(n); k = kind(data); w = hh = 0
        if k not in ('svg', 'bin'):
            try:
                im = Image.open(io.BytesIO(data)); w, hh = im.size
            except Exception:
                k = 'bin'
        if a.min and k not in ('svg', 'bin') and max(w, hh) < a.min:
            continue
        fn = f'{h[:12]}.{k}'
        open(os.path.join(a.out, fn), 'wb').write(data)
        rows.append((h, k, w, hh, len(data), fn))
    rows.sort(key=lambda r: -(r[2] * r[3]))
    with open(os.path.join(a.out, 'index.tsv'), 'w') as f:
        f.write('no\thash\ttype\tsize\tbytes\tfile\n')
        for i, (h, k, w, hh, b, fn) in enumerate(rows, 1):
            f.write(f'{i}\t{h}\t{k}\t{w}x{hh}\t{b}\t{fn}\n')
    print(f'{len(rows)} 個を {a.out} に書き出し（一覧: index.tsv）')
    for i, (h, k, w, hh, b, fn) in enumerate(rows[:40], 1):
        print(f'{i:3d}  {fn:20s} {k:4s} {w:>5}x{hh:<5} {b // 1024:>6}KB')
    if len(rows) > 40:
        print(f'  … ほか {len(rows) - 40} 個（index.tsv）')
    if a.no_sheet:
        return
    from PIL import ImageDraw
    thumbs = [(i, r) for i, r in enumerate(rows, 1) if r[1] not in ('svg', 'bin')]
    T, C = 200, 5
    for s in range(0, len(thumbs), C * 4):
        part = thumbs[s:s + C * 4]
        sheet = Image.new('RGB', (C * (T + 10), ((len(part) + C - 1) // C) * (T + 30)), 'white')
        d = ImageDraw.Draw(sheet)
        for j, (i, r) in enumerate(part):
            im = Image.open(os.path.join(a.out, r[5])).convert('RGB'); im.thumbnail((T, T))
            x, y = (j % C) * (T + 10), (j // C) * (T + 30)
            sheet.paste(im, (x, y)); d.text((x, y + T + 4), f'#{i} {r[2]}x{r[3]}', fill='black')
        p = os.path.join(a.out, f'_sheet_{s // (C * 4) + 1:02d}.png'); sheet.save(p)
        print('コンタクトシート:', p)


if __name__ == '__main__':
    main()
