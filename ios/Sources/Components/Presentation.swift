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
    /// Короткая подпись под узлом урока на тропе.
    var title: String {
        switch self {
        case .locked:
            return "Закрыт"
        case .available:
            return "Начать"
        case .inProgress:
            return "Продолжить"
        case .completed:
            return "Пройден"
        }
    }
}
