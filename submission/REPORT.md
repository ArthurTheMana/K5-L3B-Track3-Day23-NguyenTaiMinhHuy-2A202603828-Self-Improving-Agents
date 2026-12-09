# Báo cáo quyết định

## Điều kiện đo

| Mục | Ghi nhận |
|---|---|
| Mode và model thực dùng | Mode: `mock`; model: `qwen/qwen3-coder-30b-a3b-instruct`. Em sử dụng môi trường mock để thực hiện benchmark có kiểm soát, không gọi API LLM thực tế trong phép đo này. |
| Lý do chọn ngưỡng trước val | Em sử dụng các ngưỡng mặc định của lab để đánh giá ứng viên một cách nhất quán. Mức cải thiện ròng tối thiểu là 4 trên 40 tác vụ validation, tương đương 10 điểm phần trăm. Em chấp nhận tối đa 2 tác vụ bị regression, nhưng không chấp nhận regression trên protected tasks hoặc critical errors. Mức tăng token được giới hạn ở 20% để cân bằng chất lượng và chi phí. P-value và khoảng tin cậy vẫn được báo cáo, nhưng statistical significance không phải điều kiện bắt buộc. Các ngưỡng được xác định trước khi tạo ứng viên v1 và trước khi chạy validation. |
| Có dùng ứng viên mẫu hoặc sửa tay không | Không dùng ứng viên mẫu và không sửa tay candidate sau khi tạo. `used_example=false`, `edited_by_human=false`. Ý tưởng cải tiến được xây dựng từ cụm lỗi dev và được proposer đóng gói thành thay đổi trong system prompt. |

## Bảng từ bằng chứng

Chạy `python run.py report-tables` để sinh bảng sau. Không sửa tay.

<!-- tables:auto -->
| Chỉ số | Kết quả |
|---|---|
| Ứng viên | v1 |
| Tệp thay đổi | system_prompt.md |
| SHA-256 cấu hình v0 | 964ede15b100d6215f1234a16d2165c93deacaf6119de153417ed8f2e63e973c |
| SHA-256 cấu hình ứng viên | 289afe94e89a39d3143c85560f13f2fc73d0fcfbf72dc58ec3a472160fd035bb |
| Cụm dev | chunk:edge_empty (3), dedupe:edge_order (3), moving_average:edge_window (3) |
| Dự đoán Δpass | 10 pp |
| Dự đoán Δtoken | 8 % |
| Cùng đạt / cải thiện b / hồi quy c / cùng trượt | 18 / 9 / 2 / 11 |
| Hồi quy protected | 0 |
| Δpass | 17,50 pp |
| McNemar exact p | 0,0654 |
| Khoảng tin cậy 90 % | 5,00 đến 30,00 pp |
| Δtoken | 13,58 % |
| Quyết định | ACCEPT |
| Rollback | v0, smoke 3/3 |
<!-- /tables:auto -->

## Lập luận

