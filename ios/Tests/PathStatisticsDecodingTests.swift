import XCTest
@testable import LearningPlatform

final class PathStatisticsDecodingTests: XCTestCase {
    private func decode(_ json: String) throws -> PathStatistics {
        try JSONCoding.makeDecoder().decode(PathStatistics.self, from: Data(json.utf8))
    }

    /// Новый курс без единого ответа: проценты приходят `null`.
    func testFreshCourseHasNullPercentages() throws {
        let statistics = try decode("""
            {
              "courses": [{ "path_id": "p1", "title": "Основы Python", "total_lessons": 2,
                            "completed_lessons": 0, "remaining_lessons": 2,
                            "completion_percent": null }],
              "total_lessons": 2, "completed_lessons": 0, "remaining_lessons": 2,
              "completion_percent": 0.0,
              "correct_answers": 0, "incorrect_answers": 0, "success_percent": null,
              "activity": [], "strong_topics": [], "weak_topics": [], "errors": []
            }
            """)

        XCTAssertEqual(statistics.totalLessons, 2)
        XCTAssertNil(statistics.successPercent)
        XCTAssertFalse(statistics.hasAnswers)
        XCTAssertTrue(statistics.weakTopics.isEmpty)
    }

    func testWeakTopicsAndAnswersAreRead() throws {
        let statistics = try decode("""
            {
              "total_lessons": 2, "completed_lessons": 1, "remaining_lessons": 1,
              "completion_percent": 50.0,
              "correct_answers": 3, "incorrect_answers": 1, "success_percent": 75.0,
              "activity": [{ "date": "2026-12-01", "attempts": 2,
                             "correct_answers": 3, "incorrect_answers": 1 }],
              "strong_topics": [],
              "weak_topics": [{ "path_id": "p1", "lesson_id": "l1", "title": "Переменные",
                                "correct_answers": 1, "incorrect_answers": 1,
                                "success_percent": 50.0 }],
              "errors": []
            }
            """)

        XCTAssertEqual(statistics.successPercent, 75)
        XCTAssertTrue(statistics.hasAnswers)
        XCTAssertEqual(statistics.weakTopics.map(\.title), ["Переменные"])
    }
}
