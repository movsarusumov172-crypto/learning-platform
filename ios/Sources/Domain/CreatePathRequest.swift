import Foundation

/// Источник темы пути: контракт требует ровно один из двух вариантов.
enum TopicSource: Hashable, Sendable {
    case direction(Direction)
    case customTopic
}

/// Тело `POST /learning-paths`. Создаётся только через `make`, чтобы не отправить
/// запрос с пустой темой или целью.
struct CreatePathRequest: Encodable, Sendable {
    let directionId: String?
    let specializationId: String?
    let customTopic: String?
    let currentLevel: LearnerLevel
    let learningGoal: String

    private enum CodingKeys: String, CodingKey {
        case directionId
        case specializationId
        case customTopic
        case currentLevel
        case learningGoal
    }

    /// Контракт показывает неиспользуемый источник как `null`, поэтому ключи пишутся всегда.
    func encode(to encoder: Encoder) throws {
        var container = encoder.container(keyedBy: CodingKeys.self)
        try container.encode(directionId, forKey: .directionId)
        try container.encode(specializationId, forKey: .specializationId)
        try container.encode(customTopic, forKey: .customTopic)
        try container.encode(currentLevel, forKey: .currentLevel)
        try container.encode(learningGoal, forKey: .learningGoal)
    }

    static func make(
        source: TopicSource,
        specialization: Specialization?,
        customTopic: String,
        level: LearnerLevel,
        goal: String
    ) throws -> CreatePathRequest {
        let trimmedGoal = goal.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmedGoal.isEmpty else {
            throw AppError.validation(L("Укажите цель обучения."))
        }

        switch source {
        case .direction(let direction):
            return CreatePathRequest(
                directionId: direction.id,
                specializationId: specialization?.id,
                customTopic: nil,
                currentLevel: level,
                learningGoal: trimmedGoal
            )
        case .customTopic:
            let trimmedTopic = customTopic.trimmingCharacters(in: .whitespacesAndNewlines)
            guard !trimmedTopic.isEmpty else {
                throw AppError.validation(L("Укажите тему обучения."))
            }
            return CreatePathRequest(
                directionId: nil,
                specializationId: nil,
                customTopic: trimmedTopic,
                currentLevel: level,
                learningGoal: trimmedGoal
            )
        }
    }
}
