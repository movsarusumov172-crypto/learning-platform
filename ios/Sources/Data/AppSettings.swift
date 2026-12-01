import Foundation

enum DataSource: String {
    /// Встроенные примерные данные, сервер не нужен.
    case demo
    /// Настоящий Backend по адресу из настроек.
    case server
}

extension Notification.Name {
    /// Сменился источник данных, адрес сервера или текущий путь: карту нужно перечитать.
    static let learningStateDidChange = Notification.Name("learningStateDidChange")
}

/// Пользовательские настройки в `UserDefaults`. Секретов здесь нет.
final class AppSettings {
    private enum Key {
        static let dataSource = "settings.dataSource"
        static let serverURL = "settings.serverURL"
        static let isHapticsEnabled = "settings.isHapticsEnabled"
        static let pathIDPrefix = "settings.currentPathID."
    }

    /// Адрес по умолчанию подходит для симулятора на том же Mac, где запущен Backend.
    static let defaultServerURL = "http://127.0.0.1:8000"

    private let defaults: UserDefaults

    init(defaults: UserDefaults = .standard) {
        self.defaults = defaults
        defaults.register(defaults: [
            Key.dataSource: DataSource.demo.rawValue,
            Key.serverURL: Self.defaultServerURL,
            Key.isHapticsEnabled: true
        ])
    }

    var dataSource: DataSource {
        get { DataSource(rawValue: defaults.string(forKey: Key.dataSource) ?? "") ?? .demo }
        set {
            defaults.set(newValue.rawValue, forKey: Key.dataSource)
            notifyLearningStateChanged()
        }
    }

    var serverURLString: String {
        get { defaults.string(forKey: Key.serverURL) ?? Self.defaultServerURL }
        set {
            defaults.set(newValue, forKey: Key.serverURL)
            notifyLearningStateChanged()
        }
    }

    var isHapticsEnabled: Bool {
        get { defaults.bool(forKey: Key.isHapticsEnabled) }
        set { defaults.set(newValue, forKey: Key.isHapticsEnabled) }
    }

    /// Текущий путь хранится отдельно для каждого источника: id демо-пути не подходит серверу.
    var currentPathID: String? {
        get { defaults.string(forKey: Key.pathIDPrefix + dataSource.rawValue) }
        set {
            defaults.set(newValue, forKey: Key.pathIDPrefix + dataSource.rawValue)
            notifyLearningStateChanged()
        }
    }

    private func notifyLearningStateChanged() {
        NotificationCenter.default.post(name: .learningStateDidChange, object: nil)
    }
}
