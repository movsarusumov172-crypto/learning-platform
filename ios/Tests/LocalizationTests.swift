import XCTest
@testable import LearningPlatform

final class LocalizationTests: XCTestCase {
    override func tearDown() {
        Localization.language = .russian
        super.tearDown()
    }

    func testRussianReturnsTheKeyItself() {
        Localization.language = .russian

        XCTAssertEqual(L("Главная"), "Главная")
        XCTAssertEqual(L("Шаг %ld из %ld", 2, 5), "Шаг 2 из 5")
    }

    func testEnglishUsesTheTableAndFillsArguments() {
        Localization.language = .english

        XCTAssertEqual(L("Главная"), "Home")
        XCTAssertEqual(L("Шаг %ld из %ld", 2, 5), "Step 2 of 5")
        XCTAssertEqual(L("Цель: %@", "боты"), "Goal: боты")
    }

    /// Метки подстановки в переводе те же и в том же порядке, что в русском ключе:
    /// иначе `String(format:)` подставит не то или упадёт.
    func testEveryTranslationKeepsFormatPlaceholders() throws {
        let placeholder = try NSRegularExpression(pattern: "%(@|ld)")
        func placeholders(in text: String) -> [String] {
            let range = NSRange(text.startIndex..., in: text)
            return placeholder.matches(in: text, range: range).compactMap { match in
                Range(match.range, in: text).map { String(text[$0]) }
            }
        }

        for (russian, english) in EnglishStrings.table {
            XCTAssertEqual(placeholders(in: russian), placeholders(in: english), russian)
        }
    }
}
