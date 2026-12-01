import XCTest
@testable import LearningPlatform

final class LessonDecodingTests: XCTestCase {
    private func decodeLesson(_ json: String) throws -> Lesson {
        try JSONCoding.makeDecoder().decode(Lesson.self, from: Data(json.utf8))
    }

    private func lessonJSON(blocks: String, contractVersion: String = "1.0") -> String {
        """
        {
          "contract_version": "\(contractVersion)",
          "id": "lesson-1",
          "path_id": "path-1",
          "title": "Variables",
          "status": "in_progress",
          "blocks": [\(blocks)]
        }
        """
    }

    func testBlocksKeepArrayOrder() throws {
        let json = lessonJSON(blocks: """
            { "id": "b3", "type": "text_input", "content": { "prompt": "Q" } },
            { "id": "b1", "type": "theory", "content": { "format": "markdown", "body": "T" } },
            { "id": "b2", "type": "code", "content": { "language": "python", "code": "x = 1" } }
            """)

        let lesson = try decodeLesson(json)

        XCTAssertEqual(lesson.blocks.map(\.id), ["b3", "b1", "b2"])
    }

    func testUnknownBlockTypeIsRejectedWithBlockName() {
        let json = lessonJSON(blocks: """
            { "id": "b1", "type": "video", "content": {} }
            """)

        XCTAssertThrowsError(try decodeLesson(json)) { error in
            guard case DecodingError.dataCorrupted(let context) = error else {
                return XCTFail("Ожидалась ошибка dataCorrupted, получено: \(error)")
            }
            XCTAssertTrue(context.debugDescription.contains("video"))
            XCTAssertTrue(context.debugDescription.contains("b1"))
        }
    }

    func testUnsupportedContractVersionIsRejected() {
        let json = lessonJSON(blocks: "", contractVersion: "2.0")

        XCTAssertThrowsError(try decodeLesson(json))
    }

    func testOnlyInteractiveBlocksAreAnswerable() throws {
        let json = lessonJSON(blocks: """
            { "id": "t", "type": "theory", "content": { "format": "markdown", "body": "T" } },
            { "id": "c", "type": "code", "content": { "language": "python", "code": "x" } },
            { "id": "m", "type": "multiple_choice", "content": {
                "prompt": "Q", "options": [{ "id": "a", "text": "A" }] } },
            { "id": "p", "type": "practice", "content": { "prompt": "Q" } }
            """)

        let lesson = try decodeLesson(json)

        XCTAssertEqual(lesson.answerableBlocks.map(\.id), ["m", "p"])
    }

    func testAnswersEncodeToContractShape() throws {
        let request = SubmissionRequest(answers: [
            Answer(blockId: "choice", value: .option("a")),
            Answer(blockId: "text", value: .text("hello"))
        ])

        let data = try JSONCoding.makeEncoder().encode(request)
        let object = try JSONSerialization.jsonObject(with: data) as? [String: Any]
        let answers = object?["answers"] as? [[String: Any]]

        XCTAssertEqual(answers?[0]["block_id"] as? String, "choice")
        XCTAssertEqual((answers?[0]["value"] as? [String: String])?["option_id"], "a")
        XCTAssertEqual((answers?[1]["value"] as? [String: String])?["text"], "hello")
    }

    func testCreatePathRequestWritesUnusedSourceAsNull() throws {
        let direction = Direction(id: "d1", title: "Programming", specializations: [])
        let request = try CreatePathRequest.make(
            source: .direction(direction),
            specialization: nil,
            customTopic: "",
            level: .beginner,
            goal: "Goal"
        )

        let data = try JSONCoding.makeEncoder().encode(request)
        let object = try JSONSerialization.jsonObject(with: data) as? [String: Any]

        XCTAssertEqual(object?["direction_id"] as? String, "d1")
        XCTAssertTrue(object?["custom_topic"] is NSNull)
        XCTAssertTrue(object?["specialization_id"] is NSNull)
    }

    func testCreatePathRequestRequiresGoalAndTopic() {
        XCTAssertThrowsError(
            try CreatePathRequest.make(
                source: .customTopic,
                specialization: nil,
                customTopic: "  ",
                level: .beginner,
                goal: "Goal"
            )
        )
        XCTAssertThrowsError(
            try CreatePathRequest.make(
                source: .customTopic,
                specialization: nil,
                customTopic: "Chess",
                level: .beginner,
                goal: " "
            )
        )
    }
}
