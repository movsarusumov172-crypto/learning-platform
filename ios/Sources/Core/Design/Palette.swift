import UIKit

extension UIColor {
    convenience init(hex: UInt32) {
        let red = CGFloat((hex >> 16) & 0xFF) / 255
        let green = CGFloat((hex >> 8) & 0xFF) / 255
        let blue = CGFloat(hex & 0xFF) / 255
        self.init(red: red, green: green, blue: blue, alpha: 1)
    }
}

/// Своих цветов только два: акцент и его мягкий вариант. Фоны, текст и разделители —
/// системные адаптивные цвета (`systemGroupedBackground`, `label`, `separator` и т. д.),
/// поэтому светлая и тёмная темы работают без отдельных таблиц цветов.
enum Palette {
    /// #8B5CF6 — активные элементы, выбранные вкладки, кнопки, индикаторы.
    static let accent = UIColor(hex: 0x8B5CF6)

    /// #C4B5FD — мягкий акцент для небольших декоративных плиток.
    static let accentSoft = UIColor(hex: 0xC4B5FD)

    /// Заливка плитки под иконкой. В тёмной теме светлый #C4B5FD слишком яркий,
    /// поэтому там берётся приглушённый акцент.
    static let accentTile = UIColor { traits in
        if traits.userInterfaceStyle == .dark {
            return Palette.accent.withAlphaComponent(0.28)
        }
        return Palette.accentSoft.withAlphaComponent(0.45)
    }
}
