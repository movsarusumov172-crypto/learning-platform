import XCTest
@testable import LearningPlatform

final class LessonNodePlacementTests: XCTestCase {
    func testPathStartsInTheCenter() {
        XCTAssertEqual(LessonNodePlacement.offset(forLessonAt: 0), 0)
    }

    func testPathSwingsRightThenLeftAndRepeats() {
        let offsets = (0..<8).map { LessonNodePlacement.offset(forLessonAt: $0) }

        XCTAssertGreaterThan(offsets[2], 0)
        XCTAssertLessThan(offsets[6], 0)
        XCTAssertEqual(offsets[2], -offsets[6])
        XCTAssertEqual(LessonNodePlacement.offset(forLessonAt: 8), offsets[0])
        XCTAssertEqual(LessonNodePlacement.offset(forLessonAt: 10), offsets[2])
    }

    func testNeighbouringNodesNeverJumpAcrossTheWholeScreen() {
        let offsets = (0..<16).map { LessonNodePlacement.offset(forLessonAt: $0) }
        let widestStep = zip(offsets, offsets.dropFirst()).map { abs($0 - $1) }.max() ?? 0

        XCTAssertLessThanOrEqual(widestStep, 60)
    }
}
