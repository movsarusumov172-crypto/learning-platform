import UIKit

/// «Для разработчиков»: источник данных (сервер или демо), адрес Backend, проверка связи
/// и версия контракта. Ученику это не нужно, поэтому экран спрятан из основных настроек.
final class DeveloperSettingsViewController: UIViewController {
    private enum Row {
        case dataSource
        case serverURL
        case checkConnection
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
        title = L("Для разработчиков")
        navigationItem.largeTitleDisplayMode = .never
        view.backgroundColor = .systemGroupedBackground
        setUpTableView()
    }

    // MARK: - Структура таблицы

    private var sections: [[Row]] {
        var dataSourceRows: [Row] = [.dataSource]
        if environment.settings.dataSource == .server {
            dataSourceRows.append(contentsOf: [.serverURL, .checkConnection])
        }
        return [dataSourceRows, [.contract]]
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
                    title: L("Сервер отвечает"),
                    message: L(
                        "Адрес %@. Тем в каталоге: %ld.",
                        self.environment.settings.serverURLString,
                        directions.count
                    )
                )
            } catch {
                self.environment.haptics.error()
                self.showConnectionResult(
                    title: L("Нет связи с сервером"),
                    message: error.localizedDescription
                )
            }
        }
    }

    private func showConnectionResult(title: String, message: String) {
        isCheckingConnection = false
        reloadConnectionRow()
        let alert = UIAlertController(title: title, message: message, preferredStyle: .alert)
        alert.addAction(UIAlertAction(title: L("Закрыть"), style: .cancel))
        present(alert, animated: true)
    }

    private func reloadConnectionRow() {
        guard let section = sections.firstIndex(where: { $0.contains(.checkConnection) }),
              let row = sections[section].firstIndex(of: .checkConnection) else { return }
        tableView.reloadRows(at: [IndexPath(row: row, section: section)], with: .none)
    }
}

// MARK: - Таблица

extension DeveloperSettingsViewController: UITableViewDataSource, UITableViewDelegate {
    func numberOfSections(in tableView: UITableView) -> Int {
        sections.count
    }

    func tableView(_ tableView: UITableView, numberOfRowsInSection section: Int) -> Int {
        sections[section].count
    }

    func tableView(_ tableView: UITableView, titleForHeaderInSection section: Int) -> String? {
        section == 0 ? L("Источник данных") : nil
    }

    func tableView(_ tableView: UITableView, titleForFooterInSection section: Int) -> String? {
        guard section == 0 else { return nil }
        switch environment.settings.dataSource {
        case .demo:
            return L("Демо: встроенный пример без сервера.") + " "
                + L("Ответы проверяет само приложение, свободные ответы не оцениваются.")
        case .server:
            return L("Backend платформы — тот же, что у сайта.") + " "
                + L("Для разработки: http://127.0.0.1:8000 в симуляторе или адрес Mac в сети.")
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
        case .checkConnection:
            return checkConnectionCell(for: indexPath)
        case .contract:
            let cell = tableView.dequeueReusableCell(
                withIdentifier: Self.valueCellIdentifier,
                for: indexPath
            )
            cell.selectionStyle = .none
            cell.accessoryView = nil
            var content = UIListContentConfiguration.valueCell()
            content.text = L("Контракт API")
            content.secondaryText = Self.contractVersionText
            cell.contentConfiguration = content
            return cell
        }
    }

    func tableView(_ tableView: UITableView, didSelectRowAt indexPath: IndexPath) {
        tableView.deselectRow(at: indexPath, animated: true)
        if sections[indexPath.section][indexPath.row] == .checkConnection {
            checkConnection()
        }
    }

    func tableView(_ tableView: UITableView, shouldHighlightRowAt indexPath: IndexPath) -> Bool {
        sections[indexPath.section][indexPath.row] == .checkConnection && !isCheckingConnection
    }

    // MARK: - Ячейки

    private func dataSourceCell(for indexPath: IndexPath) -> UITableViewCell {
        let cell = tableView.dequeueReusableCell(
            withIdentifier: SegmentedControlCell.reuseIdentifier,
            for: indexPath
        )
        let selectedIndex = Self.dataSources.firstIndex(of: environment.settings.dataSource) ?? 0
        (cell as? SegmentedControlCell)?.configure(
            titles: [L("Сервер"), L("Демо")],
            selectedIndex: selectedIndex,
            accessibilityLabel: L("Источник данных")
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
        content.text = isCheckingConnection ? L("Проверяем…") : L("Проверить соединение")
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
}
