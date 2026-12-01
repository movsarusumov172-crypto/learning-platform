import UIKit

/// Вкладка «Настройки»: источник данных, тактильный отклик, сброс пути, сведения о версии.
final class SettingsViewController: UIViewController {
    private enum Row {
        case dataSource
        case serverURL
        case haptics
        case resetPath
        case version
        case contract
    }

    private static let valueCellIdentifier = "ValueCell"
    private static let contractVersionText = "v1.0"
    private static let dataSources: [DataSource] = [.server, .demo]

    private let environment: AppEnvironment
    private let tableView = UITableView(frame: .zero, style: .insetGrouped)

    init(environment: AppEnvironment) {
        self.environment = environment
        super.init(nibName: nil, bundle: nil)
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) {
        fatalError("Экран создаётся только в коде")
    }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .systemGroupedBackground
        setUpTableView()
    }

    override func viewWillAppear(_ animated: Bool) {
        super.viewWillAppear(animated)
        // Путь мог появиться или исчезнуть на другой вкладке.
        tableView.reloadData()
    }

    // MARK: - Структура таблицы

    private var sections: [[Row]] {
        var dataSourceRows: [Row] = [.dataSource]
        if environment.settings.dataSource == .server {
            dataSourceRows.append(.serverURL)
        }
        return [dataSourceRows, [.haptics], [.resetPath], [.version, .contract]]
    }

    private func setUpTableView() {
        tableView.dataSource = self
        tableView.delegate = self
        tableView.keyboardDismissMode = .interactive
        tableView.register(
            TextFieldCell.self,
            forCellReuseIdentifier: TextFieldCell.reuseIdentifier
        )
        tableView.register(
            SegmentedControlCell.self,
            forCellReuseIdentifier: SegmentedControlCell.reuseIdentifier
        )
        tableView.register(UITableViewCell.self, forCellReuseIdentifier: Self.valueCellIdentifier)
        tableView.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(tableView)

        NSLayoutConstraint.activate([
            tableView.topAnchor.constraint(equalTo: view.topAnchor),
            tableView.bottomAnchor.constraint(equalTo: view.bottomAnchor),
            tableView.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            tableView.trailingAnchor.constraint(equalTo: view.trailingAnchor)
        ])
    }

    // MARK: - Действия

    private func changeDataSource(to newSource: DataSource) {
        environment.settings.dataSource = newSource
        environment.haptics.selectionChanged()
        tableView.reloadSections([0], with: .automatic)
    }

    private func commitServerURL(_ text: String) {
        do {
            _ = try ServerURL.parse(text)
        } catch {
            environment.haptics.error()
            presentError(error)
            return
        }
        environment.settings.serverURLString = text.trimmingCharacters(in: .whitespacesAndNewlines)
    }

    private func confirmResetPath() {
        let alert = UIAlertController(
            title: "Сбросить текущий маршрут?",
            message: "Он исчезнет с вкладки «Мой маршрут». Новый можно создать в любой момент.",
            preferredStyle: .actionSheet
        )
        alert.addAction(
            UIAlertAction(title: "Сбросить", style: .destructive) { [weak self] _ in
                self?.environment.settings.currentPathID = nil
                self?.environment.haptics.warning()
                self?.tableView.reloadData()
            }
        )
        alert.addAction(UIAlertAction(title: "Отмена", style: .cancel))
        present(alert, animated: true)
    }

    private func makeHapticsSwitch() -> UISwitch {
        let toggle = UISwitch()
        toggle.onTintColor = Palette.accent
        toggle.isOn = environment.settings.isHapticsEnabled
        toggle.accessibilityLabel = "Тактильный отклик"
        toggle.addAction(
            UIAction { [weak self, weak toggle] _ in
                guard let self, let toggle else { return }
                self.environment.settings.isHapticsEnabled = toggle.isOn
                self.environment.haptics.selectionChanged()
            },
            for: .valueChanged
        )
        return toggle
    }

    private var appVersionText: String {
        let version = Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString")
        return version as? String ?? "—"
    }
}

// MARK: - Таблица

extension SettingsViewController: UITableViewDataSource, UITableViewDelegate {
    func numberOfSections(in tableView: UITableView) -> Int {
        sections.count
    }

    func tableView(_ tableView: UITableView, numberOfRowsInSection section: Int) -> Int {
        sections[section].count
    }

