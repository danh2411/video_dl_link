# Video Downloader

<p align="center">
  <img src="https://img.shields.io/badge/platform-Windows%2010%2F11-0078D4?logo=windows&logoColor=white" alt="Windows">
  <img src="https://img.shields.io/badge/license-MIT-green" alt="License">
</p>

<p align="center">
  Tool tải video từ nhiều nguồn với giao diện hiện đại.<br>
  Hỗ trợ <b>TikTok</b> · <b>Facebook</b> · <b>YouTube</b> và hàng nghìn trang khác.
</p>

---

## Tính năng

- Giao diện hiện đại, dark theme
- Hỗ trợ nhiều nguồn video phổ biến
- Dán nhiều link cùng lúc
- Dán nhanh từ clipboard
- Tự động lưu vào thư mục Downloads
- Tùy chọn chỉ tải âm thanh (MP3)
- Đóng gói thành file `.exe` portable

## Tải về

**[⬇ Tải video_dl_gui.exe](https://github.com/danh2411/video_dl_link/releases/latest/download/video_dl_gui.exe)** (bản mới nhất, không cần cài đặt)

Các phiên bản khác và nội dung thay đổi: [trang Releases](https://github.com/danh2411/video_dl_link/releases).

> File chưa được ký số nên Windows SmartScreen có thể hiện cảnh báo khi mở lần đầu.

## Sử dụng

1. Tải và mở **video_dl_gui.exe**
2. **Dán link** video vào ô text (mỗi dòng 1 link)
3. Chọn thư mục lưu (mặc định: Downloads)
4. Nhấn **Tải video**

## Cài đặt từ source

```bash
git clone https://github.com/danh2411/video_dl_link.git
cd video_dl_link
pip install -r requirements.txt
python video_dl_gui.py
```

## Build .exe

```bash
pip install pyinstaller
pyinstaller --onefile --noconsole --name video_dl_gui video_dl_gui.py
```

## Yêu cầu

- Windows 10 / 11
- **ffmpeg** *(tùy chọn)* — cần khi tải MP3

## License

MIT
