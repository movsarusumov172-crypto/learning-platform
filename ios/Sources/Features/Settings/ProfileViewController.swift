import UIKit

/// Профиль: имя на этом устройстве и общая статистика всех курсов с сервера.
/// Аккаунтов на сервере пока нет, поэтому профиль локальный, и экран прямо об этом говорит.
final class ProfileViewController: UIViewController {
    private enum StatisticsState {
        case loading
        case loaded(PathStatistics)
        /// Источник статистику не ведёт (демо-режим).
        case unavailable
        case failed(String)
    }

    private enum Section: Int, CaseIterable {
        case name
        case statistics
    }

    private static let valueCellIdentifier = "ValueCell"
    private static let avatarSize: CGFloat = 88
    private static let initialsFontSize: CGFloat = 34
    private static let headerHeight: CGFloat = 150

    private let environment: AppEnvironment
    private let tableView = UITableView(frame: .zero, style: .insetGrouped)
    private let avatarView = AvatarView()
    private let headerNameLabel = UILabel.make(.title2, weight: .bold)
    private var statisticsState = StatisticsState.loading
    private var statisticsTask: Task<Void, Never>?

    init(environment: AppEnvironment) {
        self.environment = environment
        super.init(nibName: nil, bundle: nil)
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) {
        fatalError("Экран создаётся только в коде")
    }

    deinit {
        statisticsTask?.cancel()
    }

    override func viewDidLoad() {
        super.viewDidLoad()
        title = L("Профиль")
        navigationItem.largeTitleDisplayMode = .never
        view.backgroundColor = .systemGroupedBackground
        setUpTableView()
        updateHeader()
        loadStatistics()
    }

    // MARK: - Данные

    private func loadStatistics() {
        statisticsTask?.cancel()
        statisticsState = .loading
        tableView.reloadData()

        statisticsTask = Task { [weak self] in
            guard let self else { return }
            do {
                let repository = try environment.makeRepository()
                if let statistics = try await repository.loadStatistics(pathID: nil) {
                    statisticsState = .loaded(statistics)
                } else {
                    statisticsState = .unavailable
                }
            } catch is CancellationError {
                return
            } catch let error as AppError where error.isGuestSessionLost {
                // Гостя на сервере ещё нет: курс не создавался, статистики пока нет.
                statisticsState = .loaded(.empty)
            } catch {
                statisticsState = .failed(error.localizedDescription)
            }
            tableView.reloadSections([Section.statistics.rawValue], with: .automatic)
        }
    }

    private func commitName(_ text: String) {
        environment.settings.profileName = text
        updateHeader()
    }

    private func updateHeader() {
        let name = environment.settings.profileName
        avatarView.configure(name: name, fontSize: Self.initialsFontSize)
        headerNameLabel.text = name.isEmpty ? L("Гость") : name
    }

    // MARK: - Сборка

    private func setUpTableView() {
        tableView.dataSource = self
        tableView.delegate = self
        tableView.keyboardDismissMode = .interactive
        tableView.register(
            TextFieldCell.self,
            forCellReuseIdentifier: TextFieldCell.reuseIdentifier
        )
        tableView.register(UITableViewCell.self, forCellReuseIdentifier: Self.valueCellIdentifier)
        tableView.tableHeaderView = makeHeaderView()
        tableView.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(tableView)

        NSLayoutConstraint.activate([
            tableView.topAnchor.constraint(equalTo: view.topAnchor),
            tableView.bottomAnchor.constraint(equalTo: view.bottomAnchor),
            tableView.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            tableView.trailingAnchor.constraint(equalTo: view.trailingAnchor)
        ])
    }

