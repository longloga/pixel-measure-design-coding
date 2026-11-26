# Profile dự án: RITA WORKS r4-template (mirahos / nuweb)

Áp dụng khi project dựa trên r4-template (`data/themes/<案件名>/`, `sass/import.scss`, `regulation.html`, `parts.html`).
Gộp từ bộ prompt coding nội bộ (プロジェクト解析 / デザイン解析 / 実装 / 共通ルール / Figma 版). Project khác: bỏ qua file
này, dùng quy ước của project đó. **Ưu tiên: CLAUDE.md / memory của project > file này > mặc định của skill.**

## 1. Thứ tự ưu tiên khi xung đột

1. Tái hiện số liệu & hình thức của design (px, màu, line-height, letter-spacing, khoảng cách, vị trí).
2. Dùng lại component / class chung có sẵn.
3. Quy tắc ghi chép (utility khoảng cách, đặt tên…).

1 xung đột với 2/3 → theo 1: utility khoảng cách không đúng giá trị thì **không làm tròn cho khớp utility**, ghi thẳng giá trị
vào `style.scss`; class có sẵn làm đổi hình thức thì không dùng. Mọi chỗ xung đột liệt kê ở giai đoạn ② (câu hỏi) và báo cáo cuối.

## 2. File & vị trí viết code

| Nội dung | Viết ở đâu |
|---|---|
| CSS riêng của trang | `sass/style/_style.scss` (thêm vào cuối, có đề mục `// ----` theo trang). **Không** tạo file SCSS theo trang (`_top.scss`…), **không** tạo class bọc phạm vi trang (`.regulation-page`, `.xxx-page`), không tạo utility khoảng cách riêng. Cần file mới → hỏi trước (L-FLOW-04). |
| Header / footer / slide menu / KV / khoảng cách `main` | `common/_layout.scss`, đúng block đã có (không tạo block mới ở chỗ khác, không lồng dưới `body.top`). |
| Part dùng lại (box, button, anchor-box, table, list, blockquote, pagination, news-list) | `common/_common.scss` / `_button.scss` / `_list.scss` / `_table.scss`. |
| `@keyframes` | Chỉ ở `common/_animation.scss` (file chỉ chứa keyframes). |
| Ảnh nền CSS | `data/themes/<案件>/img/`, tham chiếu `../img/…`. |
| Ảnh `<img>` dùng chung (logo header/footer) | `data/media/<案件>/layout/header/`, `layout/footer/`. |
| Ảnh riêng trang | `data/media/<案件>/page/<tên file HTML>/` (trang top: `index/`, không phải `top/`). |

- KV: `div.key-visual` ngay sau header (ngoài `main`), biến thể trang bằng modifier (`.key-visual.-top`). Nếu KV chứa `<h1>` thì
  skip-link sẽ nhảy qua h1 (L-HTML-08) → hỏi người dùng cách xử lý trước khi code.
- `.container` không gắn thêm class hay `style`.
- HTML trang con: copy nguyên skeleton (head / header / slide menu / footer / script) của trang đã có, chỉ đổi phần `<main>`;
  giữ các comment CMS (`@page_content`, `@block(...)`).

## 3. Component chung: ghi đè trực tiếp, không đánh số mới

- `regulation.html` là "chuẩn" của part chung. Part cùng vai trò với class có sẵn (box01/02/03, button01/02/03, anchor-box,
  num-list, table01/02, pagination…) → **ghi đè class đó**, không thêm `box04` / `button05`. Ghi đè ảnh hưởng toàn site → nêu phạm vi
  ảnh hưởng và xin xác nhận 1 lần trước khi sửa (đây là 1 trong số ít điểm vẫn dừng hỏi khi chạy một mạch).
- Chỉ thêm class mới khi thật sự chưa có part tương ứng. Modifier chỉ khi design có biến thể rõ ràng (`num-list.-large`, `h2.-noline`).
- `cms-ullist` (list chuẩn của editor CMS) và `dot-list` luôn cùng style.
- Class dùng ở nhiều nơi (`center-text`, `btn-list`, `button01`, `h2.top`…) → **không sửa class gốc**; chỉ 1 chỗ khác design thì
  thêm class riêng cho chỗ đó (`btn-inset-sp`, `impact-btn-list`). Không chắc là part chung hay part riêng → `grep` nơi dùng, hỏi ở ②.
- Regulation: cùng 1 nút vẽ nhiều màu đứng cạnh nhau = thường là demo trạng thái hover → đặt 1 nút, làm màu kia bằng `:hover`
  (chỉ áp dụng cho nút, chỉ ở regulation).