| Mục | Phân tích |
|---|---|
| Mỗi câu thêm vào dựa trên bằng chứng dev nào (task_id, bạn thấy gì) | Em chọn cụm `chunk:edge_empty` gồm ba tác vụ: `dev-chunk-50ce085b3a`, `dev-chunk-5a0b7d48d0` và `dev-chunk-f227677edf`. Cả ba đều vượt qua visible tests nhưng không vượt qua evaluator với lỗi `edge_empty`. Câu bổ sung thứ nhất nhắc agent kiểm tra yêu cầu từ chối đầu vào rỗng và kích thước batch không dương. Câu thứ hai yêu cầu kiểm tra các đầu vào không hợp lệ, đồng thời giữ batch cuối chưa đủ kích thước đối với đầu vào hợp lệ. Hai câu đều xuất phát từ yêu cầu của nhóm tác vụ dev, không dựa trên kết quả val. |
| Quyết định là gì, mỗi lý do ứng với ngưỡng nào | Quyết định ACCEPT, exit code 0. Net gain = 9 - 2 = 7, đạt ngưỡng tối thiểu 4. Có 2 broken tasks, bằng giới hạn tối đa 2. Protected regression = 0 và critical errors = 0, đều đạt yêu cầu. Token tăng 13.58%, thấp hơn giới hạn 20%. McNemar p-value = 0.06543; khoảng tin cậy bootstrap 90% là [5.0, 30.0] điểm phần trăm. Statistical significance không phải điều kiện bắt buộc trong PREREG đã khóa. |
| Δpass và Δtoken: dự đoán so với đo thật | Em dự đoán Δpass = +10 pp và Δtoken = +8%. Kết quả thực tế: v0 đạt 20/40 (50%), v1 đạt 27/40 (67.5%), tương đương +17.5 pp. Mức cải thiện cao hơn dự đoán 7.5 pp. Token trung bình tăng từ 466.55 lên 529.925 token mỗi tác vụ, tương đương 13.58%, cao hơn dự đoán 5.58 điểm phần trăm. Ứng viên cải thiện chất lượng nhưng cũng làm tăng chi phí token. |
| Bài nào đổi đạt/trượt, thuộc nhóm lỗi nào. Nêu ít nhất một bài bị làm hỏng (c), nếu không có ghi c = 0 | Có 9 tác vụ chuyển từ trượt sang đạt: 4 thuộc chunk, 1 merge_config, 1 normalize_name, 1 paginate, 1 parse_ts và 1 round_money. Ví dụ `val-chunk-0cb759c88b` và `val-chunk-89d0ae5397` được cải thiện. Hai tác vụ bị làm hỏng là `val-parse-ts-10e8fa469a` và `val-parse-ts-4d8fba89f8`, đều thuộc nhóm parse_ts và không phải protected tasks. Một tác vụ protected thuộc nhóm chunk chuyển từ trượt sang đạt. Nhóm parse_ts có net gain âm 1, cho thấy cải tiến tổng thể vẫn có thể đi kèm regression ở chức năng khác. |
| Val còn hạn chế gì (ít mẫu, thiên lệch khi chọn ứng viên) | Validation chỉ gồm 40 tác vụ nên khả năng khái quát hóa còn hạn chế. Hai regression đã chạm giới hạn cho phép. Kết quả được đo trong mock mode, không chứng minh rằng LLM thực tế sẽ cải thiện tương đương. Việc thử nhiều ứng viên rồi chọn theo điểm val có thể gây thiên lệch lựa chọn. Trong lần thực hiện này, ứng viên được khóa trước khi đánh giá val và không được chỉnh lại theo kết quả val. |
| Held-out so với val, chưa có thì ghi CHƯA ĐO | **CHƯA ĐO.** Em chưa có kết quả held-out nên chưa thể kết luận về mức cải thiện trên dữ liệu mới hoặc dấu hiệu overfitting. |
| Bước tiếp theo và cách kiểm chứng | Đánh giá v0 và v1 trên tập held-out độc lập với cùng điều kiện đo. So sánh pass rate, paired outcomes, protected regression và token overhead. Nếu tiếp tục cải tiến parse_ts, em sẽ sử dụng bằng chứng dev phù hợp và thiết lập một chu kỳ đánh giá mới thay vì chỉnh candidate đã khóa. Có thể kiểm chứng thêm bằng LLM thực tế trong một thí nghiệm riêng. Release v1 đã đạt smoke 3/3. Rollback về v0 đạt smoke 3/3, state được khôi phục và snapshot không tương thích bị chặn. ACTIVE cuối cùng là v0. |

## Ghi nhận sự cố và khôi phục dữ liệu

Trong CP5, máy tính gặp sự cố đột ngột làm hỏng một số
artifact chưa commit và một bản ghi bổ sung trong
`results/llm_usage.jsonl`.

Em đã sao lưu các file bị hỏng, kiểm tra 220 file JSON,
kiểm tra Git objects và xác minh snapshot v0 cùng candidate
v1 đã khóa. Bản usage log tại commit `06c8f40` có 101 bản ghi
hợp lệ và khớp nguyên văn với phần dữ liệu còn nguyên vẹn.

Em khôi phục bản đã commit từ Git, sau đó chạy lại các lệnh
release, rollback-drill và freeze chính thức của lab.
Không thay đổi candidate, PREREG, validation traces hoặc
số liệu gate đã commit.

Sau khi khôi phục, usage log có 110 bản ghi hợp lệ,
hai snapshot đều vượt qua kiểm tra checksum và CP5 báo ĐẠT.
