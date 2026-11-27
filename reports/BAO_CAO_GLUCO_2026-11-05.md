# BÁO CÁO DỰ ÁN GLUCO

**Đề tài:** Xây dựng hệ thống hỏi đáp về bệnh tiểu đường và dự đoán xác suất bằng RAG đa tác tử kết hợp CNN.

Học viện Công nghệ Bưu chính Viễn thông · Khoa Công nghệ thông tin I  
Học phần: Phát triển các hệ thống thông minh  
Giảng viên hướng dẫn: PGS.TS. Trần Đình Quế  
Sinh viên thực hiện: Phạm Minh · Mã sinh viên: B23DCCN561 · Lớp học phần: 05  
Ngày biên soạn: 05/11/2026 · Phiên bản project đối chiếu: Project01.

# TÓM TẮT

Báo cáo trình bày quá trình thiết kế, triển khai và đánh giá Gluco, một hệ thống hỗ trợ tìm hiểu kiến thức về bệnh tiểu đường kết hợp dự đoán xác suất bằng học sâu. Hệ thống tích hợp ba cơ chế: trả lời câu hỏi có sẵn bằng tác tử dựa trên luật; hỏi đáp có nguồn tham khảo bằng sinh tăng cường truy xuất (Retrieval-Augmented Generation, RAG) với điều phối đa tác tử; và suy luận định lượng bằng mạng nơ-ron tích chập một chiều. Phần hỏi đáp sử dụng knowledge base gồm tám tài liệu CDC/NIDDK, được chia thành 128 đoạn và lập chỉ mục vector. Bốn vai trò điều phối, truy xuất, soạn trả lời và kiểm chứng được tổ chức bằng LangGraph, sử dụng Gemini qua giao diện dữ liệu có cấu trúc. Phần dự đoán sử dụng dataset Pima Indians Diabetes gồm 768 mẫu, tám đặc trưng và nhãn nhị phân Outcome.

Mạng Basic CNN có 22.849 tham số được huấn luyện bằng PyTorch trên CPU. Dữ liệu được tách thành bốn tập phục vụ huấn luyện, lựa chọn thời điểm dừng, hiệu chỉnh xác suất và kiểm thử. Trên 154 mẫu kiểm thử, mô hình sau hiệu chỉnh đạt ROC-AUC 0,7963, accuracy 71,43%, độ nhạy 50,00% và độ đặc hiệu 83,00% tại ngưỡng 0,5. Brier score giảm từ 0,1917 xuống 0,1727 và log loss giảm từ 0,5739 xuống 0,5144. Tuy nhiên, sự cải thiện các hàm mất mát xác suất đi kèm giảm độ nhạy tại ngưỡng cố định, cho thấy cần phân biệt chất lượng ước lượng xác suất với hiệu quả quyết định phân loại.

Bằng chứng kiểm thử phần mềm ghi nhận 60 ca kiểm thử đạt và các luồng giao diện chính hoạt động trong Microsoft Edge. Kiểm tra Gemini trực tiếp đã xác nhận một trường hợp trả lời có nguồn và một trường hợp nhận biết thiếu bằng chứng; chưa có đánh giá đầy đủ chất lượng hỏi đáp trên bộ câu hỏi giữ lại. Kết quả chứng minh khả năng tích hợp các thành phần kỹ thuật, chưa chứng minh hiệu lực lâm sàng. Báo cáo xác định rõ giới hạn quần thể dữ liệu, nguy cơ sai lệch khi áp dụng cho người Việt Nam và yêu cầu đánh giá độc lập trước khi mở rộng phạm vi sử dụng.

**Từ khóa:** tiểu đường; RAG; hệ đa tác tử; tác tử dựa trên luật; CNN một chiều; hiệu chỉnh xác suất.

# DANH MỤC TỪ VIẾT TẮT

| Viết tắt | Thuật ngữ | Diễn giải trong báo cáo |
| --- | --- | --- |
| API | Application Programming Interface | Giao diện lập trình ứng dụng |
| AP | Average Precision | Trung bình độ chính xác theo mức tăng độ bao phủ |
| BMI | Body Mass Index | Chỉ số khối cơ thể |
| CDC | Centers for Disease Control and Prevention | Cơ quan cung cấp một phần tài liệu tri thức |
| CNN | Convolutional Neural Network | Mạng nơ-ron tích chập |
| DPF | Diabetes Pedigree Function | Chỉ số phả hệ tiểu đường trong dataset |
| FAQ | Frequently Asked Questions | Danh mục câu hỏi và câu trả lời có sẵn |
| KB | Knowledge Base | Cơ sở tri thức dạng tài liệu |
| LLM | Large Language Model | Mô hình ngôn ngữ lớn |
| NIDDK | National Institute of Diabetes and Digestive and Kidney Diseases | Cơ quan cung cấp tài liệu và chủ sở hữu gốc dataset Pima |
| OGTT | Oral Glucose Tolerance Test | Nghiệm pháp dung nạp glucose đường uống |
| RAG | Retrieval-Augmented Generation | Sinh câu trả lời có bổ sung thông tin truy xuất |
| ROC-AUC | Area Under the Receiver Operating Characteristic Curve | Diện tích dưới đường cong ROC |

# CHƯƠNG 1. GIỚI THIỆU ĐỀ TÀI

## 1.1. Bối cảnh và vấn đề nghiên cứu

Các ứng dụng hỗ trợ sức khỏe thường phải giải quyết đồng thời hai nhu cầu: cung cấp kiến thức dễ tiếp cận và xử lý thông tin định lượng do người dùng nhập. Đối với bệnh tiểu đường, người dùng có thể đặt câu hỏi về xét nghiệm, triệu chứng hoặc lối sống, đồng thời mong muốn hiểu ý nghĩa của các chỉ số sức khỏe. Hai nhu cầu này có bản chất khác nhau. Hỏi đáp đòi hỏi lựa chọn và diễn giải tài liệu; dự đoán đòi hỏi một mô hình có quy trình huấn luyện và kiểm thử xác định.

Mô hình ngôn ngữ có thể tạo câu trả lời trôi chảy nhưng không tự bảo đảm nguồn gốc hoặc tính đúng đắn. Ngược lại, mô hình phân loại có thể trả về một giá trị số nhưng thường thiếu phần giải thích kiến thức mà người dùng cần. Đề tài tiếp cận vấn đề bằng một kiến trúc tích hợp, trong đó RAG hỗ trợ tiếp cận tài liệu, tác tử dựa trên luật phục vụ các câu hỏi đã chuẩn hóa, còn CNN đảm nhiệm việc tính xác suất.

Trong bối cảnh này, khả năng truy vết có ý nghĩa quan trọng. Một câu trả lời cần liên hệ được với tài liệu và phiên bản nguồn; một kết quả dự đoán cần liên hệ được với dataset, tiền xử lý và phiên bản trọng số. Đề tài vì vậy đặt trọng tâm vào tổ chức luồng xử lý, quản lý bằng chứng và đánh giá có giới hạn, thay vì xem việc tạo văn bản hay xuất phần trăm là dấu hiệu đủ của một hệ thống đáng tin cậy.

## 1.2. Mục tiêu và câu hỏi nghiên cứu

Mục tiêu tổng quát là xây dựng một ứng dụng tiếng Việt tích hợp hỏi đáp về tiểu đường và ước lượng xác suất theo mô hình học sâu. Để thực hiện mục tiêu này, hệ thống cần thu nhận tài liệu từ nguồn xác định, truy xuất các đoạn liên quan, tạo câu trả lời có trích dẫn, xử lý một danh mục FAQ và triển khai dịch vụ suy luận từ các thông số sức khỏe.

Ba câu hỏi định hướng được đặt ra. Thứ nhất, có thể tổ chức một luồng RAG thành các vai trò riêng để kiểm soát truy xuất, soạn trả lời và kiểm chứng như thế nào? Thứ hai, một CNN được tái sử dụng từ notebook có thể được đóng gói thành dịch vụ dự đoán nhất quán với quy trình huấn luyện hay không? Thứ ba, các bằng chứng thực nghiệm hiện có cho phép kết luận điều gì về hoạt động phần mềm, chất lượng dự đoán và chất lượng hỏi đáp?

