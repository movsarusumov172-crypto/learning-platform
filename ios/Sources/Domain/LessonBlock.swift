import Foundation

/// Один блок урока. Тип и форма `content` соответствуют `docs/CONTENT_CONTRACT.md` v1.0.
struct LessonBlock: Identifiable, Sendable {
    let id: String
    let content: BlockContent

    /// Ответ принимают только блоки с вопросом; теория и код — информационные.
    var isAnswerable: Bool {
        switch content {
        case .multipleChoice, .textInput, .practice:
            return true
        case .theory, .code:
            return false
        }
    }
}

enum BlockContent: Sendable {
    case theory(TheoryContent)
    case code(CodeContent)
    case multipleChoice(MultipleChoiceContent)
    case textInput(TextInputContent)
    case practice(PracticeContent)
}

struct TheoryContent: Decodable, Sendable {
    let format: String
    let body: String
}

struct CodeContent: Decodable, Sendable {
    let language: String
    let code: String
}

struct ChoiceOption: Decodable, Identifiable, Sendable {
    let id: String
    let text: String
}

struct MultipleChoiceContent: Decodable, Sendable {
    let prompt: String
    let options: [ChoiceOption]
}

struct TextInputContent: Decodable, Sendable {
    let prompt: String
    let placeholder: String?
    let multiline: Bool?

    var isMultiline: Bool { multiline ?? false }
}

struct PracticeContent: Decodable, Sendable {
    let prompt: String
    let language: String?
    let instructions: String?
}

extension LessonBlock: Decodable {
    private enum CodingKeys: String, CodingKey {
        case id
        case type
        case content
    }

    /// Неизвестный тип блока — ошибка, а не пропуск: молчаливый пропуск сломал бы порядок урока.
    init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        let id = try container.decode(String.self, forKey: .id)
        let type = try container.decode(String.self, forKey: .type)

        switch type {
        case "theory":
            content = .theory(try container.decode(TheoryContent.self, forKey: .content))
        case "code":
            content = .code(try container.decode(CodeContent.self, forKey: .content))
        case "multiple_choice":
            content = .multipleChoice(
                try container.decode(MultipleChoiceContent.self, forKey: .content)
            )
        case "text_input":
            content = .textInput(try container.decode(TextInputContent.self, forKey: .content))
        case "practice":
            content = .practice(try container.decode(PracticeContent.self, forKey: .content))
        default:
            throw DecodingError.dataCorruptedError(
                forKey: .type,
                in: container,
                debugDescription: "Неизвестный тип блока «\(type)» (блок \(id))"
            )
        }
        self.id = id
    }
}
