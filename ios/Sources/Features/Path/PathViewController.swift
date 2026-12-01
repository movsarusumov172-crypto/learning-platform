import UIKit

/// Вкладка «Путь»: карта этапов и уроков.
final class PathViewController: UIViewController {
    private static let summarySectionCount = 1

    private let environment: AppEnvironment
    private var path: LearningPath?
    private var loadTask: Task<Void, Never>?

    private let tableView = UITableView(frame: .zero, style: .insetGrouped)
    private let refreshControl = UIRefreshControl()
    private let activityIndicator = UIActivityIndicatorView(style: .large)
    private let emptyState = EmptyStateView()

    init(environment: AppEnvironment) {
        self.environment = environment
        super.init(nibName: nil, bundle: nil)
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) {
        fatalError("Экран создаётся только в коде")
    }

    deinit {
        loadTask?.cancel()
    }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .systemGroupedBackground
        setUpSubviews()

        NotificationCenter.default.addObserver(
            self,
            selector: #selector(reloadPath),
            name: .learningStateDidChange,
            object: nil
        )
        reloadPath()
    }

    // MARK: - Загрузка

    @objc private func reloadPath() {
        loadTask?.cancel()

        guard let pathID = environment.settings.currentPathID else {
            path = nil
            showEmptyPath()
            return
        }

        if path == nil {
            showLoading()
        }

        loadTask = Task { [weak self] in
            guard let self else { return }
            do {
                let repository = try environment.makeRepository()
                let loadedPath = try await repository.loadPath(id: pathID)
                show(loadedPath)
            } catch is CancellationError {
                return
            } catch let error as AppError where error.isNotFound || error.isGuestSessionLost {
                // Путь или гостевая сессия пропали (новая база, истёк срок): забываем курс
                // и предлагаем создать новый.
                environment.settings.currentPathID = nil
            } catch {
                handleLoadFailure(error)
            }
        }
    }

    @objc private func refreshByPull() {
        reloadPath()
    }

    private func show(_ loadedPath: LearningPath) {
        path = loadedPath
        refreshControl.endRefreshing()
        activityIndicator.stopAnimating()
        emptyState.isHidden = true
        tableView.isHidden = false
        navigationItem.rightBarButtonItem = makeAddButton()
        tableView.reloadData()
    }

    private func handleLoadFailure(_ error: Error) {
        refreshControl.endRefreshing()
        if path != nil {
            presentError(error) { [weak self] in self?.reloadPath() }
            return
        }
        activityIndicator.stopAnimating()
        tableView.isHidden = true
        emptyState.show(
            symbolName: SymbolName.warning,
            title: "Путь не загрузился",
            message: error.localizedDescription,
            actionTitle: "Повторить",
            action: { [weak self] in self?.reloadPath() }
        )
        emptyState.isHidden = false
    }

    private func showLoading() {
        tableView.isHidden = true
        emptyState.isHidden = true
        activityIndicator.startAnimating()
    }

    private func showEmptyPath() {
        refreshControl.endRefreshing()
        activityIndicator.stopAnimating()
        tableView.isHidden = true
        navigationItem.rightBarButtonItem = nil
        emptyState.show(
            symbolName: SymbolName.pathTab,
            title: "Маршрута пока нет",
            message: "Выберите тему, уровень и цель — маршрут из уроков соберётся под вас.",
            actionTitle: "Выбрать тему",
            action: { [weak self] in self?.openDirections() }
        )
        emptyState.isHidden = false
    }

    // MARK: - Действия

    private func openDirections() {
        tabBarController?.selectedIndex = RootTabBarController.directionsTabIndex
    }

    private func makeAddButton() -> UIBarButtonItem {
        let button = UIBarButtonItem(
            image: .symbol(SymbolName.add),
            primaryAction: UIAction { [weak self] _ in self?.openDirections() }
        )
        button.accessibilityLabel = "Новый маршрут"
        return button
    }

    private func open(_ lesson: LessonSummary) {
        guard let path else { return }
        switch lesson.status {
        case .locked:
            environment.haptics.warning()
            showNoticeAlert(
                title: "Урок пока закрыт",
                message: "Он откроется, когда вы пройдёте предыдущий урок."
            )
            return
        case .completed:
            // Backend не открывает пройденный урок повторно (409 lesson_completed).
            showNoticeAlert(title: "Урок пройден", message: "Этот урок вы уже завершили.")
            return
        case .available, .inProgress:
            break
        }

        environment.haptics.selectionChanged()
        let lessonScreen = LessonViewController(
            environment: environment,
            pathID: path.id,
            lesson: lesson
        )
        lessonScreen.onProgressChanged = { [weak self] in self?.reloadPath() }
        navigationController?.pushViewController(lessonScreen, animated: true)
    }

    private func showNoticeAlert(title: String, message: String) {
        let alert = UIAlertController(
            title: title,
            message: message,
            preferredStyle: .alert
        )
        alert.addAction(UIAlertAction(title: "Понятно", style: .default))
        present(alert, animated: true)
    }

    // MARK: - Сборка

    private func setUpSubviews() {
        tableView.dataSource = self
        tableView.delegate = self
        tableView.register(
            PathSummaryCell.self,
            forCellReuseIdentifier: PathSummaryCell.reuseIdentifier
        )
        tableView.register(
            LessonRowCell.self,
            forCellReuseIdentifier: LessonRowCell.reuseIdentifier
        )
        refreshControl.addTarget(self, action: #selector(refreshByPull), for: .valueChanged)
        tableView.refreshControl = refreshControl
        tableView.isHidden = true
        tableView.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(tableView)

        activityIndicator.hidesWhenStopped = true
        activityIndicator.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(activityIndicator)

        emptyState.isHidden = true
        emptyState.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(emptyState)

        NSLayoutConstraint.activate([
            tableView.topAnchor.constraint(equalTo: view.topAnchor),
            tableView.bottomAnchor.constraint(equalTo: view.bottomAnchor),
            tableView.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            tableView.trailingAnchor.constraint(equalTo: view.trailingAnchor),

            activityIndicator.centerXAnchor.constraint(equalTo: view.centerXAnchor),
            activityIndicator.centerYAnchor.constraint(
                equalTo: view.safeAreaLayoutGuide.centerYAnchor
            ),

            emptyState.topAnchor.constraint(equalTo: view.topAnchor),
            emptyState.bottomAnchor.constraint(equalTo: view.bottomAnchor),
            emptyState.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            emptyState.trailingAnchor.constraint(equalTo: view.trailingAnchor)
        ])
    }

    private func stage(forSection section: Int) -> Stage? {
        let stageIndex = section - Self.summarySectionCount
        guard let path, path.stages.indices.contains(stageIndex) else { return nil }
        return path.stages[stageIndex]
    }

    private func makeSummaryMenu(for path: LearningPath) -> UIMenu {
        let copyGoal = UIAction(
            title: "Скопировать цель",
            image: .symbol("doc.on.doc")
        ) { _ in
            UIPasteboard.general.string = path.learningGoal
        }
        let newPath = UIAction(
            title: "Создать новый маршрут",
            image: .symbol(SymbolName.add)
        ) { [weak self] _ in
            self?.openDirections()
        }
        return UIMenu(children: [copyGoal, newPath])
    }
}