Đóng góp của đề tài nằm ở việc xây dựng và tích hợp hệ thống, thiết lập pipeline dữ liệu có thể truy vết, cũng như phân tích kết quả dựa trên artifact. Đề tài không đề xuất một thuật toán học sâu mới và không khẳng định đạt kết quả tốt nhất trên dataset.

## 1.3. Phạm vi và giới hạn

Phạm vi hỏi đáp giới hạn ở kiến thức tiểu đường trong knowledge base được lựa chọn. Danh mục FAQ gồm mười mục có đáp án và tham chiếu đã được đối chiếu. Luồng trả lời tự do sử dụng Gemini, trong khi chức năng dự đoán được thực hiện cục bộ và không phụ thuộc API sinh văn bản.

Phạm vi dự đoán được xác định theo dataset đã được chấp thuận cho project. Đầu ra là ước lượng P(Outcome = 1 | x) trong bài toán phân loại nhị phân, không mang ý nghĩa nguy cơ khởi phát trong năm hoặc mười năm. Ứng dụng khai báo phạm vi nữ từ 21 tuổi và công bố giới hạn quần thể dữ liệu. Việc chấp thuận dataset cho quy mô project không đồng nghĩa với thẩm định khả năng sử dụng lâm sàng.

Hệ thống hiện không xây dựng knowledge graph, không sử dụng GraphRAG và chưa triển khai reinforcement learning. Vòng phản hồi của tác tử kiểm chứng là cơ chế điều khiển luồng theo quy tắc, không có hàm thưởng hay quá trình tối ưu chính sách. Tương tự, việc điều phối ý định câu hỏi không phải là phân loại bệnh.

## 1.4. Phương pháp và cơ sở bằng chứng

Phương pháp thực hiện gồm phân tích yêu cầu, thiết kế mô-đun, triển khai nguyên mẫu hoạt động, huấn luyện mô hình và đánh giá theo hai lớp. Lớp kỹ thuật kiểm tra dữ liệu, API, điều khiển graph, trích dẫn và giao diện. Lớp mô hình kiểm tra khả năng phân biệt, kết quả phân loại và chất lượng ước lượng xác suất trên tập test.

Bằng chứng được đối chiếu từ mã nguồn Project01, metadata và lịch sử huấn luyện, báo cáo kiểm thử trình duyệt, kết quả Gemini cùng nhật ký triển khai ngày 04/11/2026 [11]–[13]. Số liệu notebook khảo sát không được gộp với kết quả model đang triển khai. Những đánh giá chưa thực hiện được xác định là công việc tiếp theo.

# CHƯƠNG 2. CƠ SỞ LÝ THUYẾT VÀ LỰA CHỌN PHƯƠNG PHÁP

## 2.1. Cơ sở tri thức và RAG

RAG kết hợp thông tin lưu trong tham số của mô hình ngôn ngữ với thông tin truy xuất từ một kho bên ngoài. Lewis và cộng sự trình bày cách kết hợp bộ nhớ tham số với chỉ mục truy xuất để hỗ trợ các nhiệm vụ cần kiến thức [1]. Trong đề tài, nguyên lý này được vận dụng bằng cách cung cấp các đoạn tài liệu có nguồn cho Gemini trước khi sinh trả lời. Hệ thống không huấn luyện lại Gemini và không thực hiện quy trình huấn luyện đồng thời bộ truy xuất với bộ sinh như một số mô hình nghiên cứu gốc.

Cơ sở tri thức của Gluco là tập tài liệu văn bản có metadata và phiên bản. Các đoạn được biểu diễn bằng vector; câu hỏi được mã hóa trong cùng không gian và so khớp theo độ tương đồng. Hướng tiếp cận biểu diễn câu bằng embedding có cơ sở từ Sentence-BERT [2]; mô hình cụ thể được sử dụng là paraphrase-multilingual-MiniLM-L12-v2 [3]. Mô hình đa ngôn ngữ phù hợp với yêu cầu truy vấn tiếng Việt trên nguồn phần lớn bằng tiếng Anh, song mức phù hợp thực tế vẫn cần được đo bằng nhãn truy xuất.

Với vector truy vấn q và vector tài liệu d, độ tương đồng cosine được xác định bởi công thức (2.1). Trong triển khai, vector được chuẩn hóa và Chroma lưu chỉ mục tìm kiếm theo khoảng cách cosine. Điểm tương đồng chỉ phản ánh quan hệ trong không gian biểu diễn; bản thân nó không chứng minh tài liệu đủ sức hỗ trợ một kết luận y khoa.

> (2.1) sim(q, d) = (q · d) / (‖q‖₂ ‖d‖₂).

## 2.2. Điều phối đa tác tử và tác tử dựa trên luật

Một hệ thống đa tác tử có thể được tổ chức theo các vai trò có trách nhiệm và dữ liệu trao đổi xác định. Trong Gluco, bốn vai trò cùng sử dụng dịch vụ Gemini nhưng khác prompt, schema đầu ra và quyền thao tác. Đây là sự phân tách trách nhiệm ở mức workflow, không phải bốn mô hình được huấn luyện độc lập. LangGraph được lựa chọn để biểu diễn trạng thái dùng chung và các cạnh chuyển tiếp có điều kiện [4].

Tác tử dựa trên luật xử lý một trường hợp khác: khi câu hỏi khớp chính xác câu chuẩn hoặc cách diễn đạt tương đương trong danh mục, hệ thống có thể trả đáp án đã biên soạn mà không cần sinh văn bản. Quy tắc này giúp giới hạn tính bất định đối với một số câu hỏi phổ biến. Hiệu quả tiết kiệm chi phí tổng thể chưa được đo theo phân bố câu hỏi thực, vì vậy báo cáo chỉ khẳng định rằng lượt FAQ hợp lệ không gọi LLM.

Kiểm chứng bằng LLM được sử dụng như một bước rà soát bổ sung. Kiểm tra định danh nguồn bằng mã chương trình có thể phát hiện trích dẫn không tồn tại; còn đánh giá sự hỗ trợ về ngữ nghĩa vẫn phụ thuộc mô hình và tài liệu đầu vào. Việc dùng chung một họ mô hình cho soạn trả lời và kiểm chứng có thể tạo lỗi tương quan. Do đó, trạng thái pass của verifier không tương đương xác nhận của chuyên gia.

## 2.3. CNN một chiều cho dữ liệu bảng

CNN một chiều áp dụng phép tích chập trên một trục đầu vào để học các tổ hợp đặc trưng cục bộ. Trong bài toán hiện tại, tám thuộc tính của một bản ghi được biểu diễn như chuỗi độ dài tám. Một kernel kích thước ba kết hợp các thuộc tính ở những vị trí lân cận, sau đó các lớp tiếp theo và lớp kết nối đầy đủ tổng hợp thông tin để tạo logit.

Việc biểu diễn này có giới hạn: thứ tự các cột trong dữ liệu bảng không có tính liền kề tự nhiên như thời gian hoặc không gian ảnh. Bởi vậy, lựa chọn CNN là sự kế thừa hướng thực nghiệm trong notebook của project, không phải khẳng định rằng tích chập là phương pháp tối ưu cho dữ liệu y tế dạng bảng. Các mô hình Logistic Regression, cây tăng cường hoặc MLP vẫn cần được bổ sung như baseline trong những nghiên cứu tiếp theo.

Mạng tạo ra logit z = fθ(x). Xác suất thô được tính bằng sigmoid ở công thức (2.2). Trong huấn luyện, BCEWithLogitsLoss kết hợp phép biến đổi và binary cross-entropy theo dạng ổn định số, thay vì thêm lớp sigmoid rồi tính log của xác suất ở các giá trị biên.

> (2.2) p_raw(x) = σ(fθ(x)) = 1 / (1 + exp(−fθ(x))).

## 2.4. Hiệu chỉnh xác suất

Một mô hình phân biệt tốt chưa nhất thiết tạo ra xác suất phù hợp với tần suất quan sát. Guo và cộng sự chỉ ra vấn đề calibration của mạng nơ-ron hiện đại và khảo sát các phương pháp hậu xử lý [5]. Với ứng dụng hiển thị phần trăm, việc kiểm tra này có ý nghĩa riêng so với accuracy hay ROC-AUC.

