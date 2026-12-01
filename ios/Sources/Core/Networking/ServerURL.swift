import Foundation

enum ServerURL {
    /// Проверяет адрес сервера из настроек: схема http/https и непустой хост.
    static func parse(_ text: String) throws -> URL {
        let trimmed = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard
            let url = URL(string: trimmed),
            let scheme = url.scheme?.lowercased(),
            ["http", "https"].contains(scheme),
            let host = url.host,
            !host.isEmpty
        else {
            throw AppError.invalidServerURL(trimmed)
        }
        return url
    }
}
