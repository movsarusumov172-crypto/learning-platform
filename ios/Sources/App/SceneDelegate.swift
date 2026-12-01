import UIKit

@MainActor
final class SceneDelegate: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?
    private var environment: AppEnvironment?

    func scene(
        _ scene: UIScene,
        willConnectTo session: UISceneSession,
        options connectionOptions: UIScene.ConnectionOptions
    ) {
        guard let windowScene = scene as? UIWindowScene else { return }

        let environment = AppEnvironment()
        Localization.language = environment.settings.language
        let window = UIWindow(windowScene: windowScene)
        window.tintColor = Palette.accent
        window.overrideUserInterfaceStyle = environment.settings.appearance.interfaceStyle
        window.rootViewController = RootTabBarController(environment: environment)
        window.makeKeyAndVisible()
        self.window = window
        self.environment = environment

        NotificationCenter.default.addObserver(
            self,
            selector: #selector(rebuildInterface),
            name: .languageDidChange,
            object: nil
        )
    }

    /// Тексты экранов задаются при их создании, поэтому после смены языка экраны
    /// создаются заново. Пользователь остаётся на вкладке «Настройки».
    @objc private func rebuildInterface() {
        guard let window, let environment else { return }
        let root = RootTabBarController(environment: environment)
        root.selectedIndex = RootTabBarController.settingsTabIndex
        window.rootViewController = root
    }
}
