import UIKit

@MainActor
final class SceneDelegate: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?

    func scene(
        _ scene: UIScene,
        willConnectTo session: UISceneSession,
        options connectionOptions: UIScene.ConnectionOptions
    ) {
        guard let windowScene = scene as? UIWindowScene else { return }

        let environment = AppEnvironment()
        let window = UIWindow(windowScene: windowScene)
        window.tintColor = Palette.accent
        window.overrideUserInterfaceStyle = environment.settings.appearance.interfaceStyle
        window.rootViewController = RootTabBarController(environment: environment)
        window.makeKeyAndVisible()
        self.window = window
    }
}
