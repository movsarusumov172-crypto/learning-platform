import Foundation

/// Статус урока для ученика (`not_started`, `in_progress`, `submitted`, `completed`).
enum LessonProgressStatus: String, Decodable, Sendable {
    case notStarted = "not_started"
    case inProgress = "in_progress"
    case submitted
    case completed
}

struct Lesson: Sendable {
    static let supportedContractVersion = "1.0"

    let id: String
    let pathId: String
    let title: String
    let status: LessonProgressStatus
    let blocks: [LessonBlock]

    var answerableBlocks: [LessonBlock] {
        blocks.filter(\.isAnswerable)
    }

    func withStatus(_ newStatus: LessonProgressStatus) -> Lesson {
        Lesson(id: id, pathId: pathId, title: title, status: newStatus, blocks: blocks)
    }
}

extension Lesson: Decodable {
    private enum CodingKeys: String, CodingKey {
        case contractVersion
        case id
        case pathId
        case title
        case status
        case blocks
    }

    init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)

        let contractVersion = try container.decodeIfPresent(String.self, forKey: .contractVersion)
        if let contractVersion, contractVersion != Lesson.supportedContractVersion {
            throw DecodingError.dataCorruptedError(
                forKey: .contractVersion,
                in: container,
                debugDescription: "Версия контракта урока \(contractVersion) не поддерживается"
            )
        }

        id = try container.decode(String.self, forKey: .id)
        pathId = try container.decode(String.self, forKey: .pathId)
        title = try container.decode(String.self, forKey: .title)
        status = try container.decode(LessonProgressStatus.self, forKey: .status)
        blocks = try container.decode([LessonBlock].self, forKey: .blocks)
    }
}
