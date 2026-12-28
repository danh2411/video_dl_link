# Video Downloader

Tool tải video từ nhiều nguồn: TikTok, Facebook, YouTube, Tuổi Trẻ Online, v.v.

## Tính năng

- Giao diện web hiện đại (PyWebView + HTML/CSS/JS)
- Hỗ trợ tải từ: TikTok, Facebook, YouTube, Tuổi Trẻ Online và hàng nghìn trang khác
- Dán nhiều link cùng lúc, tải song song
- Tự động phát hiện thư mục Downloads trên mọi máy Windows
- Tùy chọn chỉ tải âm thanh (MP3)
- Dark theme gradient

## Cài đặt

```bash
pip install -r requirements.txt
```

## Chạy

```bash
python video_dl_gui.py
```

## Build .exe

```bash
pip install pyinstaller
pyinstaller --onefile --noconsole --name video_dl_gui video_dl_gui.py
```

File .exe sẽ nằm trong thư mục `dist/`.

## Yêu cầu

- Python 3.10+
- Windows 10/11
- ffmpeg (tùy chọn, cần cho merge video/audio hoặc chuyển MP3)
