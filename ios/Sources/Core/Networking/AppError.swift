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

    /// Тексты для кодов Backend. Серверные сообщения английские, как и на сайте
    /// (`learning-api.ts`), поэтому пользователю показывается перевод по коду.
    private static func message(forServerCode code: String) -> String? {
        switch code {
        case "generation_unavailable":
            return L("Этот курс пока недоступен. Выберите Python из каталога.")
        case "assessment_unavailable":
            return L("Проверка ответов временно недоступна. Ваши ответы сохранены.")
        case "guest_session_required":
            return L("Гостевая сессия закончилась. Создайте новый курс.")
        case "path_not_found":
            return L("Курс не найден в этой гостевой сессии.")
        case "lesson_not_found":
            return L("Урок не найден.")
        case "lesson_completed":
            return L("Этот урок уже пройден.")
        case "lesson_locked":
            return L("Сначала пройдите предыдущий урок.")
        case "lesson_not_started":
            return L("Сначала откройте урок.")
        case "invalid_answers":
            return L("Сервис не смог принять ответы. Проверьте их и попробуйте снова.")
        case "incomplete_submission":
            return L("Ответьте на все задания перед проверкой.")
        case "direction_not_found":
            return L("Направление больше недоступно. Выберите тему заново.")
        case "origin_not_allowed":
            return L("Сервер не разрешил запрос с этого устройства.")
        case "storage_unavailable":
            return L("Хранилище сервера временно недоступно. Повторите чуть позже.")
        case "invalid_request":
            return L("Сервер не принял запрос. Обновите приложение или повторите позже.")
        case "internal_error":
            return L("На сервере произошла ошибка. Повторите чуть позже.")
        case "http_error":
            return L("Сервер не смог выполнить запрос. Повторите чуть позже.")
        default:
            return nil
        }
    }

    var errorDescription: String? {
        switch self {
        case .invalidServerURL(let text):
            return L(
                "Адрес сервера «%@» не подходит. Нужен адрес вида http://192.168.0.10:8000.",
                text
            )
        case .validation(let message):
            return message
        case .network(let request, let reason):
            return L("Не удалось связаться с сервером (%@): %@", request, reason)
        case .server(let request, let status, let code, let message):
            if let code, let translated = Self.message(forServerCode: code) {
                return translated
            }
            return message ?? L("Сервер ответил ошибкой %ld на запрос %@.", status, request)
        case .decoding(let request, let reason):
            return L("Ответ сервера на запрос %@ не соответствует контракту: %@", request, reason)
        case .guestSessionNotSaved(let request):
            return L(
                "Не удалось сохранить гостевую сессию (%@): курс пропадёт после перезапуска.",
                request
            )
        case .demoData(let reason):
            return L("Не удалось прочитать демо-данные: %@", reason)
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
            return L("нет поля «%@» (%@)", key.stringValue, context.codingPath.pathText)
        case .typeMismatch(_, let context), .valueNotFound(_, let context):
            let place = context.codingPath.pathText
            return L("неверный тип данных (%@): %@", place, context.debugDescription)
        case .dataCorrupted(let context):
            return "\(context.debugDescription) (\(context.codingPath.pathText))"
        @unknown default:
            return L("неизвестная ошибка разбора")
        }
    }
}

private extension Array where Element == CodingKey {
    var pathText: String {
        isEmpty ? L("корень") : map(\.stringValue).joined(separator: " → ")
    }
}
