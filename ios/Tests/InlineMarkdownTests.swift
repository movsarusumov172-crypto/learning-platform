import XCTest
@testable import LearningPlatform

final class InlineMarkdownTests: XCTestCase {
    func testMarkersAreRemovedFromText() {
        let result = InlineMarkdown.attributedString(
            from: "Это **важно** и `код`.",
            style: .body
        )

        XCTAssertEqual(result.string, "Это важно и код.")
    }

    func testCodeKeepsMarkersInsideBold() {
        let result = InlineMarkdown.attributedString(from: "`**x**`", style: .body)

        XCTAssertEqual(result.string, "**x**")
    }
}
