import UIKit

/// Тексты и символы для доменных значений. Модели про оформление ничего не знают.
extension LearnerLevel {
    /// Названия и описания уровней — как в онбординге сайта (`onboarding.ts`).
    var title: String {
        switch self {
        case .beginner:
            return "Начинаю с нуля"
        case .intermediate:
            return "Уже кое-что знаю"
        case .advanced:
            return "Хочу углубиться"
        }
    }

    var detail: String {
        switch self {
        case .beginner:
            return "Пойдём от основ, без сложных терминов"
        case .intermediate:
            return "Закроем пробелы и добавим практику"
        case .advanced:
            return "Сосредоточимся на сложных задачах"
        }
    }
}

extension LessonAvailability {
    var title: String {
        switch self {
        case .locked:
            return "Откроется после предыдущего урока"
        case .available:
            return "Можно начинать"
        case .inProgress:
            return "В процессе"
        case .completed:
            return "Пройден"
        }
    }

    var symbolName: String {
        switch self {
        case .locked:
            return SymbolName.locked
        case .available:
            return SymbolName.available
        case .inProgress:
            return SymbolName.inProgress
        case .completed:
            return SymbolName.completed
        }
    }

    var symbolColor: UIColor {
        switch self {
        case .locked:
            return .tertiaryLabel
        case .available, .inProgress:
            return Palette.accent
        case .completed:
            return Palette.completedSymbol
        }
    }

    var tileColor: UIColor {
        switch self {
        case .locked:
            return .tertiarySystemFill
        case .available, .inProgress:
            return Palette.accentTile
        case .completed:
            return Palette.completedTile
        }
    }
}
