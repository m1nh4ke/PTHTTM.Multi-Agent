"""Curated Vietnamese FAQs, pinned to the exact locally reviewed source documents."""
import json

from app.config import ROOT, Settings
from app.repositories import build_repository

NIDDK = "https://www.niddk.nih.gov/health-information/diabetes/overview/"
TESTS = NIDDK + "tests-diagnosis"
PRED = NIDDK + "what-is-diabetes/prediabetes-insulin-resistance"
CDC = "https://www.cdc.gov/diabetes/"


def main():
    repo = build_repository(Settings())
    try:
        documents = {d["source_url"]: d for d in repo.documents()}
    finally:
        repo.close()

    def ref(url, section, anchor):
        return {"source_url": url, "section": section, "anchor": anchor, "reviewed_content_hash": documents[url]["content_hash"]}

    def item(identifier, question, category, aliases, text, refs):
        return {"id": identifier, "question": question, "category": category, "aliases": aliases, "claims": [{"text": text, "references": refs}]}

    entries = [
        item("diabetes-overview", "Bệnh tiểu đường là gì?", "Tổng quan", ["Tiểu đường là gì?", "Đái tháo đường là gì?"],
            "Tiểu đường (đái tháo đường) là bệnh mạn tính liên quan đến cách cơ thể sử dụng glucose. Khi thiếu insulin hoặc sử dụng insulin kém hiệu quả, glucose có thể tích tụ trong máu.", [ref(CDC+"about/", "Overview", "enough insulin")]),
        item("diabetes-types", "Có những loại tiểu đường nào?", "Tổng quan", ["Các loại tiểu đường?"],
            "Ba loại chính thường được nhắc tới là tiểu đường type 1, type 2 và tiểu đường thai kỳ.", [ref(CDC+"about/", "Key points", "three main types")]),
        item("a1c-definition", "HbA1c là gì?", "Xét nghiệm", ["A1C là gì?", "Xét nghiệm HbA1c là gì?"],
            "HbA1c (A1C) là xét nghiệm máu phản ánh mức đường huyết trung bình trong khoảng 3 tháng gần đây. Kết quả được báo cáo theo phần trăm.", [ref(TESTS, "A1C test", "average levels"), ref(TESTS, "A1C test", "percentage")]),
        item("fasting-glucose", "Đường huyết lúc đói là gì?", "Xét nghiệm", ["Xét nghiệm đường huyết lúc đói là gì?", "FPG là gì?"],
            "Xét nghiệm đường huyết lúc đói (FPG) đo glucose tại thời điểm lấy máu. Theo NIDDK, người làm xét nghiệm thường được yêu cầu nhịn ăn ít nhất 8 giờ; có thể uống một ít nước theo hướng dẫn.", [ref(TESTS, "Fasting plasma glucose test", "at least 8 hours")]),
        item("a1c-versus-fpg", "HbA1c khác đường huyết lúc đói như thế nào?", "Xét nghiệm", ["So sánh HbA1c và đường huyết lúc đói", "HbA1c khác đường huyết lúc đói thế nào?"],
            "HbA1c phản ánh đường huyết trung bình khoảng 3 tháng, còn FPG phản ánh đường huyết tại một thời điểm sau khi nhịn ăn. Hai xét nghiệm cung cấp thông tin khác nhau; bác sĩ lựa chọn và diễn giải tùy trường hợp.", [ref(TESTS, "A1C test", "average levels"), ref(TESTS, "Fasting plasma glucose test", "single point")]),
        item("a1c-fasting", "Làm xét nghiệm HbA1c có cần nhịn ăn không?", "Xét nghiệm", ["HbA1c có cần nhịn ăn không?"],
            "Riêng xét nghiệm HbA1c không yêu cầu nhịn ăn. Nếu làm thêm xét nghiệm khác, hãy tuân theo hướng dẫn của cơ sở xét nghiệm.", [ref(TESTS, "A1C test", "eat and drink")]),
        item("prediabetes", "Tiền tiểu đường là gì?", "Tổng quan", ["Tiền đái tháo đường là gì?"],
            "Tiền tiểu đường là tình trạng đường huyết cao hơn bình thường nhưng chưa đạt mức chẩn đoán tiểu đường type 2. Tình trạng này làm tăng nguy cơ type 2, nhưng không phải ai cũng tiến triển thành bệnh.", [ref(PRED, "What are insulin resistance and prediabetes?", "higher than normal"), ref(PRED, "How common is prediabetes?", "not everyone")]),
        item("insulin-resistance", "Đề kháng insulin là gì?", "Tổng quan", ["Kháng insulin là gì?"],
            "Đề kháng insulin xảy ra khi cơ thể đáp ứng với insulin kém hơn bình thường. Insulin là hormone do tuyến tụy tạo ra; đề kháng insulin có thể làm đường huyết tăng.", [ref(PRED, "What are insulin resistance and prediabetes?", "doesn’t respond")]),
        item("diabetes-symptoms", "Các triệu chứng thường gặp của tiểu đường là gì?", "Dấu hiệu", ["Triệu chứng tiểu đường thường gặp?", "Tiểu đường có triệu chứng gì?"],
            "Các dấu hiệu có thể gồm tiểu nhiều, khát hoặc đói hơn, sụt cân không chủ ý, mệt mỏi và nhìn mờ. Triệu chứng đơn lẻ không đủ để tự chẩn đoán; cần được nhân viên y tế đánh giá khi có lo ngại.", [ref(CDC+"signs-symptoms/", "Symptoms", "Frequent urination")]),
        item("type2-prevention", "Có thể phòng ngừa tiểu đường type 2 như thế nào?", "Phòng ngừa", ["Cách phòng ngừa tiểu đường type 2?", "Phòng ngừa tiểu đường type 2 như thế nào?"],
            "Những thay đổi có thể giảm nguy cơ hoặc trì hoãn type 2 gồm ăn uống phù hợp, vận động đều và kiểm soát cân nặng. Nếu chưa quen vận động, nên trao đổi với nhân viên y tế và bắt đầu từ từ.", [ref(NIDDK+"preventing-type-2-diabetes", "How can I lower my chances of developing type 2 diabetes?", "Start slowly")]),
    ]
    target = ROOT / "knowledge/faqs.json"
    target.write_text(json.dumps(entries, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(f"Prepared {len(entries)} FAQs with pinned source hashes.")


if __name__ == "__main__":
    main()
