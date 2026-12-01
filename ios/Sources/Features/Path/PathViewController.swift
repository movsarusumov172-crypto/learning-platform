import UIKit

/// Вкладка «Путь»: тропа из узлов-уроков, сгруппированных по этапам.
final class PathViewController: UIViewController {
    /// Строка тропы: баннер курса, название этапа или узел урока.
    private enum PathRow {
        case summary
        case stage(title: String)
        case lesson(LessonSummary, placement: LessonNodePlacement)
    }

    private static let bottomScrollPadding: CGFloat = 24

    private let environment: AppEnvironment
    private var path: LearningPath?
    private var rows: [PathRow] = []
    private var loadTask: Task<Void, Never>?

    private let tableView = UITableView(frame: .zero, style: .plain)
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
        view.backgroundColor = .systemBackground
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
            rows = []
            tableView.reloadData()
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
        rows = makeRows(for: loadedPath)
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
            StageHeaderCell.self,
            forCellReuseIdentifier: StageHeaderCell.reuseIdentifier
        )
        tableView.register(
            LessonNodeCell.self,
            forCellReuseIdentifier: LessonNodeCell.reuseIdentifier
        )
        tableView.separatorStyle = .none
        tableView.backgroundColor = .systemBackground
        tableView.contentInset.bottom = Self.bottomScrollPadding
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

    /// Узлы всех уроков идут сквозной нумерацией: так тропа виляет непрерывно через этапы.
    /// Пунктир тянется только между уроками одного этапа.
    private func makeRows(for path: LearningPath) -> [PathRow] {
        var rows: [PathRow] = [.summary]
        var lessonIndex = 0
        for stage in path.stages {
            rows.append(.stage(title: stage.title))
            for (position, lesson) in stage.lessons.enumerated() {
                let hasPrevious = position > 0
                let hasNext = position + 1 < stage.lessons.count
                let placement = LessonNodePlacement(
                    offset: LessonNodePlacement.offset(forLessonAt: lessonIndex),
                    previousOffset: hasPrevious
                        ? LessonNodePlacement.offset(forLessonAt: lessonIndex - 1)
                        : nil,
                    nextOffset: hasNext
                        ? LessonNodePlacement.offset(forLessonAt: lessonIndex + 1)
                        : nil,
                    isPreviousCompleted: hasPrevious
                        && stage.lessons[position - 1].status == .completed
                )
                rows.append(.lesson(lesson, placement: placement))
                lessonIndex += 1
            }
        }
        return rows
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
    func tableView(_ tableView: UITableView, numberOfRowsInSection section: Int) -> Int {
        rows.count
    }

    func tableView(
        _ tableView: UITableView,
        cellForRowAt indexPath: IndexPath
    ) -> UITableViewCell {
        switch rows[indexPath.row] {
        case .summary:
            let cell = tableView.dequeueReusableCell(
                withIdentifier: PathSummaryCell.reuseIdentifier,
                for: indexPath
            )
            if let path, let summaryCell = cell as? PathSummaryCell {
                summaryCell.configure(path: path, isDemo: environment.settings.dataSource == .demo)
            }
            return cell
        case .stage(let title):
            let cell = tableView.dequeueReusableCell(
                withIdentifier: StageHeaderCell.reuseIdentifier,
                for: indexPath
            )
            (cell as? StageHeaderCell)?.configure(title: title)
            return cell
        case .lesson(let lesson, let placement):
            let cell = tableView.dequeueReusableCell(
                withIdentifier: LessonNodeCell.reuseIdentifier,
                for: indexPath
            )
            (cell as? LessonNodeCell)?.configure(lesson: lesson, placement: placement)
            return cell
        }
    }

    func tableView(_ tableView: UITableView, didSelectRowAt indexPath: IndexPath) {
        tableView.deselectRow(at: indexPath, animated: true)
        if case .lesson(let lesson, _) = rows[indexPath.row] {
            open(lesson)
        }
    }

    func tableView(
        _ tableView: UITableView,
        contextMenuConfigurationForRowAt indexPath: IndexPath,
        point: CGPoint
    ) -> UIContextMenuConfiguration? {
        switch rows[indexPath.row] {
        case .summary:
            guard let path else { return nil }
            return UIContextMenuConfiguration(identifier: nil, previewProvider: nil) {
                [weak self] _ in
                self?.makeSummaryMenu(for: path)
            }
        case .stage:
            return nil
        case .lesson(let lesson, _):
            return UIContextMenuConfiguration(identifier: nil, previewProvider: nil) {
                [weak self] _ in
                self?.makeLessonMenu(for: lesson)
            }
        }
    }

    private func makeLessonMenu(for lesson: LessonSummary) -> UIMenu {
        let openAction = UIAction(
            title: "Открыть",
            image: .symbol("arrow.up.right"),
            attributes: lesson.status == .locked ? .disabled : []
        ) { [weak self] _ in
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
