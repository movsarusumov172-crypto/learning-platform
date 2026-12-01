import UIKit

/// Тексты и символы для доменных значений. Модели про оформление ничего не знают.
extension LearnerLevel {
    var title: String {
        switch self {
        case .beginner:
            return "Начальный"
        case .intermediate:
            return "Средний"
        case .advanced:
            return "Продвинутый"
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
            return .systemGreen
        }
    }
}
