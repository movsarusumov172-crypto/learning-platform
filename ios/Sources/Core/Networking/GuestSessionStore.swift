import Foundation
import OSLog
import Security

/// Хранилище секрета по ключу. Нужно, чтобы гостевую сессию можно было подменить в тестах.
protocol SecretStorage {
    func read(account: String) -> Data?
    func write(_ data: Data, account: String) throws
    func delete(account: String)
}

struct KeychainError: Error {
    let status: OSStatus
}

/// Связка ключей iOS. Гостевой токен — это пропуск к чужому прогрессу, поэтому он хранится
/// здесь, а не в `UserDefaults`.
struct KeychainSecretStorage: SecretStorage {
    private let service: String

    init(service: String = "learning-platform.guest-session") {
        self.service = service
    }

    func read(account: String) -> Data? {
        var query = baseQuery(account: account)
        query[kSecReturnData as String] = true
        query[kSecMatchLimit as String] = kSecMatchLimitOne

        var result: CFTypeRef?
        guard SecItemCopyMatching(query as CFDictionary, &result) == errSecSuccess else {
            return nil
        }
        return result as? Data
    }

    func write(_ data: Data, account: String) throws {
        delete(account: account)
        var attributes = baseQuery(account: account)
        attributes[kSecValueData as String] = data
        attributes[kSecAttrAccessible as String] = kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly

        let status = SecItemAdd(attributes as CFDictionary, nil)
        guard status == errSecSuccess else {
            throw KeychainError(status: status)
        }
    }

    func delete(account: String) {
        SecItemDelete(baseQuery(account: account) as CFDictionary)
    }

    private func baseQuery(account: String) -> [String: Any] {
        [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: account
        ]
    }
}

/// Запасное хранилище для сборок без подписи (симулятор в CI): у них нет прав на связку
/// ключей, и `SecItemAdd` отвечает `errSecMissingEntitlement`. Без запасного варианта
/// гостевой сессии не было бы совсем, и курс терялся бы после перезапуска.
struct FallbackSecretStorage: SecretStorage {
    let primary: SecretStorage
    let fallback: SecretStorage

    func read(account: String) -> Data? {
        primary.read(account: account) ?? fallback.read(account: account)
    }

    func write(_ data: Data, account: String) throws {
        do {
            try primary.write(data, account: account)
            fallback.delete(account: account)
        } catch {
            Logger(subsystem: "learning-platform", category: "guest-session")
                .notice("Связка ключей недоступна, сессия сохранена в запасном хранилище: \(error)")
            try fallback.write(data, account: account)
        }
    }

    func delete(account: String) {
        primary.delete(account: account)
        fallback.delete(account: account)
    }
}

struct UserDefaultsSecretStorage: SecretStorage {
    private let defaults: UserDefaults
    private let prefix: String

    init(defaults: UserDefaults = .standard, prefix: String = "guestSession.") {
        self.defaults = defaults
        self.prefix = prefix
    }

    func read(account: String) -> Data? {
        defaults.data(forKey: prefix + account)
    }

    func write(_ data: Data, account: String) throws {
        defaults.set(data, forKey: prefix + account)
    }

    func delete(account: String) {
        defaults.removeObject(forKey: prefix + account)
    }
}

/// Гостевая cookie Backend (`learning_guest`). Backend выдаёт её при создании курса, а клиент
/// возвращает в заголовке `Cookie` и хранит между запусками. Cookie ведётся вручную, а не
/// через `HTTPCookieStorage`: так её сохранение не зависит от флага `Secure`, схемы адреса и
/// момента, когда система сбросит jar на диск, и его можно проверить тестом.
final class GuestSessionStore: @unchecked Sendable {
    static let cookieName = "learning_guest"

    private struct StoredCookie: Codable {
        let value: String
        let expiresAt: Date?
    }

    private let storage: SecretStorage
    private let now: () -> Date

    init(storage: SecretStorage, now: @escaping () -> Date = Date.init) {
        self.storage = storage
        self.now = now
    }

    static func makeDefault() -> GuestSessionStore {
        let storage = FallbackSecretStorage(
            primary: KeychainSecretStorage(),
            fallback: UserDefaultsSecretStorage()
        )
        return GuestSessionStore(storage: storage)
    }

    /// Значение для заголовка `Cookie` или `nil`, если гостевой сессии у этого сервера нет.
    func cookieHeader(for serverURL: URL) -> String? {
        let account = Self.account(for: serverURL)
        guard let data = storage.read(account: account) else { return nil }
        guard let stored = try? JSONDecoder().decode(StoredCookie.self, from: data) else {
            // Испорченная запись равна отсутствию сессии: Backend выдаст новую при создании курса.
            Logger(subsystem: "learning-platform", category: "guest-session")
                .error("Не удалось прочитать сохранённую гостевую cookie, запись удалена")
            storage.delete(account: account)
            return nil
        }
        if let expiresAt = stored.expiresAt, expiresAt <= now() {
            storage.delete(account: account)
            return nil
        }
        return "\(Self.cookieName)=\(stored.value)"
    }

    /// Читает `Set-Cookie` из ответа и запоминает или удаляет гостевую cookie.
    func update(from response: HTTPURLResponse, serverURL: URL) throws {
        guard let headers = response.allHeaderFields as? [String: String] else { return }
        let cookies = HTTPCookie.cookies(
            withResponseHeaderFields: headers,
            for: response.url ?? serverURL
        )
        guard let guestCookie = cookies.first(where: { $0.name == Self.cookieName }) else {
            return
        }

        let account = Self.account(for: serverURL)
        // Backend удаляет cookie так: значение `""`, срок жизни в 1970 году и Max-Age=0.
        let isExpired = guestCookie.expiresDate.map { $0 <= now() } ?? false
        let quotes = CharacterSet(charactersIn: "\"")
        let unquotedValue = guestCookie.value.trimmingCharacters(in: quotes)
        if isExpired || unquotedValue.isEmpty {
            storage.delete(account: account)
            return
        }
        let stored = StoredCookie(value: guestCookie.value, expiresAt: guestCookie.expiresDate)
        try storage.write(try JSONEncoder().encode(stored), account: account)
    }

    private static func account(for serverURL: URL) -> String {
        let host = serverURL.host ?? "unknown"
        let port = serverURL.port.map { ":\($0)" } ?? ""
        return "\(serverURL.scheme ?? "http")://\(host)\(port)"
    }
}