Triển khai hiện tại sử dụng sigmoid logistic trên logit của CNN. Hai hệ số a và b được fit bằng LogisticRegression trên tập calibration riêng, với xác suất cuối theo công thức (2.3). Đây là phép hiệu chỉnh hai tham số, khác với temperature scaling chỉ thay đổi một tham số nhiệt độ.

> (2.3) p_cal(x) = σ(a fθ(x) + b).

Brier score và log loss là các thước đo xác suất hữu ích, nhưng đồng thời chịu ảnh hưởng của khả năng phân biệt và bất định dữ liệu. Theo tài liệu scikit-learn, Brier score giảm không đủ để kết luận calibration cải thiện ở mọi khía cạnh; cần đọc cùng reliability diagram [6]. Báo cáo vì vậy trình bày cả giá trị trước/sau hiệu chỉnh, đường hiệu chỉnh và thay đổi quyết định ở ngưỡng cố định.

## 2.5. Ý nghĩa của dự đoán trong bối cảnh sức khỏe

Đặc tả dataset Pima ghi nhận tám thuộc tính cùng nhãn nhị phân và quần thể phụ nữ Pima từ 21 tuổi [7]. Bản CSV của project cung cấp Outcome nhưng không cung cấp một chân trời dự báo thời gian tường minh. Do đó, đầu ra được diễn giải theo nhãn phân loại trong dataset, không tự chuyển thành nguy cơ xuất hiện bệnh trong tương lai.

Theo NIDDK, chẩn đoán tiểu đường dựa trên xét nghiệm máu và đánh giá chuyên môn [8]. Từ đó, hệ thống được thiết kế như công cụ hỗ trợ tìm hiểu và tham khảo kết quả mô hình. Không có suy luận nào cho phép thay trực tiếp xác suất của CNN bằng kết luận chẩn đoán, đặc biệt khi dữ liệu và dân số triển khai có thể khác nhau.

# CHƯƠNG 3. PHÂN TÍCH YÊU CẦU VÀ THIẾT KẾ HỆ THỐNG

## 3.1. Yêu cầu chức năng và phi chức năng

Các yêu cầu chức năng được tổng hợp trong Bảng 3.1. Giao diện dùng chung phục vụ cả tra cứu kiến thức và nhập thông số, nhưng mỗi chức năng có tuyến xử lý phù hợp với bản chất đầu vào. Chức năng quản lý nguồn cho phép cập nhật knowledge base mà không thay thế snapshot đã lưu trong các câu trả lời cũ.

**Bảng 3.1. Nhóm yêu cầu chức năng của hệ thống.**

| Nhóm | Yêu cầu | Kết quả đầu ra |
| --- | --- | --- |
| Hỏi đáp | Tiếp nhận câu hỏi tiếng Việt và ngữ cảnh hội thoại | Trả lời có nguồn, yêu cầu làm rõ hoặc thông báo thiếu bằng chứng |
| FAQ | Chọn hoặc nhập câu hỏi thuộc danh mục | Đáp án biên soạn sẵn cùng trích dẫn |
| Tra cứu | Tìm đoạn tài liệu theo truy vấn và chủ đề | Đoạn trích, tiêu đề, mục và liên kết nguồn |
| Tài liệu | Nhập, lập chỉ mục lại, vô hiệu hóa nguồn | Trạng thái và phiên bản tài liệu |
| Dự đoán | Nhập chỉ số sức khỏe thuộc schema | Xác suất, cảnh báo và phiên bản model |
| Hội thoại và hiển thị | Lưu, chọn, xuất hội thoại; đổi sáng/tối | Lịch sử có nguồn và giao diện nhất quán |

Yêu cầu phi chức năng tập trung vào khả năng truy vết, tính nhất quán của pipeline và kiểm soát lỗi. Kết quả trả lời phải chứa tham chiếu nằm trong evidence đã truy xuất. Suy luận phải dùng đúng thứ tự đặc trưng và tham số tiền xử lý của huấn luyện. Lỗi API, dữ liệu không hợp lệ và thiếu model phải được biểu đạt rõ, không được che bằng một kết quả có vẻ hợp lệ. Việc triển khai hiện hướng tới môi trường local; các yêu cầu xác thực, phân quyền và vận hành nhiều người dùng vẫn là phần mở rộng.

## 3.2. Kiến trúc tổng thể

Hệ thống gồm tầng giao diện Streamlit, tầng dịch vụ FastAPI và các thành phần dữ liệu/mô hình. Streamlit gọi REST API; FastAPI điều phối ChatEngine, RuleBasedAgent, KnowledgeSearch và PredictionService. SQLite quản lý tài liệu, đoạn văn, hội thoại và lượt trả lời; Chroma quản lý vector. Gemini được gọi cho luồng ngôn ngữ, trong khi CNN suy luận bằng PyTorch CPU [12].

![Hình 3.1. Kiến trúc tổng thể và ranh giới giữa hỏi đáp, tri thức và suy luận định lượng.](assets/architecture.png)

Hai tuyến hỏi đáp và dự đoán cùng tồn tại trong một ứng dụng nhưng chưa hình thành một tác tử tự động phân tích hồ sơ sức khỏe. Nút tìm hiểu kết quả chỉ chuyển một câu hỏi kiến thức chung sang trang Hỏi đáp. Hồ sơ nhập và phần trăm dự đoán không được tự động đưa vào prompt. Thiết kế này giảm việc lan truyền thông số cá nhân, đồng thời xác định rõ giới hạn tích hợp hiện tại.

## 3.3. Thiết kế luồng hỏi đáp đa tác tử

Trước khi vào graph, ChatEngine kiểm tra khả năng xử lý bằng danh mục FAQ. Nếu không có đáp án luật phù hợp, coordinator xác định ý định, nhu cầu làm rõ và câu hỏi độc lập dựa trên lịch sử giới hạn. Retriever xây dựng kế hoạch truy vấn và gọi công cụ tìm kiếm. Answerer tạo các phát biểu kèm định danh evidence; verifier đánh giá sự hỗ trợ của nguồn và quyết định bước tiếp theo.

![Hình 3.2. Các nhánh điều khiển trong luồng hỏi đáp đa tác tử.](assets/agent_flow.png)

Các trạng thái kiểm chứng gồm pass, revise, retrieve_more và insufficient_evidence. Nhánh revise quay lại soạn trả lời; nhánh retrieve_more quay lại truy xuất nếu chưa sử dụng hết quyền viết lại. Hệ thống không thực hiện các vòng lặp vô hạn: tối đa hai vòng rà soát, một lần viết lại truy vấn và mười lần gọi provider trên toàn lượt, bao gồm retry và sửa cấu trúc. Timeout một lần gọi mặc định 30 giây; timeout toàn lượt mặc định 120 giây.

Lịch sử được lấy tối đa sáu lượt, có giới hạn độ dài. Trong mã hiện tại, nội dung ngữ cảnh ưu tiên câu hỏi và câu hỏi độc lập đã lưu; không coi lịch sử là nguồn tri thức y khoa. Dấu vết thực thi ghi vai trò, hành động, trạng thái, thời lượng và số lần gọi. Hệ thống không cần ghi chuỗi suy luận nội bộ của mô hình để cung cấp khả năng quan sát workflow.

## 3.4. Thiết kế tác tử dựa trên luật

Danh mục FAQ lưu câu hỏi chuẩn, aliases, các phát biểu của đáp án và tham chiếu tương ứng. Câu hỏi được chuẩn hóa chữ hoa/thường, dấu tiếng Việt và dấu câu trước khi so khớp toàn câu. Việc khớp dựa trên các mẫu xác định, không phải tìm chuỗi từ khóa bất kỳ; nhờ đó, câu hỏi cá nhân chỉ có vài từ giống FAQ không bị tự động gán đáp án chung.

Nguồn FAQ phải còn ở trạng thái sẵn sàng, đúng phiên bản và đúng fingerprint embedding. Tham chiếu còn bao gồm mục, đoạn neo và content hash đã đối chiếu. Nếu nội dung nguồn đổi hoặc không còn đoạn phù hợp, mục FAQ không được sử dụng như một đáp án còn hợp lệ. Đáp án luật được lưu cùng snapshot nguồn và có answer_origin riêng, không được gắn nhãn như đã qua kiểm chứng LLM.

