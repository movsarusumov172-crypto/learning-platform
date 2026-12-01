import UIKit

/// Три вкладки: карта пути, выбор направления, настройки.
final class RootTabBarController: UITabBarController {
    static let pathTabIndex = 0
    static let directionsTabIndex = 1

    init(environment: AppEnvironment) {
        super.init(nibName: nil, bundle: nil)

        viewControllers = [
            makeTab(
                PathViewController(environment: environment),
                title: "Путь",
                symbolName: SymbolName.pathTab
            ),
            makeTab(
                DirectionsViewController(environment: environment),
                title: "Направления",
                symbolName: SymbolName.directionsTab
            ),
            makeTab(
                SettingsViewController(environment: environment),
                title: "Настройки",
                symbolName: SymbolName.settingsTab
            )
        ]
        GlassStyle.configureTabBar(self)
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
