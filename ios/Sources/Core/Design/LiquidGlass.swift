import UIKit

/// Единственное место, где используется Liquid Glass (iOS 26).
///
/// Два уровня защиты, и оба нужны:
/// - `#if compiler(>=6.2)` — Xcode 26 несёт Swift 6.2 и SDK iOS 26. Более старый Xcode
///   не знает символов `UIGlassEffect` и `.prominentGlass()`, и без этой проверки код
///   не собрался бы;
/// - `#available(iOS 26, *)` — на iOS 16–25 с новым SDK символы есть, но работать не будут.
/// Стандартные панели (навигация, вкладки) на iOS 26 получают стекло от системы сами.
enum GlassStyle {
    /// Главная кнопка экрана: стеклянная на iOS 26, залитая акцентом на более ранних.
    static func prominentButton(
        title: String,
        symbolName: String? = nil
    ) -> UIButton.Configuration {
        var configuration = prominentBase()
        configuration.title = title
        configuration.cornerStyle = .capsule
        configuration.buttonSize = .large
        configuration.baseBackgroundColor = Palette.buttonFill
        configuration.baseForegroundColor = .white
        if let symbolName {
            configuration.image = UIImage.symbol(symbolName)
            configuration.imagePadding = 8
        }
        return configuration
    }

    /// Фон нижней панели действий. На iOS 26 панель прозрачна: стеклянной остаётся
    /// сама кнопка, а сплошная полоса со стеклом перегрузила бы экран.
    static var bottomBarEffect: UIVisualEffect? {
        if isGlassAvailable {
            return nil
        }
        return UIBlurEffect(style: .systemChromeMaterial)
    }

    static var isGlassAvailable: Bool {
        #if compiler(>=6.2)
        if #available(iOS 26, *) {
            return true
        }
        #endif
        return false
    }

    /// Вкладки сворачиваются при прокрутке вниз — стандартное поведение iOS 26.
    static func configureTabBar(_ tabBarController: UITabBarController) {
        #if compiler(>=6.2)
        if #available(iOS 26, *) {
            tabBarController.tabBarMinimizeBehavior = .onScrollDown
        }
        #endif
    }

    private static func prominentBase() -> UIButton.Configuration {
        #if compiler(>=6.2)
        if #available(iOS 26, *) {
            return .prominentGlass()
        }
        #endif
        return .filled()
    }
}
