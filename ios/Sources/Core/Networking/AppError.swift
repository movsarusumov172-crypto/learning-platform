import Foundation

/// Ошибки приложения. Тексты показываются пользователю, поэтому в них нет секретов:
/// только имя запроса и причина.
enum AppError: LocalizedError {
    case invalidServerURL(String)
    case validation(String)
    case network(request: String, reason: String)
    case server(request: String, status: Int, code: String?, message: String?)
    case decoding(request: String, reason: String)
    case demoData(String)

    var errorDescription: String? {
        switch self {
        case .invalidServerURL(let text):
            return "Адрес сервера «\(text)» не подходит. "
                + "Нужен адрес вида http://192.168.0.10:8000."
        case .validation(let message):
            return message
        case .network(let request, let reason):
            return "Не удалось связаться с сервером (\(request)): \(reason)"
        case .server(let request, let status, _, let message):
            return message ?? "Сервер ответил ошибкой \(status) на запрос \(request)."
        case .decoding(let request, let reason):
            return "Ответ сервера на запрос \(request) не соответствует контракту: \(reason)"
        case .demoData(let reason):
            return "Не удалось прочитать демо-данные: \(reason)"
        }
    }

    var isNotFound: Bool {
        if case .server(_, let status, _, _) = self {
            return status == AppError.notFoundStatus
        }
        return false
    }

    static let notFoundStatus = 404
}

extension DecodingError {
    /// Короткое описание места, где разбор JSON не сошёлся с контрактом.
    var readableDescription: String {
        switch self {
        case .keyNotFound(let key, let context):
            return "нет поля «\(key.stringValue)» (\(context.codingPath.pathText))"
        case .typeMismatch(_, let context), .valueNotFound(_, let context):
            let place = context.codingPath.pathText
            return "неверный тип данных (\(place)): \(context.debugDescription)"
        case .dataCorrupted(let context):
            return "\(context.debugDescription) (\(context.codingPath.pathText))"
        @unknown default:
            return "неизвестная ошибка разбора"
        }
    }
}

private extension Array where Element == CodingKey {
    var pathText: String {
        isEmpty ? "корень" : map(\.stringValue).joined(separator: " → ")
    }
}
