import UserNotifications

/// Ежедневное локальное напоминание о занятии. Сервер в нём не участвует.
enum StudyReminder {
    private static let identifier = "daily-study-reminder"

    enum Failure: LocalizedError {
        case permissionDenied

        var errorDescription: String? {
            L("Уведомления для приложения выключены. Включите их в системных настройках iOS.")
        }
    }

    /// Просит разрешение (если ещё не спрашивали) и ставит напоминание на время `time`.
    /// Бросает `Failure.permissionDenied`, если пользователь запретил уведомления.
    static func schedule(at time: DateComponents) async throws {
        let center = UNUserNotificationCenter.current()
        let isGranted = try await center.requestAuthorization(options: [.alert, .sound])
        guard isGranted else { throw Failure.permissionDenied }

        let content = UNMutableNotificationContent()
        content.title = L("Точка роста")
        content.body = L("Пора заниматься: следующий урок ждёт на маршруте.")
        content.sound = .default

        let trigger = UNCalendarNotificationTrigger(dateMatching: time, repeats: true)
        let request = UNNotificationRequest(
            identifier: identifier,
            content: content,
            trigger: trigger
        )
        // Повторная постановка с тем же id заменяет прежнее напоминание.
        try await center.add(request)
    }

    static func cancel() {
        UNUserNotificationCenter.current()
            .removePendingNotificationRequests(withIdentifiers: [identifier])
    }
}
