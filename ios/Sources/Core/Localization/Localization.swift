import Foundation

/// Язык интерфейса. Названия языков пишутся на самих языках и не переводятся.
enum AppLanguage: String, CaseIterable {
    case russian = "ru"
    case english = "en"

    var nativeName: String {
        switch self {
        case .russian:
            return "Русский"
        case .english:
            return "English"
        }
    }

    /// Язык по умолчанию — английский, если он первый в системе, иначе русский.
    static var systemDefault: AppLanguage {
        let preferred = Locale.preferredLanguages.first ?? ""
        return preferred.hasPrefix("en") ? .english : .russian
    }
}

/// Текущий язык интерфейса. Меняется в настройках; после смены приложение пересобирает
/// экраны (см. `SceneDelegate`), поэтому строки берутся заново.
enum Localization {
    /// Пишется только с главного потока: при запуске и при смене языка в настройках.
    nonisolated(unsafe) static var language = AppLanguage.russian

    static func text(_ russian: String) -> String {
        switch language {
        case .russian:
            return russian
        case .english:
            // Полноту таблицы проверяет CI (`scripts/check_translations.py`), поэтому
            // запасной русский текст на практике не встречается.
            return EnglishStrings.table[russian] ?? russian
        }
    }
}

/// Строка интерфейса на текущем языке. Ключ — русский текст.
func L(_ russian: String) -> String {
    Localization.text(russian)
}

/// Строка с подстановками: `L("Шаг %ld из %ld", 2, 5)`.
func L(_ russianFormat: String, _ arguments: CVarArg...) -> String {
    String(format: Localization.text(russianFormat), arguments: arguments)
}