## 3.5. Thiết kế lưu trữ và API

SQLite sử dụng các bảng documents, chunks, conversations và turns. documents lưu URL, đơn vị phát hành, chủ đề, phiên bản, trạng thái và content hash. chunks liên hệ tài liệu với các đoạn thuộc phiên bản cụ thể. turns lưu câu hỏi và JSON phản hồi, trong đó có snapshot trích dẫn. Chroma lưu vector theo định danh đoạn; các bộ sưu tập được phân biệt bằng fingerprint mô hình và revision.

**Bảng 3.2. Các nhóm endpoint chính.**

| Nhóm endpoint | Chức năng | Kiểm soát đáng chú ý |
| --- | --- | --- |
| GET /api/health/live; /api/health/ready | Kiểm tra tiến trình và dữ liệu | Kiểm tra SQLite, chỉ mục và số nguồn sẵn sàng |
| POST /api/chat | Thực hiện hỏi đáp | Schema, budget, lỗi provider và trích dẫn |
| GET /api/faqs | Đọc danh mục luật | Trả cả trạng thái sử dụng nguồn |
| POST /api/search | Truy xuất knowledge base | Lọc nguồn hợp lệ trước xếp hạng |
| /api/conversations | Tạo, đọc và chọn hội thoại | Tách theo định danh; lọc dữ liệu kiểm thử trên UI |
| /api/documents | Quản lý tài liệu | Metadata, giới hạn file, phiên bản và trạng thái |
| GET /api/predictions/model | Đọc thông tin mô hình | Kiểm tra schema artifact và checksum |
| POST /api/predictions | Tính xác suất | Đơn vị, miền giá trị, phạm vi quần thể và thiếu dữ liệu |

## 3.6. Ranh giới dữ liệu và khả năng mở rộng

Hệ thống không lưu hồ sơ dự đoán vào SQLite và không gửi hồ sơ đó sang Gemini. Tuy nhiên, câu hỏi tự do và nội dung evidence của luồng chat được gửi cho nhà cung cấp LLM để xử lý. Vì vậy, kết luận về bảo vệ dữ liệu cần được giới hạn theo từng tuyến; không thể mô tả toàn bộ ứng dụng là xử lý hoàn toàn cục bộ.

Triển khai công khai cần bổ sung xác thực, phân quyền và đo độ trễ, chi phí khi có nhiều người dùng; các yêu cầu này hiện chưa được hoàn thiện.

# CHƯƠNG 4. DỮ LIỆU VÀ TRIỂN KHAI

## 4.1. Xây dựng knowledge base

Knowledge base gồm ba tài liệu CDC và năm tài liệu NIDDK [10]. Các chủ đề bao phủ khái niệm chung, dấu hiệu, yếu tố nguy cơ, xét nghiệm, tiểu đường type 2, phòng ngừa và tiền tiểu đường. Danh sách URL được xác định trong manifest; dữ liệu kiểm tra giao diện được nhận diện riêng và không tính vào tám tài liệu chính thức.

**Bảng 4.1. Các tài liệu thuộc knowledge base.**

| Tài liệu | Đơn vị | Chủ đề |
| --- | --- | --- |
| Diabetes Overview | NIDDK | Tổng quan |
| Diabetes Tests and Diagnosis | NIDDK | Xét nghiệm và chẩn đoán |
| Diabetes Basics | CDC | Khái niệm cơ bản |
| Symptoms of Diabetes | CDC | Dấu hiệu |
| Diabetes Risk Factors | CDC | Yếu tố nguy cơ |
| Type 2 Diabetes | NIDDK | Tiểu đường type 2 |
| Preventing Type 2 Diabetes | NIDDK | Phòng ngừa |
| Insulin Resistance and Prediabetes | NIDDK | Kháng insulin và tiền tiểu đường |

Parser chọn phần nội dung chính của HTML, giữ tiêu đề, đoạn văn và các mục liên quan; loại menu, script cùng thành phần điều hướng. Nội dung được chia theo heading và giới hạn tokenizer. Mặc dù kế hoạch ban đầu đề cập đoạn dài hơn, triển khai thực tế tôn trọng cửa sổ 128 token của embedding, với phần chồng lặp 12 từ. Đây là điều chỉnh theo cấu hình mô hình thực, tránh để văn bản dài bị cắt ngầm khi mã hóa.

Embedding có 384 chiều và được cố định theo revision e8f8c211226b894fcb81acc59f3b34ba3efd5f42. Chỉ các đoạn của tài liệu ready, thuộc phiên bản hiện hành và đúng fingerprint mới được đưa vào tìm kiếm. Số đoạn quan sát trong knowledge base chính thức là 128, gồm 26 đoạn từ CDC và 102 đoạn từ NIDDK. Số lượng này mô tả phạm vi dữ liệu đã nhập, không phải chỉ báo về mức đầy đủ của kiến thức tiểu đường.

## 4.2. Truy xuất và sinh trả lời có cấu trúc

Truy vấn được mở rộng bằng một bảng tương đương Việt–Anh cho các khái niệm như HbA1c, đường huyết lúc đói và tiền tiểu đường. Đây là bổ sung xác định theo miền, không phải một mô hình dịch được huấn luyện riêng. Chroma trả về tối đa năm đoạn theo mặc định; bộ lọc tài liệu hợp lệ được áp dụng trước xếp hạng để vector cũ không chiếm vị trí của nguồn đang sử dụng.

Google GenAI SDK được dùng để gửi yêu cầu tới Gemini. Đầu ra mỗi vai trò được đặc tả bằng Pydantic và JSON Schema, phù hợp với cơ chế structured outputs của API [9]. Điều này cho phép kiểm tra trường và kiểu dữ liệu trước khi chuyển sang bước sau; schema hợp lệ không bảo đảm nội dung đúng về ngữ nghĩa. Mã chương trình tiếp tục kiểm tra evidence_id và quan hệ với tập evidence đã có.

Khi nguồn không đủ, phản hồi được phân loại là insufficient_evidence thay vì xuất một bản nháp chưa đạt. Nếu gặp lỗi xác thực, quota, timeout hoặc cấu trúc, backend trả trạng thái tương ứng. Retry được giới hạn và dùng chung ngân sách. Usage không có dữ liệu được để trống thay vì ước lượng thành số đo đã quan sát.

## 4.3. Khảo sát dataset dự đoán

Dataset đã được duyệt gồm 768 dòng và chín cột, trong đó Outcome là nhãn. Kiểm tra trực tiếp CSV cho thấy 500 mẫu nhãn 0 và 268 mẫu nhãn 1, tương ứng 65,10% và 34,90%; không có dòng trùng hoàn toàn. Các trường không chứa ô trống nhưng năm thuộc tính có giá trị 0 được xử lý như dữ liệu thiếu theo pipeline của project.

**Bảng 4.2. Ý nghĩa và đơn vị của các đặc trưng đầu vào.**

| Đặc trưng | Ý nghĩa | Đơn vị hoặc dạng giá trị |
| --- | --- | --- |
| Pregnancies | Số lần mang thai | Số nguyên không âm |
| Glucose | Glucose huyết tương sau 2 giờ OGTT | mg/dL |
| BloodPressure | Huyết áp tâm trương | mmHg |
| SkinThickness | Độ dày nếp gấp da cơ tam đầu | mm |
| Insulin | Insulin huyết thanh sau 2 giờ | µU/mL |
| BMI | Chỉ số khối cơ thể | kg/m² |
| DiabetesPedigreeFunction | Chỉ số phả hệ tiểu đường | Chỉ số số học |
| Age | Tuổi | Năm |

**Bảng 4.3. Số giá trị 0 được quy ước là thiếu trong tiền xử lý.**

| Thuộc tính | Số lượng | Tỷ lệ trên toàn bộ dataset |
| --- | --- | --- |
| Glucose | 5 | 0,65% |
| BloodPressure | 35 | 4,56% |
| SkinThickness | 227 | 29,56% |
| Insulin | 374 | 48,70% |
| BMI | 11 | 1,43% |

Tỷ lệ thiếu cao ở Insulin và SkinThickness khiến dữ liệu được điền thay có ảnh hưởng đáng kể. Điền trung vị giúp pipeline hoạt động nhưng không tái tạo thông tin sinh học đã mất. Số 0 của Pregnancies có ý nghĩa hợp lệ và được giữ nguyên. Khi thiết kế biểu mẫu, DPF cũng không được thay bằng cờ có/không có tiền sử gia đình vì đó là thay đổi định nghĩa đặc trưng.

