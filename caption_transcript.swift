import Foundation
import Vision
var rows = [[String: Any]]()
let watermarkPattern = "(?i)(抖音号|快手号|小红书号|视频号[:：]|作者[:：]|账号[:：]|关注我|扫码|二维码|douyin|tiktok|kuaishou|xiaohongshu|watermark|@[a-zA-Z0-9_\\u4e00-\\u9fff])"
for (index,path) in CommandLine.arguments.dropFirst().enumerated() {
    let request = VNRecognizeTextRequest()
    request.recognitionLanguages = ["zh-Hans", "en-US"]
    request.recognitionLevel = .accurate
    // Vision coordinates start at the bottom-left: y=0...0.5 is the lower half.
    request.regionOfInterest = CGRect(x: 0, y: 0, width: 1, height: 0.5)
    try VNImageRequestHandler(url: URL(fileURLWithPath:path)).perform([request])
    let selected = (request.results ?? []).compactMap { observation -> (Double, Double, String)? in
        guard let candidate = observation.topCandidates(1).first, candidate.confidence >= 0.4 else { return nil }
        let text = candidate.string.trimmingCharacters(in: .whitespacesAndNewlines)
        let box = observation.boundingBox
        guard box.midX >= 0.12, box.midX <= 0.88 else { return nil }
        guard text.range(of: "[\\u4e00-\\u9fff]", options: .regularExpression) != nil else { return nil }
        guard text.range(of: watermarkPattern, options: .regularExpression) == nil else { return nil }
        return (Double(box.midY), Double(box.minX), text)
    }.sorted { a,b in abs(a.0-b.0)>0.015 ? a.0>b.0 : a.1<b.1 }
    rows.append(["second":Double(index)/2.0, "text":selected.map { $0.2 }.joined(separator:" "), "scope":"lower-half", "watermarkFiltered":true])
}
let data = try JSONSerialization.data(withJSONObject:rows)
print(String(data:data,encoding:.utf8)!)
