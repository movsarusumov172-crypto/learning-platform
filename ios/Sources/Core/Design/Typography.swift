import OSLog
import UIKit

/// Отступы и размеры, которые повторяются на разных экранах.
enum Layout {
    static let screenMargin: CGFloat = 20
    static let cardCornerRadius: CGFloat = 20
    static let iconTileSize: CGFloat = 44
    static let stackSpacing: CGFloat = 12
    static let blockSpacing: CGFloat = 12
    static let minimumTapSize: CGFloat = 44
}

extension UIFont {
    private static let baseContentSize = UITraitCollection(preferredContentSizeCategory: .large)

    /// Системный шрифт SF Pro нужной жирности, который растёт вместе с Dynamic Type.
    static func scaled(_ style: UIFont.TextStyle, weight: UIFont.Weight = .regular) -> UIFont {
        let baseSize = UIFont.preferredFont(forTextStyle: style, compatibleWith: baseContentSize)
            .pointSize
        let font = UIFont.systemFont(ofSize: baseSize, weight: weight)
        return UIFontMetrics(forTextStyle: style).scaledFont(for: font)
    }

    /// Моноширинный вариант для кода.
    static func scaledMonospaced(_ style: UIFont.TextStyle) -> UIFont {
        let baseSize = UIFont.preferredFont(forTextStyle: style, compatibleWith: baseContentSize)
            .pointSize
        let font = UIFont.monospacedSystemFont(ofSize: baseSize, weight: .regular)
        return UIFontMetrics(forTextStyle: style).scaledFont(for: font)
    }
}

extension UILabel {
    static func make(
        _ style: UIFont.TextStyle,
        weight: UIFont.Weight = .regular,
        color: UIColor = .label
    ) -> UILabel {
        let label = UILabel()
        label.font = .scaled(style, weight: weight)
        label.textColor = color
        label.numberOfLines = 0
        label.adjustsFontForContentSizeCategory = true
        return label
    }
}

extension UIImage {
    /// SF Symbol по имени. Если имени нет в системе, показывается вопросительный знак и
    /// пишется ошибка в лог: сломанная иконка не должна ронять экран на показе.
    static func symbol(_ name: String, pointSize: CGFloat? = nil) -> UIImage {
        var configuration: UIImage.SymbolConfiguration?
        if let pointSize {
            configuration = UIImage.SymbolConfiguration(pointSize: pointSize, weight: .regular)
        }
        if let image = UIImage(systemName: name, withConfiguration: configuration) {
            return image
        }
        Logger(subsystem: "learning-platform", category: "design")
            .error("Нет SF Symbol с именем \(name, privacy: .public)")
        return UIImage(systemName: "questionmark.circle", withConfiguration: configuration)
            ?? UIImage()
    }
}

/// Имена SF Symbols, которые используются в нескольких местах.
enum SymbolName {
    static let pathTab = "map"
    static let directionsTab = "chart.line.uptrend.xyaxis"
    static let settingsTab = "gearshape"
    static let add = "plus"
    static let locked = "lock.fill"
    static let available = "circle"
    static let completed = "checkmark.circle.fill"
    static let nodeCompleted = "checkmark"
    static let nodeStart = "play.fill"
    static let incorrect = "xmark.circle.fill"
    static let hint = "lightbulb"
    static let info = "info.circle"
    static let retry = "arrow.clockwise"
    static let warning = "exclamationmark.triangle"
}