- Thẻ do editor CMS xuất (`blockquote`…) chỉnh ở chỗ base đã định nghĩa (`base/_cms.scss`), không thêm class (L-CSS-21).

## 4. Theo loại trang

- Biến font / màu (`_variable.scss`, `_settings.scss`) luôn kiểm tra và bổ sung cái design cần, dù đang làm trang nào.
- Đã có regulation → trang top / trang con tận dụng tối đa part của regulation, không tạo part cùng vai trò (nhất là trang con).
- Chưa có regulation → code theo quy tắc chung, nhưng part có khả năng thành part chung (box, button) đặt tên / cấu trúc tổng quát.
- Đã có trang top mà giờ làm regulation → so từng part regulation với top: giống hệt thì lấy code top làm chuẩn, chuyển class đó
  vào regulation; khác mới định nghĩa mới. Khó phán đoán → hỏi ở ②.
- Header / slide menu / footer là part chung toàn site: chưa có thì code cùng trang đang làm (trang top thì luôn code);
  đã có thì dùng nguyên. Khi tạo mới / sửa → cập nhật HTML của **mọi** trang đã có (liệt kê file trước khi sửa), gồm markup,
  class, hành vi JS (hamburger, `body.open`).

## 5. Đặt tên, HTML, link

- Class: tối đa 2 từ nối gạch (`case-head`, `xl-txt`), không BEM `__`; 3 từ chỉ khi bắt buộc (L-CSS-06). Element 1 từ.
- `h2/h3/h4` không gắn class; chỉ modifier ngắn khi cần đổi trạng thái (`-noline`).
- Ẩn/hiện theo màn hình: dùng `.pc/.tb/.sp/.xs` có sẵn (L-RESP-03).
- flex: dùng `@include flex(...)`, không viết `display:flex` trực tiếp. Ưu tiên flex/grid, không lạm dụng `position`.
- line-height không đơn vị; letter-spacing đổi sang em (lấy từ cột `ls` của spec).
- `<a>` không chứa block; hiệu ứng hover cả thẻ dùng `.hover-all` (kèm text link có nghĩa cho SEO). `<a>` / `<button>` không có chữ
  hiển thị (overlay, mở modal) phải có `aria-label`.
- h1 / KV không trộn Nhật–Anh trong 1 heading: chữ Anh để ngoài heading, `<p lang="en">`.
- Breadcrumb: `<ol>` theo `parts.html`. Tin tức: `<article>`, tiêu đề là heading có `class="heading-news"`, style ở `_list.scss`,
  cùng hình thức với trang con thì dùng lại `news-list`.
- `ul > p` cấm; không thêm `div` thừa.
- `<img>`: không `style`, khớp khung cha dùng `.ofi`; `alt` luôn có (trang trí `alt=""`).
- Bảng nhiều cột: cân nhắc `nodrop-table` / `js-scrollable` cho SP.

## 6. Khoảng cách

- Dùng utility có sẵn: `.mb{n}/.mt{n}/.pt{n}/.pb{n}` (spaceloop), `.owl{n}` / `.owl-lg|md|rg|sm|xs` (owl / owl-spacing) — trong
  `[class*="owl-"]` khoảng cách trước/sau heading đã tự chỉnh.
- Giá trị không có trong utility → viết thẳng giá trị vào `style.scss` (không làm tròn).
- Không thêm `pt/pb` lên `l-main`; chỉnh bằng phía nội dung.
- Sau khi code: rà class khoảng cách thừa / bị triệt tiêu bởi margin khác.
- (Prompt cũ yêu cầu "chỉ dùng margin-bottom". Nếu project đã có quy tắc tự động kiểu `* + h2 { margin-top }` hoặc owl thì theo
  project; component mới viết hướng margin-bottom khi không đụng quy tắc tự động.)

## 7. Responsive

- Breakpoint đọc từ `global/setting/_settings.scss` (`$screen-tb`, `$screen-sp`, `$screen-xs`) — không tự đặt 1200/768/480
  nếu project khác.
- Làm PC trước, xong PC mới làm SP (cùng lượt khi chạy một mạch; người dùng yêu cầu duyệt PC trước thì chờ). Khi làm SP: **không sửa dòng nào của PC**, chỉ viết trong
  `@media only screen and (max-width: $screen-tb) {}` (và `$screen-sp/$screen-xs` khi cần); chú ý specificity (L-RESP-02).
- Không có design SP: responsive tự nhiên từ PC, chủ yếu 1 breakpoint `$screen-tb`; không tràn ngang; chữ không vỡ; vùng chạm đủ.
- XS chỉ thêm style khi: chữ 2 dòng → 3 dòng, chữ nút bị gãy, card chật, hàng ngang vỡ, icon/ảnh quá nhỏ. Không thu chữ cực nhỏ
  chỉ để vừa XS.
