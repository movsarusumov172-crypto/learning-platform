import Foundation

/// Значение ответа: `{ "option_id": … }` для выбора и `{ "text": … }` для текстовых блоков.
enum AnswerValue: Encodable, Equatable, Sendable {
    case option(String)
    case text(String)

    private enum CodingKeys: String, CodingKey {
        case optionId
        case text
    }

    func encode(to encoder: Encoder) throws {
        var container = encoder.container(keyedBy: CodingKeys.self)
        switch self {
        case .option(let optionID):
            try container.encode(optionID, forKey: .optionId)
        case .text(let text):
            try container.encode(text, forKey: .text)
        }
    }

    /// Пустой текст и пробелы ответом не считаются.
    var isFilled: Bool {
        switch self {
        case .option:
            return true
        case .text(let text):
            return !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
        }
    }
}

struct Answer: Encodable, Sendable {
    let blockId: String
    let value: AnswerValue
}

struct SubmissionRequest: Encodable, Sendable {
    let answers: [Answer]
}

struct BlockResult: Decodable, Sendable {
    let blockId: String
    let isCorrect: Bool
    let feedback: String
    let hint: String?
}

struct Score: Decodable, Sendable {
    let value: Double
    let maximum: Double
}

struct LessonProgress: Decodable, Sendable {
    let completedLessons: Int
    let totalLessons: Int
}

struct SubmissionResult: Decodable, Sendable {
    let lessonId: String
    let status: LessonProgressStatus
    let score: Score
    let feedback: String
    let results: [BlockResult]
    let progress: LessonProgress

    var isLessonCompleted: Bool {
        status == .completed
    }
}