## 4.4. Chia tập và tiền xử lý

Việc chia dữ liệu sử dụng phân tầng theo nhãn. Đầu tiên giữ lại 20% làm test với seed 42. Trong phần còn lại, 20% được lấy làm calibration với seed 43; phần còn lại tiếp tục dành 20% cho validation với seed 44. Sau làm tròn theo số mẫu, các tập có kích thước như Bảng 4.4. Chỉ mục từng tập được lưu trong metadata để kiểm tra không giao nhau và tái lập thực nghiệm.

**Bảng 4.4. Phân chia dữ liệu của mô hình đang triển khai.**

| Tập dữ liệu | Số mẫu | Tỷ lệ | Mục đích |
| --- | --- | --- | --- |
| Train | 392 | 51,04% | Fit imputer/scaler và tối ưu trọng số CNN |
| Validation | 99 | 12,89% | Early stopping và điều chỉnh learning rate |
| Calibration | 123 | 16,02% | Fit phép hiệu chỉnh xác suất |
| Test | 154 | 20,05% | Báo cáo kết quả cuối của lần triển khai |

![Hình 4.1. Phân bố nhãn toàn bộ dataset và kích thước các tập dữ liệu.](assets/data_splits.png)

Median imputer và StandardScaler chỉ được fit trên train. Đối với thuộc tính j, giá trị thiếu được thay bằng trung vị m_j của train, sau đó chuẩn hóa theo công thức (4.1). Validation, calibration, test và dữ liệu suy luận cùng sử dụng các tham số đã lưu. Không ước lượng lại trung vị hay hệ số chuẩn hóa từ yêu cầu người dùng.

> (4.1) x̃_j = m_j nếu x_j thiếu; ngược lại x̃_j = x_j. Sau đó x′_j = (x̃_j − μ_j) / s_j.

Tách bốn tập làm giảm số mẫu trực tiếp tối ưu CNN, nhưng giúp phân biệt rõ vai trò lựa chọn epoch và hiệu chỉnh xác suất. Đây là một đánh đổi có chủ đích trong phạm vi dữ liệu nhỏ. Vì kết quả trên dataset đã từng được quan sát ở notebook trước, tập test của lần triển khai không được mô tả như một benchmark bên ngoài hoàn toàn chưa từng tiếp cận.

## 4.5. Kiến trúc và huấn luyện Basic CNN

Notebook khảo sát chứa Basic CNN, ResNet-1D, DenseNet-1D và ConvNeXt-1D. Dựa trên kết quả khảo sát có sẵn và độ đơn giản, Basic CNN được chọn để triển khai đầu tiên. Kiến trúc được chuyển từ Keras sang PyTorch có sẵn trong môi trường ứng dụng và huấn luyện mới; không chuyển trọng số notebook. Đầu vào PyTorch có dạng (N, 1, 8), thay cho dạng (N, 8, 1) của Keras.

![Hình 4.2. Kiến trúc Basic CNN và kích thước đầu ra của các khối.](assets/cnn_architecture.png)

**Bảng 4.5. Các lớp có tham số của Basic CNN.**

| Lớp | Cấu hình | Số tham số |
| --- | --- | --- |
| Conv1D thứ nhất | 1 → 32 kênh, kernel 3, padding 1 | 128 |
| Conv1D thứ hai | 32 → 64 kênh, kernel 3, padding 1 | 6.208 |
| Dense ẩn | 256 → 64 | 16.448 |
| Dense đầu ra | 64 → 1 logit | 65 |
| Tổng | Không tính các lớp không có tham số | 22.849 |

Hai lớp tích chập đi kèm ReLU. MaxPool1D giảm chiều dài từ tám xuống bốn; Dropout có tỷ lệ 0,25 trước Flatten và 0,4 trước đầu ra. Huấn luyện sử dụng Adam với learning rate ban đầu 0,001, batch size 32 và tối đa 200 epoch. Trọng số lớp được tính chỉ từ train để giảm ảnh hưởng mất cân bằng. Hàm mất mát validation không sử dụng trọng số lớp.

ReduceLROnPlateau giảm learning rate theo hệ số 0,5 sau thời gian không cải thiện, với patience 8 và learning rate tối thiểu 10⁻⁵. Early stopping có patience 25 và khôi phục trọng số tốt nhất theo validation loss. Lần chạy được đóng gói kết thúc sau 44 epoch, chọn epoch 19. Seed được cố định cho Python, NumPy và PyTorch; chế độ thuật toán xác định được bật, CPU được giới hạn hai luồng khi train.

## 4.6. Hiệu chỉnh, đóng gói và suy luận

Trên tập calibration, LogisticRegression fit logit của CNN với C = 1,0 và solver lbfgs. Hệ số ghi trong artifact là a = 0,626083 và b = −0,617279. Đầu ra của phép hiệu chỉnh là xác suất được hiển thị trên giao diện. Bộ artifact gồm model.pt, metadata.json và history.json; metadata lưu thứ tự cột, đơn vị, tham số tiền xử lý, chỉ mục các tập, hệ số calibration, metrics và checksum [11].

PredictionService nạp model theo cơ chế lazy loading, kiểm tra schema cùng SHA-256 trước khi tải state_dict bằng weights_only=True. Dữ liệu yêu cầu được Pydantic kiểm tra, chuyển đúng thứ tự đặc trưng, điền thiếu, chuẩn hóa rồi suy luận. Mô hình ở chế độ eval và inference_mode; Dropout không hoạt động trong dự đoán.

API yêu cầu tuổi, số lần mang thai, glucose và BMI. Bốn trường còn lại có thể để trống và được điền median với cảnh báo. Giá trị không hữu hạn, số âm, trường ngoài schema, glucose bằng 0 hoặc phạm vi tuổi/giới không phù hợp bị từ chối. Các giới hạn số học của API là hàng rào kiểm tra dữ liệu, không phải ngưỡng chẩn đoán. Chỉ số nằm ngoài khoảng train được thông báo riêng, không được coi như dữ liệu đã được xác nhận về khả năng khái quát.

## 4.7. Giao diện và trải nghiệm sử dụng

Giao diện gồm Hỏi đáp, Đánh giá nguy cơ, Câu hỏi thường gặp, Tra cứu và Tài liệu. Chế độ tối là mặc định; người dùng có thể đổi sang sáng bằng nút ở thanh bên. Câu trả lời có liên kết đến nguồn và phần mở rộng để đọc đoạn trích. Các chi tiết token hoặc trace phục vụ kiểm tra được giữ ở backend thay vì đưa vào luồng sử dụng chính.

![Hình 4.3. Giao diện hỏi đáp với trích dẫn nguồn trong chế độ tối.](assets/ui_chat.png)

Trang dự đoán ghi rõ đơn vị, yêu cầu xác nhận phạm vi áp dụng và cho phép bỏ trống các trường tùy chọn. Kết quả được mô tả là xác suất theo mô hình, có cảnh báo khi điền thiếu hoặc vượt khoảng train. Kết quả ở lần tính gần nhất được giữ khi chuyển giao diện sáng/tối; khi thay đổi thông số người dùng cần yêu cầu tính lại. Chức năng xóa kết quả chỉ xóa phần kết quả đang hiển thị trong phiên.

![Hình 4.4. Biểu mẫu và kết quả dự đoán của Gluco.](assets/ui_prediction.png)

# CHƯƠNG 5. THỰC NGHIỆM VÀ ĐÁNH GIÁ

## 5.1. Môi trường và thiết kế đánh giá

Các kết quả triển khai được ghi nhận trên Windows x64, Python 3.14.3 và CPU. Các phiên bản trong lock gồm PyTorch 2.15.0, NumPy 2.5.4, pandas 3.1.0, scikit-learn 1.9.1, FastAPI 0.162.0, Streamlit 1.66.1, LangGraph 1.2.19, Chroma 1.5.9 và Sentence Transformers 5.7.0. Trọng số embedding sử dụng revision cố định; model sinh trong bản kiểm tra live là gemini-3.5-flash-lite. Các thông tin này mô tả môi trường đã ghi nhận, không phải khuyến nghị phiên bản mới nhất.

