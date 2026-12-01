import UIKit

/// Вкладка «Настройки»: источник данных, тактильный отклик, сброс пути, сведения о версии.
final class SettingsViewController: UIViewController {
    private enum Row {
        case dataSource
        case serverURL
        case checkConnection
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
    private var isCheckingConnection = false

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
            dataSourceRows.append(contentsOf: [.serverURL, .checkConnection])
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

    /// Один запрос каталога тем: показывает, достижим ли сервер с этого устройства,
    /// и при ошибке — адрес и код, чтобы причину было видно без отладчика.
    private func checkConnection() {
        guard !isCheckingConnection else { return }
        // Адрес сохраняется, когда поле теряет фокус; без этого проверился бы старый адрес.
        view.endEditing(true)
        isCheckingConnection = true
        reloadConnectionRow()

        Task { [weak self] in
            guard let self else { return }
            do {
                let directions = try await self.environment.makeRepository().loadDirections()
                self.showConnectionResult(
                    title: "Сервер отвечает",
                    message: "Адрес \(self.environment.settings.serverURLString). "
                        + "Тем в каталоге: \(directions.count)."
                )
            } catch {
                self.environment.haptics.error()
                self.showConnectionResult(
                    title: "Нет связи с сервером",
                    message: error.localizedDescription
                )
            }
        }
    }

    private func showConnectionResult(title: String, message: String) {
        isCheckingConnection = false
        reloadConnectionRow()
        let alert = UIAlertController(title: title, message: message, preferredStyle: .alert)
        alert.addAction(UIAlertAction(title: "Закрыть", style: .cancel))
        present(alert, animated: true)
    }

    private func reloadConnectionRow() {
        guard let section = sections.firstIndex(where: { $0.contains(.checkConnection) }),
              let row = sections[section].firstIndex(of: .checkConnection) else { return }
        tableView.reloadRows(at: [IndexPath(row: row, section: section)], with: .none)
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
            return "Backend платформы — тот же, что у сайта. Для локальной разработки "
                + "подойдёт http://127.0.0.1:8000 (симулятор) или адрес компьютера в сети."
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
        case .checkConnection:
            return checkConnectionCell(for: indexPath)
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
        switch sections[indexPath.section][indexPath.row] {
        case .resetPath:
            confirmResetPath()
        case .checkConnection:
            checkConnection()
        default:
            break
        }
    }

    func tableView(_ tableView: UITableView, shouldHighlightRowAt indexPath: IndexPath) -> Bool {
        switch sections[indexPath.section][indexPath.row] {
        case .resetPath:
            return environment.settings.currentPathID != nil
        case .checkConnection:
            return !isCheckingConnection
        default:
            return false
        }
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

    private func checkConnectionCell(for indexPath: IndexPath) -> UITableViewCell {
        let cell = tableView.dequeueReusableCell(
            withIdentifier: Self.valueCellIdentifier,
            for: indexPath
        )
        cell.selectionStyle = .default

        var content = cell.defaultContentConfiguration()
        content.text = isCheckingConnection ? "Проверяем…" : "Проверить соединение"
        content.textProperties.color = Palette.accent
        cell.contentConfiguration = content

        if isCheckingConnection {
            let spinner = UIActivityIndicatorView(style: .medium)
            spinner.startAnimating()
            cell.accessoryView = spinner
        } else {
            cell.accessoryView = nil
        }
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
