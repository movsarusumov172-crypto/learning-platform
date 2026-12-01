import Foundation

/// Всё, что приложению нужно от платформы. Два источника: настоящий сервер и демо-режим.
protocol LearningRepository: Sendable {
    func loadDirections() async throws -> [Direction]
    func createPath(_ request: CreatePathRequest) async throws -> LearningPath
    func loadPath(id: String) async throws -> LearningPath
    func startLesson(pathID: String, lessonID: String) async throws -> Lesson
    func submit(lessonID: String, answers: [Answer]) async throws -> SubmissionResult
    /// Статистика одного курса или, при `pathID == nil`, всех курсов гостя.
    /// `nil` — источник статистику не ведёт (демо), секция статистики не показывается.
    func loadStatistics(pathID: String?) async throws -> PathStatistics?
}
