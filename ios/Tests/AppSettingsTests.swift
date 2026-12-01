import XCTest
@testable import LearningPlatform

final class AppSettingsTests: XCTestCase {
    private let suiteName = "AppSettingsTests"

    override func setUp() {
        super.setUp()
        UserDefaults().removePersistentDomain(forName: suiteName)
    }

    override func tearDown() {
        UserDefaults().removePersistentDomain(forName: suiteName)
        super.tearDown()
    }

    private func makeSettings() -> AppSettings {
        AppSettings(defaults: UserDefaults(suiteName: suiteName)!)
    }

    func testServerIsTheDefaultSource() {
        let settings = makeSettings()

        XCTAssertEqual(settings.dataSource, .server)
        XCTAssertEqual(settings.serverURLString, "http://127.0.0.1:8000")
    }

    func testCurrentPathSurvivesRelaunch() {
        makeSettings().currentPathID = "path-42"

        let afterRelaunch = makeSettings()

        XCTAssertEqual(afterRelaunch.currentPathID, "path-42")
    }

    func testCurrentPathIsKeptSeparatelyForDemoAndServer() {
        let settings = makeSettings()
        settings.currentPathID = "server-path"

        settings.dataSource = .demo
        XCTAssertNil(settings.currentPathID)
        settings.currentPathID = "demo-path"

        settings.dataSource = .server
        XCTAssertEqual(settings.currentPathID, "server-path")
    }

    func testServerURLValidation() throws {
        XCTAssertNoThrow(try ServerURL.parse("http://192.168.0.10:8000"))
        XCTAssertNoThrow(try ServerURL.parse("https://learning.example.com"))
        XCTAssertThrowsError(try ServerURL.parse("192.168.0.10:8000"))
        XCTAssertThrowsError(try ServerURL.parse("ftp://example.com"))
        XCTAssertThrowsError(try ServerURL.parse(""))
    }
}
