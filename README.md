# Agent tìm topic cho website affiliate (đa ngành)

Một bộ cài dùng cho nhiều website, mỗi website một ngành. Mỗi website có một file cấu hình trong `sites/`, có lịch sử và báo cáo riêng.

## Cài đặt

Cần Python 3.11 trở lên. Mở terminal trong thư mục này:

```bash
pip install -r requirements.txt
```

Đặt API key (OpenAI mặc định; đổi sang Claude trong `settings.toml`):

```bash
# Mac / Linux
export OPENAI_API_KEY="key-của-bạn"
# Windows PowerShell
$env:OPENAI_API_KEY="key-của-bạn"
```

## Thêm một website

```bash
python agent.py setup
```

Agent làm lần lượt:

1. Hỏi địa chỉ website.
2. Đọc website: mọi địa chỉ trong sitemap (để biết bạn đã có bài nào) và nội dung của tối đa 40 trang trải đều khắp site.
3. Tự rút ra ngành, độc giả, ngôn ngữ, sản phẩm, loại bài và chương trình affiliate (qua link trên site).
4. Chỉ hỏi những mục nó không rút ra được. Câu trả lời chưa đủ thì nó hỏi lại.
5. Cho bạn xem toàn bộ thông tin. Mục có dấu (*) là agent tự điền, bạn nhập số để sửa.
6. AI hỏi thêm tối đa 3 lượt nếu còn thiếu thông tin để chấm điểm.
7. Lập từ khóa, tìm RSS của các website cùng ngành bạn nhập, thêm Google News và Reddit, thử đọc từng nguồn rồi lưu `sites/<tên>.toml`.

Chạy lại lệnh này cho từng website. Nếu chưa có API key hoặc website chưa mở được, agent vẫn thiết lập được nhưng sẽ hỏi bạn mọi mục.

## Chạy

```bash
python agent.py list                              # các website đã thiết lập
python agent.py run --site TÊN --no-ai --hours 336   # chạy thử miễn phí, chấm bằng từ khóa
python agent.py run --site TÊN --hours 336           # chạy đầy đủ cho một website
python agent.py run                               # chạy cho mọi website
```

Lần đầu nên dùng `--hours 336` (14 ngày) để có đủ tin. Kết quả:

- `reports/<tên>/<ngày>.md`: topic đề xuất, tin đạt điểm, tình trạng nguồn.
- `reports/<tên>/ideas.csv`: danh sách topic cộng dồn, mở bằng Excel hoặc Google Sheets.

Điểm mỗi tin gồm: đúng ngách (40%), tiềm năng affiliate (30%), tiềm năng tìm kiếm (20%), tính thời điểm (10%). Sửa tỷ trọng, ngưỡng điểm, từ khóa và nguồn trong file của từng website.

## Tự chạy mỗi ngày bằng GitHub

1. Tạo repo **private** và đưa toàn bộ thư mục này lên, kể cả `.github` và `sites`.
2. Vào Settings > Secrets and variables > Actions, tạo secret `OPENAI_API_KEY` (hoặc `ANTHROPIC_API_KEY`).
3. Vào tab Actions, chọn "Topic hằng ngày" > Run workflow. Lần đầu nhập `336` vào ô giờ.

Agent chạy khoảng 7:17 sáng giờ Việt Nam cho mọi website trong `sites/`. Lệnh `setup` cần bạn trả lời câu hỏi nên phải chạy trên máy, sau đó đưa file mới trong `sites/` lên repo.

## Lưu ý

- Agent chỉ rút ra những gì website thể hiện. Website mới, ít bài thì nó sẽ hỏi bạn nhiều hơn.
- Điểm "tiềm năng tìm kiếm" là phán đoán của AI, không phải số liệu. Hãy kiểm tra từ khóa bằng công cụ SEO trước khi viết.
- Tin nguồn chỉ là gợi ý. Đọc bài gốc và tự kiểm chứng trước khi viết.
- Không viết "chúng tôi đã thử" nếu chưa dùng sản phẩm, và ghi rõ bài có link affiliate.
- Reddit và Google News có thể chặn máy chủ GitHub. Nguồn lỗi được ghi cuối báo cáo và không làm agent dừng.
- Không ghi API key vào file cấu hình hoặc đưa lên GitHub.

## Kiểm thử

```bash
pip install pytest
pytest
```
