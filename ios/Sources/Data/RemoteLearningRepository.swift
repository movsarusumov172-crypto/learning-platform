import Foundation

/// Маршруты из `docs/API_CONTRACT.md`. `GET /learning-paths/{id}/progress` не используется:
/// форма его ответа в контракте не описана, прогресс считается по карте пути.
struct RemoteLearningRepository: LearningRepository {
    let client: APIClient

    func loadDirections() async throws -> [Direction] {
        try await client.get(["directions"])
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
}
