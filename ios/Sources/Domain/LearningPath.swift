import Foundation

enum LearnerLevel: String, Codable, CaseIterable, Sendable {
    case beginner
    case intermediate
    case advanced
}

enum PathStatus: String, Decodable, Sendable {
    case generating
    case active
    case failed
    case completed
}

/// Доступность урока на карте пути (отдельно от статуса самого урока).
enum LessonAvailability: String, Decodable, Sendable {
    case locked
    case available
    case inProgress = "in_progress"
    case completed
}

struct LessonSummary: Decodable, Hashable, Identifiable, Sendable {
    let id: String
    let title: String
    let status: LessonAvailability
}

struct Stage: Decodable, Hashable, Identifiable, Sendable {
    let id: String
    let title: String
    let lessons: [LessonSummary]
}

struct LearningPath: Decodable, Sendable {
    let id: String
    let title: String
    let topic: String
    let currentLevel: LearnerLevel
    let learningGoal: String
    let status: PathStatus
    let stages: [Stage]

    var allLessons: [LessonSummary] {
        stages.flatMap(\.lessons)
    }

    var completedLessonCount: Int {
        allLessons.filter { $0.status == .completed }.count
    }

    var totalLessonCount: Int {
        allLessons.count
    }

    func lesson(withID lessonID: String) -> LessonSummary? {
        allLessons.first { $0.id == lessonID }
    }

    /// Возвращает копию пути, в которой статусы уроков пересчитаны по порядковому номеру урока.
    func mappingLessonStatuses(
        _ newStatus: (_ lesson: LessonSummary, _ index: Int) -> LessonAvailability
    ) -> LearningPath {
        var flatIndex = 0
        let newStages = stages.map { stage -> Stage in
            let newLessons = stage.lessons.map { lesson -> LessonSummary in
                defer { flatIndex += 1 }
                return LessonSummary(
                    id: lesson.id,
                    title: lesson.title,
                    status: newStatus(lesson, flatIndex)
                )
            }
            return Stage(id: stage.id, title: stage.title, lessons: newLessons)
        }
        return LearningPath(
            id: id,
            title: title,
            topic: topic,
            currentLevel: currentLevel,
            learningGoal: learningGoal,
            status: status,
            stages: newStages
        )
    }

    func withSetup(level: LearnerLevel, goal: String) -> LearningPath {
        LearningPath(
            id: id,
            title: title,
            topic: topic,
            currentLevel: level,
            learningGoal: goal,
            status: status,
            stages: stages
        )
    }
}
