# Face Lab cho môn Các công cụ lập trình AI (AI220)

**Vũ Anh Tuấn, ML Engineer.** Phần nhận diện thuộc [đề tài 9 của nhóm](https://github.com/pipuy25/face-attendance-system/blob/ddb83707bb01a9a9a7a8f4dcc8eb5105696acc45/docs/overview.md). Mã này chạy riêng trong thư mục ml. Đặt thư mục ml ở gốc dự án. Không cần PostgreSQL hoặc Docker để chấm phần ML.

## Chạy nhanh trên Windows

Giải nén trước. Nhấp đúp **ml/Chay-demo.cmd** trên máy có Python 3.11 hoặc 3.12. Nếu có uv, trình chạy dùng uv để tạo môi trường Python 3.11. Lần đầu cần mạng để tải thư viện, trọng số và 4 tệp ảnh nghiên cứu (khoảng 136 MB). Cửa sổ trình duyệt mở tại http://127.0.0.1:8765/ khi mô hình sẵn sàng. Giữ cửa sổ lệnh trong lúc thuyết trình. Nhấn Ctrl+C để dừng.

Nếu máy không tải được trọng số tự động, tải [buffalo_sc.zip chính thức](https://github.com/deepinsight/insightface/releases/download/v0.7/buffalo_sc.zip) về ml/.cache/buffalo_sc.zip. Mã kiểm tra SHA-256 trước khi giải nén. Không đóng gói trọng số trong Git. [Điều kiện của InsightFace](https://pypi.org/project/insightface/2.2/) giới hạn trọng số được cung cấp cho nghiên cứu phi thương mại.

## Cách chạy thủ công và tái lập

Chạy lệnh từ thư mục chứa ml. Trên Windows PowerShell có Python 3.11, dùng các lệnh sau nếu chưa chạy trình khởi động.

~~~powershell
py -3.11 -m venv ml/.venv
ml/.venv/Scripts/python.exe -m pip install -r ml/requirements.txt
ml/.venv/Scripts/python.exe -m ml.demo
~~~

Sau khi khởi tạo, mở PowerShell khác tại cùng thư mục.

~~~powershell
$env:RUN_FACE_MODEL="1"
ml/.venv/Scripts/python.exe -m pytest ml/tests -q
ml/.venv/Scripts/python.exe -m ml.evaluate --rounds 10
~~~

Trên Linux dùng Python 3.11, bảo đảm thư viện hệ thống cho OpenCV có sẵn, gồm libGL và libglib. Các lệnh sau minh họa cách chạy.

~~~bash
python3.11 -m venv ml/.venv
source ml/.venv/bin/activate
python -m pip install -r ml/requirements.txt
RUN_FACE_MODEL=1 python -m pytest ml/tests -q
python -m ml.evaluate
python -m ml.demo
~~~

Khi bỏ RUN_FACE_MODEL, pytest chạy 18 ca logic và bỏ qua 9 ca tích hợp. Bộ CI gốc chỉ chạy pytest trong backend. Nhóm có thể thêm bước cài ml/requirements.txt và chạy python -m pytest ml/tests từ thư mục gốc. Để chạy tích hợp trên CI, cần cho phép tải dữ liệu Figshare và trọng số chính thức và đặt RUN_FACE_MODEL=1.

## Nguồn ảnh và quyền riêng tư

Dữ liệu lấy từ [Face Research Lab London Set v5](https://doi.org/10.6084/m9.figshare.5047666.v5), Lisa DeBruine và Benedict Jones (2017), Figshare. [Danh mục NLM](https://datasetcatalog.nlm.nih.gov/dataset?q=0002903640) ghi giấy phép [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) và xác nhận 102 người trưởng thành đã ký đồng ý cho dùng ảnh trong nghiên cứu và minh họa. Mã NV và vai trò khách chỉ phục vụ bài tập.

Khi mở trang, trình chạy lấy các tệp ZIP neutral_front, neutral_left_3quarter, neutral_right_3quarter và smiling_front từ Figshare, kiểm tra SHA-256 và lưu cục bộ trong thư mục bị Git bỏ qua `ml/.cache/london/`. Mã đọc JPEG gốc trong ZIP. Giao diện hiển thị ảnh thu nhỏ. Các lần mở sau có thể dùng bộ nhớ đệm ngoại tuyến. Muốn xóa ảnh, dừng máy chủ và xóa riêng thư mục đó. Không đưa ảnh, ZIP hay vector cá nhân lên GitHub. Kết quả công khai chỉ có số liệu tổng hợp.

## Giao diện Face Lab

Giao diện nền xanh đêm lấy cảm hứng từ [Vision UI Dashboard](https://www.creative-tim.com/product/vision-ui-dashboard-react) và luồng xác nhận của [MYID](https://dribbble.com/shots/26460625-MYID-Face-Recognition-Attendance-Mobile-App-Design). HTML, CSS và JavaScript được viết riêng cho mô-đun này. FastAPI phục vụ các tệp cục bộ, không yêu cầu Node.js, CDN hay tải phông chữ ngoài.

1. Trong **Ảnh người thật**, chọn hàng Khách 4. Bấm ngưỡng 0,10 và 0,70 để xem quyết định thay đổi. Mở mục 3 hồ sơ đăng ký để xem các góc chụp.
2. Vệt sáng khi chọn hàng giúp hướng mắt tới ảnh đang xem. Khi chạy lại hoặc so khớp, khung quét thể hiện trạng thái xử lý. Đây là hiệu ứng giao diện, không phát hiện người thật hoặc chống giả mạo. Bật tùy chọn giảm chuyển động của hệ điều hành để tắt hoạt ảnh.
3. Trong **Ảnh của bạn**, xác nhận sự đồng ý, thêm ảnh bằng tệp hoặc camera, kiểm tra nhãn ảnh cuối rồi bấm **So khớp ảnh cuối**. Bấm dấu × để bỏ từng ảnh. Chuyển về ảnh mẫu, bỏ xác nhận hoặc bấm **Xóa và tắt camera** sẽ dừng camera và bỏ ảnh đã chọn.

## Cách đọc demo

- **Ảnh người thật** dùng 16 ảnh của 7 người đầu theo mã tăng dần. Ba người đầu mỗi người có ba ảnh đăng ký (chính diện, nghiêng trái, nghiêng phải, cùng biểu cảm trung tính). Bảy ảnh cười chính diện dùng để thử, gồm ba người đã đăng ký và bốn khách. Mỗi lần bấm Chạy lại mô hình, máy thực hiện lại suy luận. Thanh trượt áp dụng lại ngưỡng trên các điểm vừa tính.
- **Ảnh của bạn** so khớp với một hồ sơ tạm. Sau khi được người trong ảnh đồng ý, chọn hoặc chụp 3–5 ảnh đăng ký khác nhau rồi thêm 1 ảnh thử riêng ở cuối. Chụp chính diện và hơi nghiêng, đủ sáng, mỗi ảnh một mặt. Kiểm tra thứ tự ảnh, bấm So khớp ảnh cuối. Thử lại bằng nút Xóa và tắt camera. Khi trình duyệt không hỗ trợ camera hãy chọn ảnh JPEG, PNG hoặc WebP. Ảnh được gửi đến máy chủ cục bộ và không được ứng dụng ghi ra đĩa. Chỉ dùng trên máy cá nhân. Chưa có chống giả mạo.
- **results.json** lưu một lần đo trên Windows, Intel Core i5-14600KF, Python 3.11.17. 70 lượt đo là 7 ảnh lặp 10 vòng sau đăng ký. Đo từ trích đặc trưng tới so khớp trên 3 mẫu trong RAM. Không tính HTTP, camera hay CSDL. p50 13,53 ms, p95 40,95 ms, thông lượng tuần tự 54,38 lượt/s. Máy khác có thể cho thời gian khác.
- Tại 0,05 có 3/4 khách bị nhận nhầm. Tại 0,10 có 1/4 khách bị nhận nhầm. Tại 0,70 cả 7 quyết định khớp nhãn. Tại 0,81 có 1/3 người đăng ký bị từ chối. Các ngưỡng minh họa không thay thế hiệu chỉnh trên camera thực tế.

## Đánh giá 1:1 trên 95 người khác

Lệnh `python -m ml.evaluate` thực hiện cả demo 1:N và đánh giá cặp 1:1. Sau khi bỏ 7 người trong demo, mỗi người còn lại có một ảnh trung tính và một ảnh cười chính diện. Sắp mã tăng dần, dùng 47 người đầu để chọn ngưỡng và 48 người cuối để kiểm tra. Trong mỗi tập, so từng ảnh trung tính với tất cả ảnh cười. Mỗi người chỉ thuộc một tập. Không dùng ảnh để huấn luyện lại mô hình.

| FAR mục tiêu trên tập phát triển | Ngưỡng (làm tròn) | FAR kiểm tra | TAR kiểm tra |
|---|---:|---:|---:|
| 0,1% | 0,27242 | 3/2.256 (0,133%) | 48/48 (100%) |
| 1% | 0,19970 | 60/2.256 (2,660%) | 48/48 (100%) |

Kết quả FAR ở cả hai ngưỡng đều vượt mục tiêu khi đổi nhóm người. Mỗi ảnh xuất hiện trong nhiều cặp, vì vậy các phép so sánh có liên quan với nhau. Ảnh chụp trong điều kiện kiểm soát cũng chưa phản ánh ánh sáng, camera hoặc biến đổi theo ngày ở nơi làm việc. TAR 100% chỉ áp dụng cho 48 cặp cùng người trong phép thử này.

## Giao diện tích hợp cho backend

Tạo một Engine khi khởi động mỗi tiến trình. Gọi tuần tự hoặc dùng khóa khi dùng chung một Engine như trong demo.py. Cấu hình Docker gốc chỉ sao chép backend. Khi tích hợp, nhóm cần đưa ml vào build context, cài thêm thư viện và bố trí bộ nhớ đệm mô hình.

~~~python
from dataclasses import asdict
from ml.face import Engine, FaceError, match, MODEL_ID

engine = Engine()


def enroll_employee(employee_id, images_bgr, gallery):
    gallery[employee_id] = engine.enroll(images_bgr)
    return MODEL_ID


def recognize(frame_bgr, gallery, threshold):
    try:
        q = engine.extract(frame_bgr)
        return asdict(match(q, gallery, threshold))
    except FaceError as exc:
        return {"status": "invalid", "reason": str(exc)}
~~~

Đầu vào BGR uint8 H × W × 3. Mẫu là vector float32 chuẩn hóa L2, 512 chiều. Chỉ so sánh cùng model và cách tiền xử lý. Khi dùng pgvector, lưu vector(512) kèm phiên bản, chọn hồ sơ gần nhất và gọi ml.face.decide(employee_id, 1 - cosine_distance, threshold). Với Qdrant cấu hình Cosine, dùng trực tiếp điểm tương đồng. Nếu danh sách rỗng, trả lỗi empty_gallery. Xác minh ngưỡng ở backend, không tin quyết định phía trình duyệt.

| Trường hoặc mã | Cách xử lý |
|---|---|
| match | employee_id là mã ứng viên đạt ngưỡng. Backend kiểm tra ca và chống ghi trùng. |
| unknown | employee_id rỗng. Không ghi công tự động. |
| score, threshold, model | Điểm lớn nhất, ngưỡng đã áp dụng và phiên bản mô hình. |
| no_face, multiple_faces, small_face, bad_image | Đề nghị chụp lại. |
| need_3_to_5, duplicate, inconsistent | Sửa bộ ảnh đăng ký. |
| bad_vector, bad_threshold, bad_candidate | Kiểm tra chất lượng dữ liệu hoặc cấu hình. |

Ghi sự kiện bằng mã nội bộ và thời gian. Không ghi ảnh hoặc embedding trong log. Mẫu sinh trắc cần hạn chế quyền truy cập, có thời hạn lưu và quy trình xóa. Dùng nhãn đã đối soát để tính tỷ lệ nhận nhầm khách và từ chối nhân viên. Theo dõi riêng lỗi sai ID và lỗi đầu vào. Không quy dữ liệu thiếu nhãn thành đúng. Không dùng ID nhân viên làm nhãn Prometheus.

## Đánh giá cặp ảnh độc lập

Khi có dữ liệu được phép dùng, đặt ảnh ngoài kho Git trong các thư mục mã danh tính khác nhau, mỗi mã chỉ thuộc dev hoặc test. Tạo pairs.csv bên cạnh các thư mục ấy. Hai tệp cùng thư mục cha đại diện cho cùng người. Ví dụ định dạng tối thiểu sau chỉ kiểm tra đường đọc dữ liệu.

~~~csv
split,left,right
dev,D01/01.jpg,D01/02.jpg
dev,D01/01.jpg,D02/01.jpg
test,T01/01.jpg,T01/02.jpg
test,T01/01.jpg,T02/01.jpg
~~~

Chạy **python -m ml.evaluate --pairs DUONG_DAN/pairs.csv** trong môi trường đã cài. Mỗi tập cần cặp cùng người và khác người. Không lặp cặp, đổi thứ tự trái phải, sao chép ảnh hoặc dùng trùng người giữa hai tập. Chương trình kiểm tra đường dẫn cặp và tên thư mục, dừng nếu ảnh không hợp lệ. Người lập dữ liệu cần kiểm tra ảnh sao chép dưới tên khác.

Ngưỡng lấy theo điểm cặp khác người trên dev. Ở mỗi FAR mục tiêu 0,1% và 1%, chương trình chọn ngưỡng để số chấp nhận sai không vượt chỉ tiêu, loại toàn bộ điểm bằng điểm biên nếu cần. Dùng nguyên ngưỡng đó trên test, báo cả FAR và TAR thực đo. Trả insufficient_negative_pairs nếu một trong hai tập thiếu 1.000 hoặc 100 cặp khác người tương ứng. Đó là điều kiện về độ phân giải, chưa bảo đảm độ tin cậy. Không áp dụng trực tiếp ngưỡng xác minh 1:1 cho tìm kiếm 1:N.

## Tệp chính

- face.py chứa Engine, hàm so khớp và quy tắc quyết định.
- samples.py tải, kiểm tra và đọc ảnh London Set. evaluate.py đo hiệu năng và xử lý cặp ảnh.
- demo.py, index.html, face-lab.css và face-lab.js phục vụ thử nghiệm cục bộ. Các đường dẫn /sample và /verify dùng cho giao diện minh họa.
- tests/test_ml.py và tests/test_model.py kiểm tra logic và tích hợp. Kiểm thử có thể hiện cảnh báo tương thích từ Starlette và scikit-image khi dùng các phiên bản đã ghim.
- Khi ghép với dự án, chỉ chuyển mã, tài liệu và số liệu tổng hợp trong ml. Không thêm .venv, .cache, ảnh cá nhân hoặc kết quả riêng vào Git. Theo quy trình nhóm, mở PR từ nhánh feature/ml-face-recognition.
