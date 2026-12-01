import Foundation

/// Статистика курса из `GET /learning-paths/{id}/statistics` (`backend/app/services/statistics.py`
/// в `dev`). Разбираются только поля, которые показывает приложение.
struct PathStatistics: Decodable, Sendable {
    let totalLessons: Int
    let completedLessons: Int
    let correctAnswers: Int
    let incorrectAnswers: Int
    /// `null`, пока ученик не ответил ни на одно задание.
    let successPercent: Double?
    /// Уроки, в которых были ошибки: их стоит повторить.
    let weakTopics: [TopicStatistics]

    var hasAnswers: Bool {
        correctAnswers + incorrectAnswers > 0
    }
}

struct TopicStatistics: Decodable, Sendable {
    let lessonId: String
    let title: String
    let correctAnswers: Int
    let incorrectAnswers: Int
}
