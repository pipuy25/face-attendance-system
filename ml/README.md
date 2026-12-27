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

Mặc định, `python -m pytest ml/tests -q` chỉ chạy kiểm thử không cần mạng hoặc trọng số. Đặt `RUN_FACE_MODEL=1` để kiểm tra thêm trên London Set. Đặt `RUN_OFFLINE_ADAPTER=1` để thử nạp mô hình thật trong backend với cache có sẵn. Nếu chạy trực tiếp từ gốc dự án, bước này cần cả thư viện backend và ML, cùng `PYTHONPATH=backend`. CI chạy bước này trong container không có mạng, không tải bộ ảnh.

## Nguồn ảnh và quyền riêng tư

Dữ liệu lấy từ [Face Research Lab London Set v5](https://doi.org/10.6084/m9.figshare.5047666.v5), Lisa DeBruine và Benedict Jones (2017), Figshare. [Danh mục NLM](https://datasetcatalog.nlm.nih.gov/dataset?q=0002903640) ghi giấy phép [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) và xác nhận 102 người trưởng thành đã ký đồng ý cho dùng ảnh trong nghiên cứu và minh họa. Mã NV và vai trò khách chỉ phục vụ bài tập.

Khi chọn **Bộ ảnh mẫu**, trình chạy lấy các tệp ZIP neutral_front, neutral_left_3quarter, neutral_right_3quarter và smiling_front từ Figshare, kiểm tra SHA-256 và lưu cục bộ trong thư mục bị Git bỏ qua `ml/.cache/london/`. Mã đọc JPEG gốc trong ZIP. Giao diện hiển thị ảnh thu nhỏ. Các lần mở sau có thể dùng bộ nhớ đệm ngoại tuyến. Muốn xóa ảnh, dừng máy chủ và xóa riêng thư mục đó. Không đưa ảnh, ZIP hay vector cá nhân lên GitHub. Kết quả công khai chỉ có số liệu tổng hợp.

## Giao diện Face Lab

Trang mở ở chế độ **Ảnh của bạn**. Bấm **Bật camera** hoặc **Tải ảnh lên** và xác nhận sự đồng ý. Khung chờ dùng WebGL 2 với dự phòng Canvas 2D. Dữ liệu hình học trong `assets/scanner.bin` được chuyển từ mô hình Blender của nhóm và lưới khuôn mặt chuẩn của Google MediaPipe (Apache 2.0) trong `Gioi-thieu-face-attendance1.html`. Phông Inter và Space Grotesk từ Fontsource dùng giấy phép OFL. Xem giấy phép trong `assets/`. FastAPI phục vụ các tệp cục bộ, không yêu cầu Node.js, CDN hay tải phông chữ ngoài.

1. Trong **Bộ ảnh mẫu**, chọn hàng Khách 4. Bấm ngưỡng 0,10 và 0,60 để xem quyết định thay đổi. Mở mục 3 hồ sơ đăng ký để xem các góc chụp.
2. Vệt sáng khi chọn hàng giúp hướng mắt tới ảnh đang xem. Khi chạy lại hoặc so khớp, khung quét thể hiện trạng thái xử lý. Đây là hiệu ứng giao diện, không phát hiện người thật hoặc chống giả mạo. Bật tùy chọn giảm chuyển động của hệ điều hành để tắt hoạt ảnh.
3. Trong **Ảnh của bạn**, xác nhận sự đồng ý, thêm ảnh bằng tệp hoặc camera, kiểm tra nhãn ảnh cuối rồi bấm **So khớp khuôn mặt**. Bấm dấu × để bỏ từng ảnh. Chuyển về ảnh mẫu hoặc bấm **Làm mới** sẽ dừng camera và bỏ ảnh đã chọn.

## Cách đọc demo

- **Bộ ảnh mẫu** dùng 16 ảnh của 7 người đầu theo mã tăng dần. Ba người đầu mỗi người có ba ảnh đăng ký (chính diện, nghiêng trái, nghiêng phải, cùng biểu cảm trung tính). Bảy ảnh cười chính diện dùng để thử, gồm ba người đã đăng ký và bốn khách. Mỗi lần bấm Chạy lại mô hình, máy thực hiện lại suy luận. Thanh trượt áp dụng lại ngưỡng trên các điểm vừa tính.
- **Ảnh của bạn** so khớp với một hồ sơ tạm. Sau khi được người trong ảnh đồng ý, chọn hoặc chụp 3–5 ảnh đăng ký khác nhau rồi thêm 1 ảnh thử riêng ở cuối. Chụp chính diện và hơi nghiêng, đủ sáng, mỗi ảnh một mặt. Kiểm tra thứ tự ảnh, bấm So khớp khuôn mặt. Thử lại bằng nút Làm mới. Khi trình duyệt không hỗ trợ camera hãy chọn ảnh JPEG, PNG hoặc WebP. Ảnh được gửi đến máy chủ cục bộ và không được ứng dụng ghi ra đĩa. Chỉ dùng trên máy cá nhân. Chưa có chống giả mạo.
- **results.json** lưu một lần đo trên Windows, Intel Core i5-14600KF, Python 3.11.17. 70 lượt đo là 7 ảnh lặp 10 vòng sau đăng ký. Đo từ trích đặc trưng tới so khớp trên 3 mẫu trong RAM. Không tính HTTP, camera hay CSDL. p50 12,16 ms, p95 41,86 ms, thông lượng tuần tự 61,36 lượt/s. Máy khác có thể cho thời gian khác.
- Tại 0,05 có 3/4 khách bị nhận nhầm. Tại 0,10 có 1/4 khách bị nhận nhầm. Tại 0,60 cả 7 quyết định khớp nhãn. Tại 0,81 có 1/3 người đăng ký bị từ chối. Các ngưỡng minh họa không thay thế hiệu chỉnh trên camera thực tế.

## Đánh giá 1:1 trên 95 người khác

Lệnh `python -m ml.evaluate` thực hiện cả demo 1:N và đánh giá cặp 1:1. Sau khi bỏ 7 người trong demo, mỗi người còn lại có một ảnh trung tính và một ảnh cười chính diện. Sắp mã tăng dần, dùng 47 người đầu để chọn ngưỡng và 48 người cuối để kiểm tra. Trong mỗi tập, so từng ảnh trung tính với tất cả ảnh cười. Mỗi người chỉ thuộc một tập. Không dùng ảnh để huấn luyện lại mô hình.

| FAR mục tiêu trên tập phát triển | Ngưỡng (làm tròn) | FAR kiểm tra | TAR kiểm tra |
|---|---:|---:|---:|
| 0,1% | 0,27242 | 3/2.256 (0,133%) | 48/48 (100%) |
| 1% | 0,19970 | 60/2.256 (2,660%) | 48/48 (100%) |

Kết quả FAR ở cả hai ngưỡng đều vượt mục tiêu khi đổi nhóm người. Mỗi ảnh xuất hiện trong nhiều cặp, vì vậy các phép so sánh có liên quan với nhau. Ảnh chụp trong điều kiện kiểm soát cũng chưa phản ánh ánh sáng, camera hoặc biến đổi theo ngày ở nơi làm việc. TAR 100% chỉ áp dụng cho 48 cặp cùng người trong phép thử này.

## Ngưỡng chấm công 1:N

**Dùng `FACE_THRESHOLD=0.60`.** Backend chấp nhận ứng viên khi điểm cosine ≥ 0,60 và tiếp tục kiểm tra quy tắc chấm công. Điểm 0,5999 bị từ chối. Nếu đã có `.env`, cập nhật dòng này, kiểm tra biến môi trường cùng tên và chạy `docker compose up -d --build backend` để áp dụng. Thay đổi ngưỡng không yêu cầu đăng ký lại.

Chạy `python -m ml.calibrate` để tái lập [số liệu tổng hợp](calibration.json). Loại 7 người của Face Lab. Chia 95 người còn lại theo mã tăng dần thành hai nhóm riêng. Trong từng nhóm, đăng ký 24 người đầu bằng ba ảnh trung tính ở ba góc và dùng một ảnh cười chính diện của mỗi người để tìm trong 24 hồ sơ. Người chưa đăng ký là khách. Ghi riêng lỗi đăng ký hoặc trích xuất. Lần đo này không gặp lỗi xử lý.

Trên 47 người phát triển, thử từ 0,30 đến 0,90 theo bước 0,05. Ưu tiên ít trường hợp nhận khách hoặc nhầm ID nhất, sau đó ít từ chối sai nhất. Khi hòa, chọn khoảng cách tới điểm gần ngưỡng nhất lớn hơn, rồi chọn ngưỡng cao hơn. Quy tắc này chọn **0,50**. Mốc vận hành **0,60** đòi hỏi điểm cao hơn 0,50 và cho phép nhận các điểm từ 0,60 đến dưới 0,70 mà mốc cũ loại bỏ.

| Ngưỡng | Khoảng cách tới điểm gần nhất trên tập phát triển | Đúng ID trên tập kiểm tra | Từ chối đúng khách trên tập kiểm tra |
|---|---:|---:|---:|
| 0,50 | 0,244755 | 24/24 | 24/24 |
| **0,60** | **0,144755** | **24/24** | **24/24** |
| 0,70 | 0,044755 | 24/24 | 24/24 |

Cả ba mốc cho kết quả giống nhau trên 48 người kiểm tra trong điều kiện kiểm soát. Khi hạ ngưỡng, nguy cơ nhận nhầm khách có thể tăng. Cần đo lại trên camera thực tế với số hồ sơ, ánh sáng và góc chụp đại diện trước khi triển khai rộng.

## Giao diện tích hợp cho backend

Nhập `from ml import face`. Dùng một Engine cho mỗi tiến trình và khóa khi dùng chung như trong [InsightFaceRecognizer](../backend/app/recognizer.py). Ảnh đầu vào là mảng BGR uint8 H × W × 3. Các vector trả về đều là float32, 512 chiều, chuẩn hóa L2.

| Lời gọi | Kết quả |
|---|---|
| `engine = face.Engine()` | Nạp buffalo_sc trên CPU. |
| `engine.enroll(images)` | Gộp 3–5 ảnh khác nhau của cùng người thành một vector mẫu. |
| `engine.extract(image)` | Trích một vector từ ảnh có đúng một mặt, cạnh ngắn của hộp mặt tối thiểu 64 px. |
| `face.match(query, gallery, threshold=0.60)` | So khớp trong RAM cho Face Lab. Gallery ánh xạ mã sang vector. Trả Decision gồm status, employee_id, score, threshold, model. Khi unknown, employee_id là None. |

Backend giải mã JPEG/PNG, lưu mẫu vào pgvector kèm `face.MODEL_ID` (`buffalo_sc-v0.7-320-l2-v1`), chỉ tìm theo cùng phiên bản và trả điểm gần nhất bằng `1 - cosine_distance`. Nếu chưa có hồ sơ, adapter trả kết quả không có ứng viên. Chỉ [service.py](../backend/app/service.py) áp dụng ngưỡng cho luồng chấm công. Không gọi thêm `match` hay `decide` trong adapter.

| Mã từ `str(exc)` khi bắt `face.FaceError as exc` | Cách xử lý |
|---|---|
| no_face, multiple_faces, small_face, bad_image | Đề nghị chụp lại. |
| need_3_to_5, duplicate, inconsistent | Sửa bộ ảnh đăng ký. |
| bad_vector, bad_threshold, bad_candidate | Kiểm tra dữ liệu hoặc cấu hình. |
| empty_gallery | Đăng ký mẫu trước khi gọi match trong RAM. |

## Cache buffalo_sc cho Docker và CI

Từ thư mục gốc, chạy `python -m ml.model_cache` để chuẩn bị trọng số. Mặc định cache nằm ở `ml/.cache`. Có thể trỏ `FACE_MODEL_CACHE` tới thư mục khác. Chương trình kiểm tra SHA-256 của hai tệp ONNX trong `buffalo_sc/`, sau đó mới tìm `buffalo_sc.zip` nếu cần khôi phục. Khi thiếu ZIP hợp lệ, chương trình tải lại từ bản phát hành đã ghim. Đặt `FACE_MODEL_OFFLINE=1` để dừng và báo lỗi nếu không khôi phục được từ máy. Cờ này chỉ áp dụng cho trọng số.

`docker compose up --build` dùng một bước build riêng cho trọng số. Để dùng lại hai tệp ONNX đã xác minh trên máy, cấp thư mục chứa chúng qua [build context có tên của Docker](https://docs.docker.com/reference/cli/docker/buildx/build/#build-context). Docker kiểm tra lại SHA-256 trong image. Ví dụ dưới đây dùng vị trí mặc định và kiểm tra khởi động trong container không có mạng.

~~~bash
python -m ml.model_cache
docker build -f backend/Dockerfile --build-context face-weights=ml/.cache/buffalo_sc -t backend .
docker run --rm --network none backend python -c "from app.recognizer import InsightFaceRecognizer; print(InsightFaceRecognizer.load().version)"
~~~

Image cuối chứa hai tệp ONNX trong `/opt/face-models/buffalo_sc/` và bật chế độ ngoại tuyến cho trọng số. Build vẫn cần các gói Python, thư viện hệ thống và image nền nếu chưa có sẵn. CI chỉ cache `ml/.cache/buffalo_sc.zip` theo mã băm của `ml/model_cache.py`, kiểm tra lại trước khi build và chạy thử adapter. Không commit ZIP, ONNX, ảnh, vector hoặc cache.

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
- demo.py, index.html, face-lab.css, face-lab.js và assets/ phục vụ thử nghiệm cục bộ. Các đường dẫn /sample và /verify dùng cho giao diện minh họa.
- calibrate.py đánh giá 1:N. model_cache.py quản lý trọng số.
- tests/ kiểm tra logic, mô hình và giao diện tích hợp backend.
