import UIKit

/// Все самописные анимации идут через эту точку, чтобы уважать «Уменьшение движения».
enum Motion {
    private static let standardDuration: TimeInterval = 0.25

    static var duration: TimeInterval {
        UIAccessibility.isReduceMotionEnabled ? 0 : standardDuration
    }

    static func animate(_ animations: @escaping () -> Void) {
        UIView.animate(withDuration: duration, animations: animations)
    }

    /// Плавная смена содержимого вместо резкой перерисовки.
    static func crossDissolve(_ view: UIView, changes: @escaping () -> Void) {
        UIView.transition(
            with: view,
            duration: duration,
            options: .transitionCrossDissolve,
            animations: changes
        )
    }
}
