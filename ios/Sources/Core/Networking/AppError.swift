import Foundation

/// Ошибки приложения. Тексты показываются пользователю, поэтому в них нет секретов:
/// только имя запроса и причина.
enum AppError: LocalizedError {
    case invalidServerURL(String)
    case validation(String)
    case network(request: String, reason: String)
    case server(request: String, status: Int, code: String?, message: String?)
    case decoding(request: String, reason: String)
    case guestSessionNotSaved(request: String)
    case demoData(String)

    /// Русские тексты для кодов Backend. Серверные сообщения английские, как и на сайте
    /// (`learning-api.ts`), поэтому пользователю показывается перевод по коду.
    private static let messagesByServerCode = [
        "generation_unavailable": "Этот курс пока недоступен. Выберите Python из каталога.",
        "assessment_unavailable": "Проверка ответов временно недоступна. Ваши ответы сохранены.",
        "guest_session_required": "Гостевая сессия закончилась. Создайте новый курс.",
        "path_not_found": "Курс не найден в этой гостевой сессии.",
        "lesson_not_found": "Урок не найден.",
        "lesson_completed": "Этот урок уже пройден.",
        "lesson_locked": "Сначала пройдите предыдущий урок.",
        "lesson_not_started": "Сначала откройте урок.",
        "invalid_answers": "Сервис не смог принять ответы. Проверьте их и попробуйте снова.",
        "incomplete_submission": "Ответьте на все задания перед проверкой.",
        "direction_not_found": "Направление больше недоступно. Выберите тему заново.",
        "origin_not_allowed": "Сервер не разрешил запрос с этого устройства.",
        "storage_unavailable": "Хранилище сервера временно недоступно. Повторите чуть позже.",
        "invalid_request": "Сервер не принял запрос. Обновите приложение или повторите позже.",
        "internal_error": "На сервере произошла ошибка. Повторите чуть позже.",
        "http_error": "Сервер не смог выполнить запрос. Повторите чуть позже."
    ]

    var errorDescription: String? {
        switch self {
        case .invalidServerURL(let text):
            return "Адрес сервера «\(text)» не подходит. "
                + "Нужен адрес вида http://192.168.0.10:8000."
        case .validation(let message):
            return message
        case .network(let request, let reason):
            return "Не удалось связаться с сервером (\(request)): \(reason)"
        case .server(let request, let status, let code, let message):
            if let code, let translated = Self.messagesByServerCode[code] {
                return translated
            }
            return message ?? "Сервер ответил ошибкой \(status) на запрос \(request)."
        case .decoding(let request, let reason):
            return "Ответ сервера на запрос \(request) не соответствует контракту: \(reason)"
        case .guestSessionNotSaved(let request):
            return "Сервер выдал гостевую сессию, но сохранить её не удалось (\(request)). "
                + "Курс не восстановится после перезапуска."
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

    /// Гостевая сессия потеряна или просрочена: курс с этого устройства больше недоступен.
    var isGuestSessionLost: Bool {
        if case .server(_, _, let code, _) = self {
            return code == "guest_session_required"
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
