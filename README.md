# Video Downloader

<p align="center">
  <img src="https://img.shields.io/badge/python-3.10+-blue?logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/platform-Windows%2010%2F11-0078D4?logo=windows&logoColor=white" alt="Windows">
  <img src="https://img.shields.io/badge/UI-PyWebView-6366f1" alt="PyWebView">
  <img src="https://img.shields.io/badge/license-MIT-green" alt="License">
</p>

<p align="center">
  Tool tải video từ nhiều nguồn với giao diện hiện đại.<br>
  Hỗ trợ <b>TikTok</b> · <b>Facebook</b> · <b>YouTube</b> · <b>Tuổi Trẻ Online</b> và hàng nghìn trang khác.
</p>

---

## Screenshots

| Giao diện chính | Đang tải |
|:---:|:---:|
| ![Main](docs/main.png) | ![Downloading](docs/downloading.png) |

## Tính năng

- **Giao diện web hiện đại** — Dark theme gradient, HTML/CSS/JS bọc trong PyWebView
- **Đa nguồn** — TikTok, Facebook, YouTube, Tuổi Trẻ Online, Instagram, Twitter/X, và [hàng nghìn trang khác](https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md) qua yt-dlp
- **Tuổi Trẻ Online** — Trích xuất trực tiếp video từ CDN, không cần đăng nhập
- **Tải hàng loạt** — Dán nhiều link cùng lúc, mỗi dòng 1 link
- **Clipboard paste** — Nhấn nút dán nhanh từ clipboard
- **Auto Downloads** — Tự động phát hiện thư mục Downloads trên mọi máy Windows (Shell API + Registry fallback)
- **Chỉ tải âm thanh** — Tùy chọn trích xuất MP3 (cần ffmpeg)
- **Đóng gói .exe** — Build thành file .exe portable, không cần cài Python

## Cài đặt

### Từ source

```bash
git clone https://github.com/danh2411/video_dl_link.git
cd video_dl_link
pip install -r requirements.txt
```

### Chạy

```bash
python video_dl_gui.py
```

## Build .exe

```bash
pip install pyinstaller
pyinstaller --onefile --noconsole --name video_dl_gui video_dl_gui.py
```

File .exe sẽ nằm trong thư mục `dist/`. Copy ra Desktop hoặc nơi nào tiện dùng.

## Cấu trúc project

```
video_dl_link/
├── video_dl_gui.py      # Source chính (backend + frontend)
├── requirements.txt     # Dependencies
├── .gitignore
└── README.md
```

## Công nghệ

| Thành phần | Công nghệ |
|---|---|
| Backend | Python 3.10+ |
| Frontend | HTML / CSS / JavaScript |
| UI Framework | [PyWebView](https://pywebview.flowrl.com/) (Edge WebView2) |
| Download Engine | [yt-dlp](https://github.com/yt-dlp/yt-dlp) |
| HTTP Client | [requests](https://docs.python-requests.org/) |
| Đóng gói | [PyInstaller](https://pyinstaller.org/) |

## Yêu cầu hệ thống

- **OS:** Windows 10 / 11
- **Python:** 3.10 trở lên
- **ffmpeg** *(tùy chọn)* — cần cho:
  - Merge video + audio khi trang chỉ cung cấp riêng lẻ
  - Chuyển đổi sang MP3

> **Cài ffmpeg nhanh:**
> ```bash
> winget install Gyan.FFmpeg
> ```

## Cách hoạt động

1. **Dán link** vào ô text (hỗ trợ nhiều link, mỗi dòng 1 link)
2. Chọn **thư mục lưu** (mặc định: Downloads)
3. Nhấn **Tải video**
4. Tool tự nhận diện nguồn:
   - Tuổi Trẻ → trích xuất CDN URL trực tiếp
   - Các trang khác → yt-dlp generic extractor

## License

MIT