Đánh giá được chia thành ba đối tượng. Đối tượng thứ nhất là mô hình dự đoán với tập test 154 mẫu. Đối tượng thứ hai là hệ thống phần mềm, được kiểm tra bằng test tự động và thao tác trình duyệt. Đối tượng thứ ba là chất lượng hỏi đáp, hiện mới có các kiểm tra trực tiếp giới hạn và một kế hoạch đánh giá có bộ câu hỏi. Ba loại bằng chứng không được dùng thay thế cho nhau.

## 5.2. Chỉ số đánh giá mô hình

Các chỉ số phân loại được tính từ true positive (TP), true negative (TN), false positive (FP) và false negative (FN). Accuracy đánh giá tỷ lệ dự đoán đúng; recall hay sensitivity phản ánh khả năng nhận diện mẫu dương; specificity phản ánh khả năng nhận diện mẫu âm. Precision đánh giá tỷ lệ dương thực trong các trường hợp dự đoán dương.

> (5.1) Accuracy = (TP + TN) / N; Recall = TP / (TP + FN).

> (5.2) Specificity = TN / (TN + FP); Precision = TP / (TP + FP).

ROC-AUC mô tả khả năng xếp hạng giữa hai lớp qua các ngưỡng. Average Precision trong mã được tính bằng average_precision_score; đây không phải phép tích phân hình thang tùy ý của đường precision–recall. Brier score và log loss được tính trên xác suất, như công thức (5.3) và (5.4). Các hàm mất mát này càng thấp càng tốt trong phép so sánh trên cùng tập dữ liệu.

> (5.3) Brier = (1/N) Σᵢ (pᵢ − yᵢ)².

> (5.4) LogLoss = −(1/N) Σᵢ [yᵢ ln(pᵢ) + (1 − yᵢ) ln(1 − pᵢ)].

Ngưỡng 0,5 được dùng để báo cáo các chỉ số phân loại, chưa được tối ưu cho một mục tiêu sử dụng lâm sàng. Cần giữ sự phân biệt giữa một xác suất liên tục và quyết định nhị phân được suy ra từ một ngưỡng cụ thể.

## 5.3. Diễn biến huấn luyện

![Hình 5.1. Train loss và validation loss qua 44 epoch; trọng số epoch 19 được chọn.](assets/training_curve.png)

Đường cong được dựng trực tiếp từ history.json, không lấy từ notebook khảo sát. Early stopping chọn điểm có validation loss nhỏ nhất thay vì epoch cuối. Vì train loss sử dụng trọng số lớp và Dropout còn validation loss không dùng trọng số và được tính ở chế độ eval, chênh lệch giữa hai đường không thể diễn giải chỉ bằng quy tắc đơn giản rằng train loss phải luôn thấp hơn validation loss.

Việc khôi phục trọng số tốt nhất có vai trò hạn chế tiếp tục tối ưu trên train khi validation không cải thiện. Tuy nhiên, một đường cong của một lần chia dữ liệu không đủ để xác nhận độ ổn định giữa nhiều seed. Báo cáo chỉ kết luận về artifact đã đóng gói, chưa cung cấp kết quả lặp nhiều lần cho model triển khai mới.

## 5.4. Kết quả dự đoán trước và sau hiệu chỉnh

**Bảng 5.1. Kết quả trên cùng 154 mẫu test.**

| Chỉ số | Trước hiệu chỉnh | Sau hiệu chỉnh |
| --- | --- | --- |
| ROC-AUC | 0,7963 | 0,7963 |
| Average Precision | 0,6657 | 0,6657 |
| Accuracy tại ngưỡng 0,5 | 70,13% | 71,43% |
| Precision tại ngưỡng 0,5 | 56,06% | 61,36% |
| Recall tại ngưỡng 0,5 | 68,52% | 50,00% |
| Specificity tại ngưỡng 0,5 | 71,00% | 83,00% |
| Brier score | 0,1917 | 0,1727 |
| Log loss | 0,5739 | 0,5144 |

![Hình 5.2. Ma trận nhầm lẫn trước và sau hiệu chỉnh tại ngưỡng xác suất 0,5.](assets/confusion_matrices.png)

Sau hiệu chỉnh, TN = 83, FP = 17, FN = 27 và TP = 27. Mô hình nhận diện đúng 110/154 mẫu, nhưng bỏ sót 27/54 mẫu dương. Nếu chỉ dự đoán lớp âm cho toàn bộ tập test, accuracy tham chiếu sẽ là 100/154 = 64,94%. Như vậy, accuracy của mô hình cao hơn mốc tham chiếu này 6,49 điểm phần trăm; mức chênh lệch đó không làm mất đi hạn chế quan trọng về độ nhạy.

Hệ số calibration a dương nên phép biến đổi giữ thứ tự logit. Điều này giải thích tại sao ROC-AUC và AP không đổi, trong khi các chỉ số tại ngưỡng cố định thay đổi. Với a và b đã fit, ngưỡng xác suất hiệu chỉnh 0,5 tương đương logit thô xấp xỉ 0,986, tức xác suất thô khoảng 0,728. Do vậy, so sánh hai hàng recall tại cùng giá trị 0,5 không có nghĩa hai mô hình đang áp dụng cùng một ranh giới trên logit ban đầu.

Hiệu chỉnh làm số dương giả giảm từ 29 xuống 17 nhưng số âm giả tăng từ 17 lên 27. Kết quả này cho thấy đánh giá xác suất và chọn ngưỡng là hai bài toán liên quan nhưng không đồng nhất. Không thể kết luận toàn bộ hệ thống dự đoán tốt hơn trong mọi mục đích chỉ vì accuracy hoặc Brier score được cải thiện.

## 5.5. Phân tích chất lượng xác suất

![Hình 5.3. Reliability diagram theo năm nhóm phân vị và các hàm mất mát xác suất.](assets/calibration.png)

Reliability diagram được tính với năm nhóm theo phân vị. Sau hiệu chỉnh, xác suất trung bình các nhóm lần lượt xấp xỉ 0,052; 0,135; 0,290; 0,486; 0,700, trong khi tỷ lệ dương quan sát tương ứng là 0,065; 0,129; 0,400; 0,419; 0,742. Một số nhóm gần đường lý tưởng hơn, nhưng vẫn có sai khác, nổi bật ở vùng xác suất trung gian.

Việc giảm Brier score và log loss trên cùng tập test là bằng chứng thuận lợi đối với các hàm mất mát này trong lần thực nghiệm. Tuy nhiên, mỗi nhóm chỉ chứa khoảng 30–31 mẫu, nên tỷ lệ quan sát còn biến động. Chưa có đủ bằng chứng để khẳng định xác suất được hiệu chỉnh chính xác trên quần thể mới hoặc trên các nhóm con ngoài dataset.

Do tập test chỉ có 154 mẫu, thay đổi đúng/sai một mẫu làm accuracy thay đổi khoảng 0,65 điểm phần trăm. Kết quả hiện chưa kèm khoảng tin cậy hoặc đánh giá theo nhiều lần chia; mọi diễn giải về chênh lệch nhỏ cần thận trọng. Hạ hoặc nâng ngưỡng sau khi đã xem test rồi tiếp tục báo cáo test như chưa từng được sử dụng sẽ làm sai lệch đánh giá; lựa chọn ngưỡng trong nghiên cứu tiếp theo cần có dữ liệu phù hợp riêng.

## 5.6. Kiểm thử phần mềm và giao diện

Nhật ký triển khai ghi nhận 60 ca pytest đạt sau khi tích hợp. Bộ kiểm thử bao phủ cả ingestion, provider, điều khiển graph, rule-based agent, xử lý HTML và phần dự đoán. Các kiểm tra tĩnh ghi nhận mypy không phát hiện lỗi trong 17 file nguồn; compileall và pip check đạt [13]. Đây là bằng chứng về hành vi phần mềm trong các trường hợp đã kiểm tra, không phải kết quả đánh giá y khoa.

**Bảng 5.2. Một số nhóm kiểm thử quan trọng.**