    func tableView(_ tableView: UITableView, titleForHeaderInSection section: Int) -> String? {
        switch section {
        case 0:
            return "Сервер"
        case 1:
            return "Отклик"
        case 3:
            return "О приложении"
        default:
            return nil
        }
    }

    func tableView(_ tableView: UITableView, titleForFooterInSection section: Int) -> String? {
        guard section == 0 else { return nil }
        switch environment.settings.dataSource {
        case .demo:
            return "Демо: встроенный пример без сервера. Ответы проверяет само приложение, "
                + "свободные ответы не оцениваются."
        case .server:
            return "Backend платформы — тот же, что у сайта. На симуляторе подходит "
                + "http://127.0.0.1:8000. Для iPhone нужен адрес компьютера в сети, а Backend "
                + "запускается с --host 0.0.0.0."
        }
    }

    func tableView(
        _ tableView: UITableView,
        cellForRowAt indexPath: IndexPath
    ) -> UITableViewCell {
        switch sections[indexPath.section][indexPath.row] {
        case .dataSource:
            return dataSourceCell(for: indexPath)
        case .serverURL:
            return serverURLCell(for: indexPath)
        case .haptics:
            return valueCell(for: indexPath, title: "Тактильный отклик") { cell in
                cell.accessoryView = self.makeHapticsSwitch()
            }
        case .resetPath:
            return resetCell(for: indexPath)
        case .version:
            return valueCell(for: indexPath, title: "Версия", value: appVersionText)
        case .contract:
            return valueCell(
                for: indexPath,
                title: "Контракт API",
                value: Self.contractVersionText
            )
        }
    }

    func tableView(_ tableView: UITableView, didSelectRowAt indexPath: IndexPath) {
        tableView.deselectRow(at: indexPath, animated: true)
        if sections[indexPath.section][indexPath.row] == .resetPath {
            confirmResetPath()
        }
    }

    func tableView(_ tableView: UITableView, shouldHighlightRowAt indexPath: IndexPath) -> Bool {
        sections[indexPath.section][indexPath.row] == .resetPath
            && environment.settings.currentPathID != nil
    }

    // MARK: - Ячейки

    private func dataSourceCell(for indexPath: IndexPath) -> UITableViewCell {
        let cell = tableView.dequeueReusableCell(
            withIdentifier: SegmentedControlCell.reuseIdentifier,
            for: indexPath
        )
        let selectedIndex = Self.dataSources.firstIndex(of: environment.settings.dataSource) ?? 0
        (cell as? SegmentedControlCell)?.configure(
            titles: ["Сервер", "Демо"],
            selectedIndex: selectedIndex,
            accessibilityLabel: "Источник данных"
        ) { [weak self] index in
            self?.changeDataSource(to: Self.dataSources[index])
        }
        return cell
    }

    private func serverURLCell(for indexPath: IndexPath) -> UITableViewCell {
        let cell = tableView.dequeueReusableCell(
            withIdentifier: TextFieldCell.reuseIdentifier,
            for: indexPath
        )
        (cell as? TextFieldCell)?.configure(
            placeholder: AppSettings.defaultServerURL,
            text: environment.settings.serverURLString,
            isAddress: true,
            onCommit: { [weak self] text in self?.commitServerURL(text) }
        )
        return cell
    }

    private func resetCell(for indexPath: IndexPath) -> UITableViewCell {
        let cell = tableView.dequeueReusableCell(
            withIdentifier: Self.valueCellIdentifier,
            for: indexPath
        )
        cell.accessoryView = nil
        cell.selectionStyle = .default

        var content = cell.defaultContentConfiguration()
        content.text = "Сбросить текущий маршрут"
        let hasPath = environment.settings.currentPathID != nil
        content.textProperties.color = hasPath ? .systemRed : .tertiaryLabel
        cell.contentConfiguration = content
        return cell
    }

    private func valueCell(
        for indexPath: IndexPath,
        title: String,
        value: String? = nil,
        customize: ((UITableViewCell) -> Void)? = nil
    ) -> UITableViewCell {
        let cell = tableView.dequeueReusableCell(
            withIdentifier: Self.valueCellIdentifier,
            for: indexPath
        )
        cell.accessoryView = nil
        cell.selectionStyle = .none

        var content = UIListContentConfiguration.valueCell()
        content.text = title
        content.secondaryText = value
        cell.contentConfiguration = content
        customize?(cell)
        return cell
    }
}
