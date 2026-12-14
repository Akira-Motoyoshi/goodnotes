import Foundation
import Vision

do {
    let imageData = FileHandle.standardInput.readDataToEndOfFile()
    guard !imageData.isEmpty else { throw NSError(domain: "FolioOCR", code: 1) }

    let request = VNRecognizeTextRequest()
    request.recognitionLevel = .accurate
    request.usesLanguageCorrection = true
    let supported = try VNRecognizeTextRequest.supportedRecognitionLanguages(
        for: .accurate, revision: request.revision)
    let languages = ["ja-JP", "en-US"].filter { supported.contains($0) }
    request.recognitionLanguages = languages.isEmpty ? supported : languages

    let handler = VNImageRequestHandler(data: imageData, options: [:])
    try handler.perform([request])
    let lines = (request.results ?? []).compactMap { observation -> String? in
        observation.topCandidates(1).first?.string
    }
    let output: [String: Any] = ["text": lines.joined(separator: "\n"), "lines": lines]
    let json = try JSONSerialization.data(withJSONObject: output, options: [.fragmentsAllowed])
    FileHandle.standardOutput.write(json)
} catch {
    FileHandle.standardError.write(Data(String(describing: error).utf8))
    exit(1)
}
