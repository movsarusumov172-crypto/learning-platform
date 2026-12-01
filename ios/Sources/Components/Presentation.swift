import UIKit

/// Тексты и символы для доменных значений. Модели про оформление ничего не знают.
extension LearnerLevel {
    /// Названия и описания уровней — как в онбординге сайта (`onboarding.ts`).
    var title: String {
        switch self {
        case .beginner:
            return L("Начинаю с нуля")
        case .intermediate:
            return L("Уже кое-что знаю")
        case .advanced:
            return L("Хочу углубиться")
        }
    }

    var detail: String {
        switch self {
        case .beginner:
            return L("Пойдём от основ, без сложных терминов")
        case .intermediate:
            return L("Закроем пробелы и добавим практику")
        case .advanced:
            return L("Сосредоточимся на сложных задачах")
        }
    }
}

extension LessonAvailability {
    /// Короткая подпись под узлом урока на тропе.
    var title: String {
        switch self {
        case .locked:
            return L("Закрыт")
        case .available:
            return L("Начать")
        case .inProgress:
            return L("Продолжить")
        case .completed:
            return L("Пройден")
        }
    }
}