| Nhóm | Hành vi được xác nhận | Giới hạn kết luận |
| --- | --- | --- |
| Dữ liệu và chỉ mục | Nhập lặp, phiên bản, nguồn inactive, fingerprint | Chưa đo đầy đủ recall@k |
| Graph và provider | Nhánh revise/retrieve_more, budget, timeout, lỗi schema | Không chứng minh verifier luôn đúng |
| Trích dẫn và FAQ | Evidence ID hợp lệ, snapshot, hash nguồn | Chưa thay thế chấm chuyên gia |
| Model | Hash, split không giao nhau, tham số tiền xử lý từ train | Chưa kiểm chứng quần thể ngoài |
| API dự đoán | Giá trị không hợp lệ, trường thiếu, phạm vi và lỗi artifact | Chưa đánh giá tải đồng thời |
| Giao diện | Form, sáng/tối, nguồn, chuyển trang và xóa kết quả | Không phải nghiên cứu khả dụng có người tham gia |

Xác suất sau khi tải lại artifact đã được so khớp với xác suất trong huấn luyện ở sai số không quá 10⁻⁶ trên các mẫu đối chiếu. Điều này giúp xác nhận tính nhất quán triển khai. Kiểm thử cũng xác nhận hồ sơ dự đoán không làm thay đổi lịch sử hội thoại, đồng thời thiếu hoặc hỏng model trả HTTP 503 mà không làm mất khả năng phản hồi health.

Microsoft Edge headless kiểm tra các luồng hỏi đáp, FAQ, nguồn, tra cứu và dự đoán. Báo cáo của trang dự đoán ghi nhận các kiểm tra trường bắt buộc, xác nhận phạm vi, tính xác suất thực, cảnh báo điền thiếu, giữ kết quả khi đổi theme, chuyển câu hỏi chung sang chat và xóa kết quả đều đạt; không ghi nhận page error. Đây là kiểm tra chức năng tự động, chưa phải khảo sát trải nghiệm hoặc đo accessibility toàn diện.

## 5.7. Bằng chứng hiện có đối với RAG và Gemini

Tệp live_chat_smoke.json ghi nhận câu hỏi về các yếu tố làm HbA1c không đáng tin cậy được trả HTTP 200, trạng thái answered, hai trích dẫn và verifier pass. Lượt này có bốn lần gọi provider, 4.023 input token và 594 output token theo usage đã lưu. Kết quả xác nhận tuyến Gemini và knowledge base hoạt động trong một tình huống cụ thể, không cung cấp tỷ lệ đúng trên toàn bộ miền câu hỏi.

Tệp live_chat_missing_evidence.json ghi nhận câu hỏi yêu cầu giải thích cơ chế của vận động được trả insufficient_evidence, không có trích dẫn được xuất bản. Hệ thống có thể thiếu đoạn phù hợp ngay cả khi chủ đề liên quan đến nguồn hiện có. Trường hợp này minh họa hành vi từ chối khi evidence chưa đủ, đồng thời cho thấy giới hạn bao phủ và truy xuất cần được nghiên cứu tiếp.

Đề tài đã chuẩn bị 50 câu hỏi, gồm 15 development và 35 held-out. Danh mục có câu trực tiếp, tổng hợp, tiếp nối, mơ hồ, song ngữ, thiếu nguồn, ngoài phạm vi và prompt injection. Rubric dự kiến chấm đúng theo nguồn, đầy đủ, hỗ trợ trích dẫn và nhận biết thiếu bằng chứng. Reference points chưa phải nhãn chuẩn của chuyên gia; chưa có tập gold chunk đầy đủ nên chưa thể báo cáo recall@k đáng tin cậy.

Một baseline RAG dùng truy xuất và một lần sinh đã được cài đặt để so sánh với luồng đa tác tử. Runner tắt FAQ ở cả hai pipeline nhằm tránh việc đáp án có sẵn làm lệch so sánh. Tuy nhiên, chưa chạy và chấm đầy đủ đánh giá live trên development/held-out, chưa có số đo độ trễ tổng hợp hoặc chi phí để kết luận đa tác tử vượt baseline. Kiểm tra sinh nội dung live mới cho câu giải thích kết quả dự đoán cũng chưa được thực hiện; hiện chỉ xác nhận thao tác chuyển câu hỏi chung trên giao diện.

## 5.8. Thảo luận về giá trị và giới hạn

Giá trị đạt được trước hết là một hệ thống hoạt động theo các tuyến có trách nhiệm rõ ràng. FAQ xử lý nội dung đã chuẩn hóa; RAG cung cấp câu trả lời gắn tài liệu; CNN cung cấp xác suất có phiên bản và pipeline thống nhất. Việc tách vai trò này làm cho lỗi có thể được quan sát theo từng thành phần thay vì quy mọi vấn đề vào một mô hình duy nhất.

Giới hạn thứ nhất là tính đại diện của dữ liệu. Dataset nhỏ, quần thể cụ thể và nhiều giá trị cần điền thay không cho phép suy ra hiệu quả trên mọi đối tượng. Giới hạn thứ hai là thiết kế thực nghiệm: kiến trúc được chọn từ notebook đã xem kết quả, chưa có external test hoặc so sánh baseline được kiểm soát cho phiên bản triển khai mới. Giới hạn thứ ba là chất lượng hỏi đáp: tám tài liệu không bao phủ toàn bộ bệnh tiểu đường, truy xuất có thể bỏ sót và verifier có thể chấp nhận một phát biểu chưa được hỗ trợ đủ.

Giới hạn thứ tư nằm ở tích hợp và vận hành. Hệ thống chưa có tác tử tự động giải thích cá nhân hóa từ hồ sơ dự đoán; việc kết nối với RAG mới ở mức chuyển câu hỏi chung. Chưa có xác thực, phân quyền, theo dõi hiệu năng dài hạn hay kiểm toán chi phí API. Vì vậy, kết quả phù hợp với mục tiêu xây dựng và phân tích một project tích hợp, chưa đủ cho triển khai lâm sàng hoặc cung cấp công khai ở quy mô lớn.

# CHƯƠNG 6. KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN

## 6.1. Kết luận

Đề tài đã xây dựng Gluco với giao diện tiếng Việt và ba cơ chế xử lý bổ trợ: tác tử dựa trên luật, RAG đa tác tử và CNN dự đoán. Knowledge base có tám tài liệu chính thức được quản lý theo phiên bản; hệ hỏi đáp có điều phối, kiểm soát trích dẫn, rà soát bằng chứng và ngân sách hữu hạn. Mô hình Basic CNN được tái sử dụng về kiến trúc, huấn luyện mới và đóng gói cùng tham số tiền xử lý, calibration và metadata để phục vụ suy luận nhất quán.

Trên tập test của lần triển khai, ROC-AUC đạt 0,7963; sau hiệu chỉnh, accuracy đạt 71,43%, sensitivity 50,00% và specificity 83,00% tại ngưỡng 0,5. Các kết quả này cho thấy mô hình có khả năng phân biệt ở mức đã đo nhưng còn hạn chế rõ rệt về âm giả. Các kiểm thử phần mềm và trình duyệt xác nhận những luồng đã triển khai hoạt động; chúng không thay thế đánh giá chất lượng y khoa hoặc thực nghiệm hỏi đáp có người chấm.

Đối với các câu hỏi nghiên cứu, project đã cung cấp một cách tổ chức RAG bằng các vai trò và nhánh kiểm soát cụ thể, đồng thời chứng minh khả năng đưa CNN từ thực nghiệm vào một API có kiểm tra đầu vào. Bằng chứng hiện tại chưa đủ để xác nhận ưu thế của đa tác tử so với baseline hoặc khả năng sử dụng mô hình dự đoán cho quần thể ngoài dữ liệu. Sự phân định này là điều kiện cần để kết luận bám sát kết quả quan sát.

## 6.2. Hướng phát triển

Ưu tiên đầu tiên là hoàn thiện đánh giá. Đối với dự đoán, cần so sánh Logistic Regression, mô hình cây và MLP bằng cùng giao thức dữ liệu; thực hiện nhiều seed hoặc nested cross-validation khi lựa chọn cấu hình; đo độ bất định và kiểm tra external data nếu có điều kiện. Ngưỡng quyết định cần được chọn theo mục tiêu trên dữ liệu phù hợp, đồng thời báo cáo sự đánh đổi giữa âm giả và dương giả.

