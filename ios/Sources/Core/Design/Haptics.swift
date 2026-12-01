import UIKit

/// Тактильный отклик на значимые действия. Можно выключить в настройках.
@MainActor
final class Haptics {
    private let settings: AppSettings

    init(settings: AppSettings) {
        self.settings = settings
    }

    func selectionChanged() {
        guard settings.isHapticsEnabled else { return }
        UISelectionFeedbackGenerator().selectionChanged()
    }

    func success() {
        notify(.success)
    }

    func warning() {
        notify(.warning)
    }

    func error() {
        notify(.error)
    }

    private func notify(_ type: UINotificationFeedbackGenerator.FeedbackType) {
        guard settings.isHapticsEnabled else { return }
        UINotificationFeedbackGenerator().notificationOccurred(type)
    }
}
