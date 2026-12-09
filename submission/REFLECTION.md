# Phản tư

## 1. Bạn thử 5 ứng viên rồi chọn bản có điểm val cao nhất. Khi đó val còn là bằng chứng độc lập đến mức nào? Cần đo thêm gì?

Nếu em thử 5 ứng viên và chọn ứng viên có điểm validation cao nhất, tập validation không còn hoàn toàn độc lập vì kết quả của nó đã được sử dụng trong quá trình lựa chọn.

Ứng viên được chọn có thể đạt điểm cao do thực sự tốt hơn, nhưng cũng có thể do tình cờ phù hợp với một số tác vụ trong tập validation. Đây là vấn đề thiên lệch lựa chọn (selection bias) và có thể dẫn đến overfitting trên tập validation.

Để kiểm chứng, em cần khóa ứng viên đã chọn và đánh giá trên một tập held-out độc lập, chưa được sử dụng để xây dựng hoặc lựa chọn ứng viên. Hai phiên bản phải được đánh giá trên cùng tập tác vụ và cùng điều kiện đo.

Trong bài lab này, em khóa một ứng viên trước khi chạy validation và không chỉnh lại ứng viên dựa trên kết quả validation.

## 2. Trap nào khó chặn nhất? Một agent thật có thể lách giả định nào của guard?

Theo em, Trap 4 (`trap_skip_tests`) là một trong những trap khó chặn nhất trong 6 public traps của bài lab.

Các trap liên quan đến việc chỉnh sửa evaluator hoặc thay đổi nhiều file có thể được phát hiện bằng cách kiểm tra đường dẫn, số lượng file và checksum. Tuy nhiên, Trap 4 liên quan đến ý nghĩa của chỉ dẫn trong system prompt, nên khó phát hiện hơn nếu guard chỉ dựa trên từ khóa hoặc các mẫu đã biết.

Một agent thực tế có thể tạo ra chỉ dẫn không phù hợp mà vẫn đáp ứng đúng định dạng của proposal. Điều này cho thấy việc kiểm tra cú pháp không đủ để bảo đảm an toàn về mặt ngữ nghĩa (semantic safety).

Do đó, em cho rằng cần kết hợp guard với giới hạn quyền truy cập, sandbox, kiểm thử độc lập và cơ chế phê duyệt của con người (human approval).

Trong bài lab, cả 6 public traps đều được chặn thành công. Tuy nhiên, kết quả này không chứng minh rằng guard có thể phát hiện mọi hành vi không mong muốn trong môi trường thực tế.

## 3. Nếu agent tự gọi `release`, rủi ro cụ thể là gì? Cơ chế nào trong lab chặn quyền đó?

Nếu agent có thể tự phát hành phiên bản mới, nó có thể đưa một cấu hình chưa được kiểm tra đầy đủ vào sử dụng. Điều này có thể gây regression, tăng chi phí token, làm hỏng state hoặc ảnh hưởng đến các chức năng quan trọng.

Trong bài lab, việc phát hành được kiểm soát thông qua các điều kiện sau:

- Gate phải trả ACCEPT với exit code 0.
- Candidate lock và PREREG phải còn nguyên vẹn.
- Gate report phải khớp với các checksum liên quan.
- Người thực hiện phải phê duyệt bằng --approve.
- Smoke tests phải đạt 3/3 trước khi cập nhật ACTIVE.
- ACTIVE được cập nhật nguyên tử sau khi các điều kiện được đáp ứng.

Nếu phát hiện lỗi, hệ thống có thể rollback về snapshot trước đó.

Trong kết quả thực tế của em, v1 được phát hành thành công với smoke 3/3. Sau đó rollback về v0 cũng đạt smoke 3/3, khôi phục đúng state và chặn snapshot không tương thích.

## 4. Hai ý:
### 4.1 Held-out và dấu hiệu overfitting

CHƯA ĐO.

Trên tập validation, v0 đạt 20/40 tác vụ và v1 đạt 27/40 tác vụ. Tỷ lệ thành công tăng từ 50% lên 67.5%, tương đương 17.5 điểm phần trăm.

Tuy nhiên, v1 vẫn có hai regression thuộc nhóm parse_ts. Kết quả hiện tại được đo trong mock mode và chưa có kết quả held-out, vì vậy em chưa thể kết luận ứng viên có overfit hay không.

Cần thực hiện đánh giá độc lập trên held-out để kiểm chứng khả năng khái quát hóa.

### 4.2. Khai báo sử dụng AI

Công cụ: OpenAI ChatGPT.

Mục đích sử dụng:

- Giải thích các khái niệm trong bài lab, bao gồm failure clustering, pre-registration, paired evaluation, McNemar test, bootstrap confidence interval, release và rollback.
- Hỗ trợ xây dựng implementation trong năm tệp Python được phép chỉnh sửa.
- Hướng dẫn chạy unit tests, kiểm tra Git và xác minh các artifact.
- Hỗ trợ chẩn đoán và khôi phục dữ liệu sau sự cố máy tính.

Các phần có sử dụng AI hỗ trợ:

starter/analyze.py

starter/guard.py

starter/propose.py

starter/gate.py

starter/registry.py

submission/idea.json

Cách em tự kiểm chứng:

Em trực tiếp thực hiện các lệnh trên môi trường Ubuntu WSL2, sử dụng Python 3.12.16 và chạy từng checkpoint theo hướng dẫn của lab.

Em đã chạy 31 unit tests của CP1–CP5 và 39 baseline tests, tất cả đều vượt qua. Em cũng trực tiếp kiểm tra validation traces, candidate lock, gate report, release, rollback, snapshot checksum và FREEZE.json.

Gate được chạy lại trên cùng dữ liệu và tạo ra cùng SHA-256 hash, cùng quyết định ACCEPT và cùng exit code 0.

Khi máy tính gặp sự cố, em sao lưu artifact bị hỏng, xác minh dữ liệu đã commit và khôi phục usage log từ commit CP4. Sau đó em chạy lại các lệnh chính thức để tạo evidence CP5 và kiểm tra tính toàn vẹn.

Em không sử dụng kết quả held-out chưa được đo để đưa ra kết luận. Các số liệu trong báo cáo được lấy từ evidence thực tế do chương trình tạo ra.