- `rem()` ở TB/SP phải override bằng `rem-tb()` (L-CSS-14).

## 8. Ảnh

- Có file nguồn: xuất từ XD/Figma (ẩn layer chữ đè trước khi xuất — L-IMG-05). Figma MCP tải lỗi → xin file `.fig`, dùng
  `figassets.py` lấy từ `images/`. XD: ảnh nằm ở `resources/<uid>` trong file .xd (uid ở `pattern.meta.ux.uid`).
- **Ảnh mới: lập danh sách (tên file, nơi đặt, định dạng, kích thước @2x)** — chạy một mạch thì xuất luôn và đưa danh sách vào báo
  cáo; người dùng yêu cầu duyệt trước thì chờ. Không bao giờ ghi đè file đã có.
- Xuất @2x kích thước hiển thị. Icon: PNG cắt sát hình (không viền trong suốt thừa), kiểm tra sau khi xuất. Icon font (Font
  Awesome…) giữ là icon font, không xuất ảnh.
- Dùng lại ảnh đã có (logo header/footer, icon chung), không xuất lại.
- Luôn xem nội dung ảnh trước khi dùng: gradient trang trí, banner có chữ in sẵn, bộ icon (SDGs…) không phải ảnh nội dung.
- Tên file: gạch dưới, theo quy ước project (L-IMG-04).

## 9. Font (bắt buộc mỗi lần, mọi loại trang)

1. `fonts.py spec.json --project . --theme data/themes/<案件>` → bảng font / weight / số ký tự / nơi dùng / Google Fonts có hay không.
2. Font base = font dùng nhiều nhất ở cỡ chữ nội dung; khó phân định → hỏi.
3. Font không có trên Google Fonts (Hiragino, Adobe Fonts, 筑紫…) → **không tự thay**, hỏi font thay thế / cách load.
4. HTML: gộp thành 1 `<link>` (chỉ weight dùng, `display=swap`, có preconnect) trong `<head>` của **mọi** HTML; đã có thì cập nhật,
   không trùng.
5. `_settings.scss`: thêm font base lên đầu `$base-font`, giữ các font cũ phía sau.
6. `_variable.scss` (khối `// 文字フォント`): mỗi font 1 biến `$f-xxx: "Tên font", sans-serif|serif;` — không dùng `$base-font`.

## 10. Comment trong code

- Không viết comment giải thích (vì sao viết thế này, đoạn này làm gì) trong HTML / SCSS.
- Cho phép comment cấu trúc theo đúng định dạng đang có trong file (`// --------------------------------------------------`
  + tên section).
- Ngoại lệ: `common/_animation.scss` — mỗi `@keyframes` 1 dòng: hiệu ứng gì + URL tham khảo nếu có.
- (Lý do cho số đo / bù lệch thì ghi vào báo cáo, không ghi vào code.)

## 11. Animation

- Có video tham khảo → khớp thứ tự, thời điểm (delay, duration), easing, điều kiện kích hoạt (load / cuộn vào / hover).
- Không có video → xem Smart Animate / annotation trong Figma; không có nữa → theo animation cùng loại đã có trong site; vẫn
  không có → hỏi ở ②.
- Video và layer Figma mâu thuẫn: độ rộng màn hình có trong video (thường PC) theo video; độ rộng không có (thường SP) theo Figma.
- Mọi animation (AOS / CSS) phải có `@media (prefers-reduced-motion: reduce)` tắt animation/transition (hoặc rút duration rất ngắn).
- Sau khi làm: quay màn hình nếu được và so với video.

## 12. JS

- jQuery; module/plugin có sẵn trước (`js/module/*.js`, `js/plugin/*`) — L-JS-04. Slider: xác nhận loop / autoplay / centerMode
  trước khi init (L-JS-01).

## 13. Định dạng báo cáo cuối (giai đoạn ⑤)

```
## ディレクトリ構成   — file đã thêm/sửa (đường dẫn)
## テーマ名            — data/themes/<案件名>
## HTML構成            — file HTML và phần tử đã thêm/sửa
## SCSS構成            — file SCSS, class / mixin đã thêm hoặc ghi đè
```
Kèm: bảng đối chiếu (xdcmp `--table` + textpos/xdpos) các mục đã xác nhận khớp; component chung đã ghi đè + phạm vi ảnh hưởng
(trang nào bị ảnh hưởng); part đã dùng chung/gộp với regulation/top; điểm đã phải tự phán đoán và việc cần xem xét sau;
header/slide menu/footer có sửa thì danh sách trang đã cập nhật.