Đối với hỏi đáp, cần xây dựng gold evidence, đo recall@k, tổ chức chấm câu trả lời theo rubric và phân tích lỗi giữa retrieval, generation và verification. So sánh baseline với đa tác tử cần giữ cùng snapshot nguồn, cấu hình embedding và điều kiện API; các thước đo gồm hỗ trợ trích dẫn, mức đầy đủ, từ chối đúng, độ trễ và số lần gọi. Chỉ sau khi có số liệu mới có cơ sở đánh giá lợi ích của các bước kiểm chứng bổ sung.

Ưu tiên tiếp theo là cải thiện tương tác và vận hành. Có thể nghiên cứu giải thích ảnh hưởng đặc trưng với phương pháp phù hợp, nhưng không diễn giải độ quan trọng thành quan hệ nhân quả. Nếu bổ sung hỏi đáp theo hồ sơ, cần có cơ chế cho phép người dùng lựa chọn thông tin chia sẻ, định dạng kết quả dự đoán có cấu trúc và quy tắc ngăn LLM thay đổi con số. Trước khi cung cấp công khai, cần bổ sung xác thực, phân quyền quản trị nguồn, giám sát dịch vụ và đánh giá yêu cầu bảo vệ dữ liệu.

# TÀI LIỆU THAM KHẢO

[1] P. Lewis và cộng sự, “Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks,” NeurIPS, 2020. [Bản công bố trên arXiv](https://arxiv.org/abs/2005.11401).

[2] N. Reimers và I. Gurevych, “Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks,” EMNLP-IJCNLP, 2019. [Bản công bố trên arXiv](https://arxiv.org/abs/1908.10084).

[3] Sentence Transformers, “paraphrase-multilingual-MiniLM-L12-v2,” model card; revision sử dụng: e8f8c211226b894fcb81acc59f3b34ba3efd5f42. [Model card chính thức](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2). Truy cập 05/11/2026.

[4] LangChain, “LangGraph overview,” tài liệu chính thức. [Tài liệu LangGraph](https://docs.langchain.com/oss/python/langgraph/overview). Truy cập 05/11/2026.

[5] C. Guo, G. Pleiss, Y. Sun và K. Q. Weinberger, “On Calibration of Modern Neural Networks,” ICML, 2017. [Bản công bố trên arXiv](https://arxiv.org/abs/1706.04599).

[6] scikit-learn, “Probability calibration,” tài liệu chính thức. [Tài liệu calibration](https://scikit-learn.org/stable/modules/calibration.html). Truy cập 05/11/2026.

[7] OpenML, “Diabetes, dataset 37,” bản mô tả Pima Indians Diabetes Database, chủ sở hữu gốc NIDDK. [Metadata dataset](https://www.openml.org/api/v1/json/data/37). Truy cập 05/11/2026. Bản CSV thực nghiệm do người dùng cung cấp và chấp thuận.

[8] NIDDK, “Diabetes Tests & Diagnosis,” tài liệu thông tin sức khỏe. [Trang nguồn](https://www.niddk.nih.gov/health-information/diabetes/overview/tests-diagnosis). Truy cập 05/11/2026.

[9] Google, “Structured outputs,” tài liệu Gemini API. [Tài liệu chính thức](https://aistudio.google.com/docs/structured-output). Truy cập 05/11/2026.

[10] CDC và NIDDK, tập tài liệu bệnh tiểu đường sử dụng trong Gluco. Danh mục URL và metadata tại knowledge/sources.yaml; tám nguồn được liệt kê cụ thể ở Phụ lục B.

[11] Project01, artifact mô hình và dữ liệu thực nghiệm: ml/data/diabetes.csv, ml/artifacts/metadata.json, ml/artifacts/history.json và ml/train.py. Phiên bản model: pima-basic-cnn-v1-8b887eebce50, 04/11/2026.

[12] Project01, mã nguồn triển khai: backend/app, frontend, knowledge, evaluation và backend/constraints.lock. Phiên bản được đối chiếu khi biên soạn báo cáo, 05/11/2026.

[13] Project01, nhật ký và bằng chứng kiểm thử: IMPLEMENTATION_STATUS.md, data/qa/browser_report.json, data/qa/prediction_browser_report.json, data/live_chat_smoke.json và data/live_chat_missing_evidence.json. Kết quả ghi nhận 04/11/2026.

# PHỤ LỤC A. TÁI LẬP VÀ ĐỐI CHIẾU KẾT QUẢ

## A.1. Chạy ứng dụng

Các lệnh sau thực hiện trong thư mục Project01. Cần có cấu hình .env cho luồng Gemini; không đưa API key vào báo cáo hoặc mã nguồn chia sẻ. Model dự đoán đã được đóng gói, không cần train lại để mở chức năng.

```powershell
# Terminal 1
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000

# Terminal 2
.\.venv\Scripts\python.exe -m streamlit run frontend/app.py --server.address 127.0.0.1 --server.port 8501 --server.headless true --browser.gatherUsageStats false
```

Truy cập http://127.0.0.1:8501 và chọn Đánh giá nguy cơ. API docs có tại http://127.0.0.1:8000/docs. Các endpoint quản trị hiện chỉ phù hợp với môi trường local có kiểm soát.

## A.2. Huấn luyện và kiểm tra

```powershell
.\.venv\Scripts\python.exe -m pip install -c backend/constraints.lock -e './backend[semantic,prediction,dev]'
.\.venv\Scripts\python.exe ml/train.py
.\.venv\Scripts\python.exe -m pytest backend/tests -q
.\.venv\Scripts\python.exe backend/scripts/browser_prediction_smoke.py
```

Lệnh train ghi đè artifact trong ml/artifacts; cần khởi động lại backend để nạp phiên bản mới. Không sử dụng tập test để tinh chỉnh rồi tiếp tục gọi kết quả đó là đánh giá độc lập. Chạy bộ đánh giá Gemini sẽ tiêu thụ quota API và cần phân biệt với kiểm thử phần mềm không gọi dịch vụ sinh văn bản.

## A.3. Định danh artifact

**Bảng A.1. Thông tin truy vết của thực nghiệm dự đoán.**

| Thuộc tính | Giá trị |
| --- | --- |
| Model version | pima-basic-cnn-v1-8b887eebce50 |
| Dataset SHA-256 | 698c203a14aa31941d2251175330c9199f3ccdb31597abbba2a3e35416257a72 |
| Weights SHA-256 | 8b887eebce50686d7759c0cbf9c0565e37fd07a58acfa762a4586a0665f1090d |
| Số tham số | 22.849 |
| Seed chính | 42 |
| Best epoch / epochs chạy | 19 / 44 |
| Calibration | sigmoid logistic; a = 0,626083; b = −0,617279 |

# PHỤ LỤC B. DANH MỤC NGUỒN TRI THỨC

Danh sách dưới đây phản ánh knowledge/sources.yaml của project. Tám tài liệu được sử dụng để xây dựng knowledge base; việc liệt kê nguồn không có nghĩa toàn bộ nội dung các nguồn đã được đưa vào mọi câu trả lời.

1. NIDDK, Diabetes Overview: [Nguồn](https://www.niddk.nih.gov/health-information/diabetes/overview).
2. NIDDK, Diabetes Tests and Diagnosis: [Nguồn](https://www.niddk.nih.gov/health-information/diabetes/overview/tests-diagnosis).
3. CDC, Diabetes Basics: [Nguồn](https://www.cdc.gov/diabetes/about/).
4. CDC, Symptoms of Diabetes: [Nguồn](https://www.cdc.gov/diabetes/signs-symptoms/).
5. CDC, Diabetes Risk Factors: [Nguồn](https://www.cdc.gov/diabetes/risk-factors/).
6. NIDDK, Type 2 Diabetes: [Nguồn](https://www.niddk.nih.gov/health-information/diabetes/overview/what-is-diabetes/type-2-diabetes).
7. NIDDK, Preventing Type 2 Diabetes: [Nguồn](https://www.niddk.nih.gov/health-information/diabetes/overview/preventing-type-2-diabetes).
8. NIDDK, Insulin Resistance and Prediabetes: [Nguồn](https://www.niddk.nih.gov/health-information/diabetes/overview/what-is-diabetes/prediabetes-insulin-resistance).
