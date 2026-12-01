import UIKit

enum DataSource: String {
    /// Настоящий Backend по адресу из настроек. Основной режим.
    case server
    /// «Демо»: встроенные примерные данные, сервер не нужен.
    case demo
}

/// Оформление приложения поверх системной темы.
enum AppearanceMode: String, CaseIterable {
    case system
    case light
    case dark

    var interfaceStyle: UIUserInterfaceStyle {
        switch self {
        case .system:
            return .unspecified
        case .light:
            return .light
        case .dark:
            return .dark
        }
    }
}

extension Notification.Name {
    /// Сменился источник данных, адрес сервера или текущий путь: карту нужно перечитать.
    static let learningStateDidChange = Notification.Name("learningStateDidChange")
    /// Сменилось имя в профиле: приветствие на главной нужно обновить.
    static let profileDidChange = Notification.Name("profileDidChange")
    /// Сменился язык интерфейса: экраны нужно пересобрать.
    static let languageDidChange = Notification.Name("languageDidChange")
}

/// Пользовательские настройки в `UserDefaults`. Секретов здесь нет.
final class AppSettings {
    private enum Key {
        static let dataSource = "settings.dataSource"
        static let serverURL = "settings.serverURL"
        static let isHapticsEnabled = "settings.isHapticsEnabled"
        static let profileName = "settings.profileName"
        static let appearance = "settings.appearance"
        static let language = "settings.language"
        static let isReminderEnabled = "settings.isReminderEnabled"
        static let reminderHour = "settings.reminderHour"
        static let reminderMinute = "settings.reminderMinute"
        static let pathIDPrefix = "settings.currentPathID."
    }

    /// Рабочий сервер команды (nginx перед Backend, порт 80): тот же, что у сайта.
    /// Для локальной разработки адрес меняется в настройках, например на http://127.0.0.1:8000.
    static let defaultServerURL = "http://45.92.161.123"
    static let defaultReminderHour = 19
    static let profileNameMaxLength = 40

    private let defaults: UserDefaults

    init(defaults: UserDefaults = .standard) {
        self.defaults = defaults
        defaults.register(defaults: [
            Key.dataSource: DataSource.server.rawValue,
            Key.serverURL: Self.defaultServerURL,
            Key.isHapticsEnabled: true,
            Key.appearance: AppearanceMode.system.rawValue,
            Key.language: AppLanguage.systemDefault.rawValue,
            Key.isReminderEnabled: false,
            Key.reminderHour: Self.defaultReminderHour,
            Key.reminderMinute: 0
        ])
    }

    var dataSource: DataSource {
        get { DataSource(rawValue: defaults.string(forKey: Key.dataSource) ?? "") ?? .server }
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

    /// Имя в профиле. Аккаунтов на сервере пока нет, поэтому имя живёт только на устройстве.
    var profileName: String {
        get { defaults.string(forKey: Key.profileName) ?? "" }
        set {
            let trimmed = newValue.trimmingCharacters(in: .whitespacesAndNewlines)
            defaults.set(String(trimmed.prefix(Self.profileNameMaxLength)), forKey: Key.profileName)
            NotificationCenter.default.post(name: .profileDidChange, object: nil)
        }
    }

    var appearance: AppearanceMode {
        get { AppearanceMode(rawValue: defaults.string(forKey: Key.appearance) ?? "") ?? .system }
        set { defaults.set(newValue.rawValue, forKey: Key.appearance) }
    }

    var language: AppLanguage {
        get { AppLanguage(rawValue: defaults.string(forKey: Key.language) ?? "") ?? .russian }
        set { defaults.set(newValue.rawValue, forKey: Key.language) }
    }

    var isReminderEnabled: Bool {
        get { defaults.bool(forKey: Key.isReminderEnabled) }
        set { defaults.set(newValue, forKey: Key.isReminderEnabled) }
    }

    /// Время ежедневного напоминания: только часы и минуты.
    var reminderTime: DateComponents {
        get {
            DateComponents(
                hour: defaults.integer(forKey: Key.reminderHour),
                minute: defaults.integer(forKey: Key.reminderMinute)
            )
        }
        set {
            defaults.set(newValue.hour ?? Self.defaultReminderHour, forKey: Key.reminderHour)
            defaults.set(newValue.minute ?? 0, forKey: Key.reminderMinute)
        }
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