    private func makeHeaderView() -> UIView {
        let header = UIView(frame: CGRect(x: 0, y: 0, width: 0, height: Self.headerHeight))
        headerNameLabel.textAlignment = .center

        let stack = UIStackView(arrangedSubviews: [avatarView, headerNameLabel])
        stack.axis = .vertical
        stack.alignment = .center
        stack.spacing = Layout.stackSpacing
        stack.translatesAutoresizingMaskIntoConstraints = false
        header.addSubview(stack)

        NSLayoutConstraint.activate([
            avatarView.widthAnchor.constraint(equalToConstant: Self.avatarSize),
            avatarView.heightAnchor.constraint(equalToConstant: Self.avatarSize),
            stack.centerXAnchor.constraint(equalTo: header.centerXAnchor),
            stack.centerYAnchor.constraint(equalTo: header.centerYAnchor),
            stack.leadingAnchor.constraint(
                greaterThanOrEqualTo: header.leadingAnchor,
                constant: Layout.screenMargin
            )
        ])
        return header
    }

    /// Строки статистики: подпись и значение.
    private func statisticsRows() -> [(title: String, value: String)] {
        guard case .loaded(let statistics) = statisticsState else { return [] }
        let accuracy = statistics.successPercent.map { "\(Int($0.rounded()))%" } ?? "—"
        return [
            (
                L("Пройдено уроков"),
                L("%ld из %ld", statistics.completedLessons, statistics.totalLessons)
            ),
            (L("Верных ответов"), "\(statistics.correctAnswers)"),
            (L("Ошибок"), "\(statistics.incorrectAnswers)"),
            (L("Точность"), accuracy)
        ]
    }
}

// MARK: - Таблица

extension ProfileViewController: UITableViewDataSource, UITableViewDelegate {
    func numberOfSections(in tableView: UITableView) -> Int {
        Section.allCases.count
    }

    func tableView(_ tableView: UITableView, numberOfRowsInSection section: Int) -> Int {
        guard Section(rawValue: section) == .statistics else { return 1 }
        if case .loaded = statisticsState {
            return statisticsRows().count
        }
        return 1
    }

    func tableView(_ tableView: UITableView, titleForHeaderInSection section: Int) -> String? {
        Section(rawValue: section) == .name ? L("Как к вам обращаться") : L("Статистика")
    }

    func tableView(_ tableView: UITableView, titleForFooterInSection section: Int) -> String? {
        guard Section(rawValue: section) == .statistics else {
            return L("Имя видно только на этом устройстве.")
        }
        if case .unavailable = statisticsState {
            return L("В демо-режиме статистика не ведётся.")
        }
        return L("Вход через аккаунт появится позже. Пока прогресс привязан к этому устройству.")
    }

    func tableView(
        _ tableView: UITableView,
        cellForRowAt indexPath: IndexPath
    ) -> UITableViewCell {
        if Section(rawValue: indexPath.section) == .name {
            let cell = tableView.dequeueReusableCell(
                withIdentifier: TextFieldCell.reuseIdentifier,
                for: indexPath
            )
            (cell as? TextFieldCell)?.configure(
                placeholder: L("Имя"),
                text: environment.settings.profileName,
                onCommit: { [weak self] text in self?.commitName(text) }
            )
            return cell
        }

        let cell = tableView.dequeueReusableCell(
            withIdentifier: Self.valueCellIdentifier,
            for: indexPath
        )
        cell.selectionStyle = .none
        cell.accessoryView = nil
        var content = UIListContentConfiguration.valueCell()

        switch statisticsState {
        case .loading:
            content.text = L("Загружаем статистику…")
            let spinner = UIActivityIndicatorView(style: .medium)
            spinner.startAnimating()
            cell.accessoryView = spinner
        case .loaded:
            let row = statisticsRows()[indexPath.row]
            content.text = row.title
            content.secondaryText = row.value
        case .unavailable:
            content.text = L("Статистика недоступна")
            content.textProperties.color = .secondaryLabel
        case .failed(let message):
            content = UIListContentConfiguration.subtitleCell()
            content.text = L("Не удалось загрузить. Нажмите, чтобы повторить")
            content.textProperties.color = Palette.accent
            content.secondaryText = message
            cell.selectionStyle = .default
        }
        cell.contentConfiguration = content
        return cell
    }

    func tableView(_ tableView: UITableView, didSelectRowAt indexPath: IndexPath) {
        tableView.deselectRow(at: indexPath, animated: true)
        if case .failed = statisticsState, Section(rawValue: indexPath.section) == .statistics {
            loadStatistics()
        }
    }
}
