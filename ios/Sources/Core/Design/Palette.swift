import UIKit

extension UIColor {
    convenience init(hex: UInt32) {
        let red = CGFloat((hex >> 16) & 0xFF) / 255
        let green = CGFloat((hex >> 8) & 0xFF) / 255
        let blue = CGFloat(hex & 0xFF) / 255
        self.init(red: red, green: green, blue: blue, alpha: 1)
    }

    /// Цвет, который сам выбирает вариант под светлую или тёмную тему.
    static func adaptive(light: UInt32, dark: UInt32) -> UIColor {
        UIColor { traits in
            UIColor(hex: traits.userInterfaceStyle == .dark ? dark : light)
        }
    }
}

/// Цвета «Точки роста» взяты с сайта (`frontend/src/app/globals.css`): индиго-акцент,
/// мягкий фиолетовый, тёмная «ночная» поверхность и салатовая подсветка. Фоны карточек,
/// текст и разделители — системные адаптивные цвета, поэтому светлая и тёмная темы
/// работают без отдельных таблиц.
enum Palette {
    /// Акцент сайта `#4944B9`. В тёмной теме светлее, иначе он теряется на чёрном фоне.
    static let accent = UIColor.adaptive(light: 0x4944B9, dark: 0x9D98F7)

    /// Заливка кнопок: тот же индиго в обеих темах, на нём всегда белый текст (контраст 7,4:1).
    static let buttonFill = UIColor(hex: 0x4944B9)

    /// Мягкий акцент сайта `#EEEDFB` — плитки под иконками.
    static let accentTile = UIColor { traits in
        if traits.userInterfaceStyle == .dark {
            return UIColor(hex: 0x9D98F7).withAlphaComponent(0.22)
        }
        return UIColor(hex: 0xEEEDFB)
    }

    /// «Ночь» сайта `#111527` — баннер курса и тёмные поверхности кода.
    static let night = UIColor(hex: 0x111527)

    /// Салатовый `#DDF787` — подсветка на ночной поверхности и у пройденных шагов.
    static let lime = UIColor(hex: 0xDDF787)

    /// Фон фрагмента кода, как у `.code-block` на сайте.
    static let codeSurface = UIColor(hex: 0x242A46)
    static let codeText = UIColor(hex: 0xF4F5FF)
    static let codeCaption = UIColor(hex: 0xC2C8E8)

    /// Плитка пройденного урока: зелёная, как у `.learning-lesson-row[data-status=completed]`.
    static let completedTile = UIColor { traits in
        if traits.userInterfaceStyle == .dark {
            return UIColor.systemGreen.withAlphaComponent(0.22)
        }
        return UIColor(hex: 0xE3F2D8)
    }
    static let completedSymbol = UIColor.adaptive(light: 0x24552E, dark: 0x8FD19A)
}
