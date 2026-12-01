import XCTest
@testable import LearningPlatform

final class DemoLearningRepositoryTests: XCTestCase {
    private func makeRepository() -> DemoLearningRepository {
        DemoLearningRepository(bundle: Bundle(for: AppDelegate.self))
    }

    private func makePath(in repository: DemoLearningRepository) async throws -> LearningPath {
        let request = try CreatePathRequest.make(
            source: .customTopic,
            specialization: nil,
            customTopic: "Python",
            level: .beginner,
            goal: "Write a program"
        )
        return try await repository.createPath(request)
    }

    func testNewPathOpensOnlyFirstLesson() async throws {
        let repository = makeRepository()

        let path = try await makePath(in: repository)

        XCTAssertEqual(path.allLessons.map(\.status), [.available, .locked, .locked])
    }

    func testLockedLessonCannotBeStarted() async throws {
        let repository = makeRepository()
        let path = try await makePath(in: repository)

        do {
            _ = try await repository.startLesson(pathID: path.id, lessonID: "lesson-types")
            XCTFail("Закрытый урок не должен открываться")
        } catch let error as AppError {
            guard case .server(_, let status, _, _) = error else {
                return XCTFail("Ожидалась серверная ошибка, получено: \(error)")
            }
            XCTAssertEqual(status, 409)
        }
    }

    func testCorrectAnswersCompleteLessonAndUnlockNext() async throws {
        let repository = makeRepository()
        let path = try await makePath(in: repository)
        let lesson = try await repository.startLesson(pathID: path.id, lessonID: "lesson-variables")
        XCTAssertEqual(lesson.status, .inProgress)

        let result = try await repository.submit(
            lessonID: lesson.id,
            answers: [
                Answer(blockId: "var-choice-01", value: .option("a")),
                Answer(blockId: "var-text-01", value: .text("Хранит значение")),
                Answer(blockId: "var-practice-01", value: .text("name = 'Ада'"))
            ]
        )
        let updatedPath = try await repository.loadPath(id: path.id)

        XCTAssertTrue(result.isLessonCompleted)
        XCTAssertEqual(updatedPath.allLessons.map(\.status), [.completed, .available, .locked])
    }

    func testWrongChoiceKeepsLessonOpenAndGivesHint() async throws {
        let repository = makeRepository()
        let path = try await makePath(in: repository)
        _ = try await repository.startLesson(pathID: path.id, lessonID: "lesson-variables")

        let result = try await repository.submit(
            lessonID: "lesson-variables",
            answers: [
                Answer(blockId: "var-choice-01", value: .option("b")),
                Answer(blockId: "var-text-01", value: .text("x")),
                Answer(blockId: "var-practice-01", value: .text("y"))
            ]
        )

        XCTAssertEqual(result.status, .submitted)
        XCTAssertNotNil(result.results.first { $0.blockId == "var-choice-01" }?.hint)
    }

    func testAnswerToInformationalBlockIsRejected() async throws {
        let repository = makeRepository()
        let path = try await makePath(in: repository)
        _ = try await repository.startLesson(pathID: path.id, lessonID: "lesson-variables")

        do {
            _ = try await repository.submit(
                lessonID: "lesson-variables",
                answers: [Answer(blockId: "var-theory-01", value: .text("x"))]
            )
            XCTFail("Теория не принимает ответ")
        } catch let error as AppError {
            guard case .validation = error else {
                return XCTFail("Ожидалась ошибка проверки, получено: \(error)")
            }
        }
    }
}
