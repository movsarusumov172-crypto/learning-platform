import Foundation

/// Маршруты Backend из `dev` (`backend/app/api/learning.py`). Мимо остаются диагностика,
/// наставник и аккаунты: они в следующем этапе. `GET .../progress` тоже не нужен: те же
/// числа приходят в карте пути и в ответе на отправку ответов.
struct RemoteLearningRepository: LearningRepository {
    let client: APIClient

    func loadDirections() async throws -> [Direction] {
        let response: DirectionsResponse = try await client.get(["directions"])
        return response.directions
    }

    func createPath(_ request: CreatePathRequest) async throws -> LearningPath {
        try await client.post(["learning-paths"], body: request)
    }

    func loadPath(id: String) async throws -> LearningPath {
        try await client.get(["learning-paths", id])
    }

    func startLesson(pathID: String, lessonID: String) async throws -> Lesson {
        try await client.post(["learning-paths", pathID, "lessons", lessonID, "start"])
    }

    func submit(lessonID: String, answers: [Answer]) async throws -> SubmissionResult {
        try await client.post(
            ["lessons", lessonID, "submissions"],
            body: SubmissionRequest(answers: answers)
        )
    }

    func loadStatistics(pathID: String?) async throws -> PathStatistics? {
        let segments = pathID.map { ["learning-paths", $0, "statistics"] } ?? ["statistics"]
        let statistics: PathStatistics = try await client.get(segments)
        return statistics
    }
}

/// `GET /directions` отдаёт `{ "directions": [...] }`, а не голый массив.
private struct DirectionsResponse: Decodable {
    let directions: [Direction]
}
