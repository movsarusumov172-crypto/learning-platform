import XCTest
@testable import LearningPlatform

/// Хранилище в памяти: тесты не трогают связку ключей симулятора.
private final class MemorySecretStorage: SecretStorage {
    var items: [String: Data] = [:]

    func read(account: String) -> Data? { items[account] }
    func write(_ data: Data, account: String) throws { items[account] = data }
    func delete(account: String) { items[account] = nil }
}

private struct FailingSecretStorage: SecretStorage {
    func read(account: String) -> Data? { nil }
    func write(_ data: Data, account: String) throws { throw KeychainError(status: -34018) }
    func delete(account: String) {}
}

final class GuestSessionTests: XCTestCase {
    private let serverURL = URL(string: "http://127.0.0.1:8000")!
    private let token = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQ"

    private func makeResponse(setCookie: String) -> HTTPURLResponse {
        HTTPURLResponse(
            url: serverURL.appendingPathComponent("api/v1/learning-paths"),
            statusCode: 201,
            httpVersion: "HTTP/1.1",
            headerFields: ["Set-Cookie": setCookie]
        )!
    }

    func testGuestCookieIsStoredAndSentBack() throws {
        let store = GuestSessionStore(storage: MemorySecretStorage())
        let cookie = "learning_guest=\(token); Max-Age=2592000; Path=/api/v1; HttpOnly"

        try store.update(from: makeResponse(setCookie: cookie), serverURL: serverURL)

        XCTAssertEqual(store.cookieHeader(for: serverURL), "learning_guest=\(token)")
    }

    func testGuestCookieSurvivesRelaunch() throws {
        let storage = MemorySecretStorage()
        let cookie = "learning_guest=\(token); Max-Age=2592000; Path=/api/v1; HttpOnly"
        try GuestSessionStore(storage: storage)
            .update(from: makeResponse(setCookie: cookie), serverURL: serverURL)

        let afterRelaunch = GuestSessionStore(storage: storage)

        XCTAssertEqual(afterRelaunch.cookieHeader(for: serverURL), "learning_guest=\(token)")
    }

    func testCookieIsKeptPerServer() throws {
        let store = GuestSessionStore(storage: MemorySecretStorage())
        let cookie = "learning_guest=\(token); Max-Age=2592000; Path=/api/v1"
        try store.update(from: makeResponse(setCookie: cookie), serverURL: serverURL)

        let otherServer = URL(string: "http://192.168.0.10:8000")!

        XCTAssertNil(store.cookieHeader(for: otherServer))
    }

    func testExpiredCookieIsDropped() throws {
        var currentTime = Date()
        let store = GuestSessionStore(storage: MemorySecretStorage(), now: { currentTime })
        let cookie = "learning_guest=\(token); Max-Age=60; Path=/api/v1"
        try store.update(from: makeResponse(setCookie: cookie), serverURL: serverURL)

        currentTime = currentTime.addingTimeInterval(120)

        XCTAssertNil(store.cookieHeader(for: serverURL))
    }

    func testDeletedCookieRemovesSession() throws {
        let store = GuestSessionStore(storage: MemorySecretStorage())
        let cookie = "learning_guest=\(token); Max-Age=2592000; Path=/api/v1"
        try store.update(from: makeResponse(setCookie: cookie), serverURL: serverURL)

        // Точная строка, которую Backend шлёт при удалении (Starlette delete_cookie).
        let deletion = "learning_guest=\"\"; expires=Thu, 01 Jan 1970 00:00:00 GMT; "
            + "HttpOnly; Max-Age=0; Path=/api/v1; SameSite=lax"
        try store.update(from: makeResponse(setCookie: deletion), serverURL: serverURL)

        XCTAssertNil(store.cookieHeader(for: serverURL))
    }

    func testFallbackStorageKeepsCookieWhenKeychainIsUnavailable() throws {
        let fallback = MemorySecretStorage()
        let storage = FallbackSecretStorage(primary: FailingSecretStorage(), fallback: fallback)
        let store = GuestSessionStore(storage: storage)
        let cookie = "learning_guest=\(token); Max-Age=2592000; Path=/api/v1"

        try store.update(from: makeResponse(setCookie: cookie), serverURL: serverURL)

        XCTAssertEqual(store.cookieHeader(for: serverURL), "learning_guest=\(token)")
        XCTAssertFalse(fallback.items.isEmpty)
    }
}
