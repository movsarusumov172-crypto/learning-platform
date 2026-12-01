import UIKit

/// Три вкладки, как в навигации сайта: «Главная» (выбор темы), «Мой маршрут», «Настройки».
final class RootTabBarController: UITabBarController {
    static let directionsTabIndex = 0
    static let pathTabIndex = 1
    static let settingsTabIndex = 2

    init(environment: AppEnvironment) {
        super.init(nibName: nil, bundle: nil)

        viewControllers = [
            makeTab(
                DirectionsViewController(environment: environment),
                title: L("Главная"),
                symbolName: SymbolName.directionsTab
            ),
            makeTab(
                PathViewController(environment: environment),
                title: L("Мой маршрут"),
                symbolName: SymbolName.pathTab
            ),
            makeTab(
                SettingsViewController(environment: environment),
                title: L("Настройки"),
                symbolName: SymbolName.settingsTab
            )
        ]
        GlassStyle.configureTabBar(self)
        // Вернувшийся пользователь сразу видит свой курс, новый — выбор темы.
        let hasSavedPath = environment.settings.currentPathID != nil
        selectedIndex = hasSavedPath ? Self.pathTabIndex : Self.directionsTabIndex
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) {
        fatalError("Экран создаётся только в коде")
    }

    private func makeTab(
        _ root: UIViewController,
        title: String,
        symbolName: String
    ) -> UINavigationController {
        root.title = title
        let navigationController = UINavigationController(rootViewController: root)
        navigationController.navigationBar.prefersLargeTitles = true
        navigationController.tabBarItem = UITabBarItem(
            title: title,
            image: .symbol(symbolName),
            selectedImage: nil
        )
        return navigationController
    }
}