// MARK: - Таблица

extension PathViewController: UITableViewDataSource, UITableViewDelegate {
    func numberOfSections(in tableView: UITableView) -> Int {
        guard let path else { return 0 }
        return Self.summarySectionCount + path.stages.count
    }

    func tableView(_ tableView: UITableView, numberOfRowsInSection section: Int) -> Int {
        guard section >= Self.summarySectionCount else { return 1 }
        return stage(forSection: section)?.lessons.count ?? 0
    }

    func tableView(_ tableView: UITableView, titleForHeaderInSection section: Int) -> String? {
        stage(forSection: section)?.title
    }

    func tableView(
        _ tableView: UITableView,
        cellForRowAt indexPath: IndexPath
    ) -> UITableViewCell {
        guard let path else { return UITableViewCell() }

        if indexPath.section < Self.summarySectionCount {
            let cell = tableView.dequeueReusableCell(
                withIdentifier: PathSummaryCell.reuseIdentifier,
                for: indexPath
            )
            if let summaryCell = cell as? PathSummaryCell {
                summaryCell.configure(path: path, isDemo: environment.settings.dataSource == .demo)
            }
            return cell
        }

        let cell = tableView.dequeueReusableCell(
            withIdentifier: LessonRowCell.reuseIdentifier,
            for: indexPath
        )
        if let lesson = stage(forSection: indexPath.section)?.lessons[indexPath.row] {
            (cell as? LessonRowCell)?.configure(lesson: lesson)
        }
        return cell
    }

    func tableView(_ tableView: UITableView, didSelectRowAt indexPath: IndexPath) {
        tableView.deselectRow(at: indexPath, animated: true)
        guard indexPath.section >= Self.summarySectionCount,
              let lesson = stage(forSection: indexPath.section)?.lessons[indexPath.row]
        else { return }
        open(lesson)
    }

    func tableView(
        _ tableView: UITableView,
        contextMenuConfigurationForRowAt indexPath: IndexPath,
        point: CGPoint
    ) -> UIContextMenuConfiguration? {
        if indexPath.section < Self.summarySectionCount {
            guard let path else { return nil }
            return UIContextMenuConfiguration(identifier: nil, previewProvider: nil) {
                [weak self] _ in
                self?.makeSummaryMenu(for: path)
            }
        }
        guard let lesson = stage(forSection: indexPath.section)?.lessons[indexPath.row] else {
            return nil
        }

        return UIContextMenuConfiguration(identifier: nil, previewProvider: nil) { [weak self] _ in
            let openAction = UIAction(
                title: "Открыть",
                image: .symbol("arrow.up.right"),
                attributes: lesson.status == .locked ? .disabled : []
            ) { _ in
                self?.open(lesson)
            }
            let copyTitle = UIAction(
                title: "Скопировать название",
                image: .symbol("doc.on.doc")
            ) { _ in
                UIPasteboard.general.string = lesson.title
            }
            return UIMenu(children: [openAction, copyTitle])
        }
    }
}
