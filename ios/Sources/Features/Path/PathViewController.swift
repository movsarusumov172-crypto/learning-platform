import OSLog
import UIKit

/// Вкладка «Путь»: тропа из узлов-уроков, сгруппированных по этапам.
final class PathViewController: UIViewController {
    /// Строка экрана: баннер курса, следующий урок, статистика, этапы с узлами и финиш.
    private enum PathRow {
        case summary
        case nextLesson(LessonSummary?)
        case statistics(PathStatistics)
        case stage(title: String)
        case lesson(LessonSummary, placement: LessonNodePlacement)
        case finish
    }

    private static let bottomScrollPadding: CGFloat = 24
    private static let logger = Logger(subsystem: "learning-platform", category: "path")

    private let environment: AppEnvironment
    private var path: LearningPath?
    private var statistics: PathStatistics?
    private var rows: [PathRow] = []
    private var loadTask: Task<Void, Never>?
    private var statisticsTask: Task<Void, Never>?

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
        statisticsTask?.cancel()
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
            statistics = nil
            statisticsTask?.cancel()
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
        if path?.id != loadedPath.id {
            // Статистика прежнего курса к новому не относится.
            statistics = nil
        }
        path = loadedPath
        rows = makeRows(for: loadedPath)
        reloadStatistics(pathID: loadedPath.id)
        refreshControl.endRefreshing()
        activityIndicator.stopAnimating()
        emptyState.isHidden = true
        tableView.isHidden = false
        navigationItem.rightBarButtonItem = makeAddButton()
        tableView.reloadData()
    }

    /// Статистика грузится отдельно: если она не пришла, карта пути всё равно работает,
    /// а на экране остаются прежние цифры или секции нет (ошибка остаётся в логе).
    private func reloadStatistics(pathID: String) {
        statisticsTask?.cancel()
        statisticsTask = Task { [weak self] in
            guard let self else { return }
            let loaded: PathStatistics?
            do {
                let repository = try environment.makeRepository()
                loaded = try await repository.loadStatistics(pathID: pathID)
            } catch is CancellationError {
                return
            } catch {
                Self.logger.error(
                    "Не удалось загрузить статистику курса: \(error.localizedDescription)"
                )
                return
            }
            // Пока шёл запрос, могли открыть другой курс: чужие цифры не показываем.
            guard let path = self.path, path.id == pathID else { return }
            statistics = loaded
            rows = makeRows(for: path)
            tableView.reloadData()
        }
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
            title: L("Путь не загрузился"),
            message: error.localizedDescription,
            actionTitle: L("Повторить"),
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
            title: L("Маршрута пока нет"),
            message: L("Выберите тему, уровень и цель — маршрут из уроков соберётся под вас."),
            actionTitle: L("Выбрать тему"),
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
        button.accessibilityLabel = L("Новый маршрут")
        return button
    }

    private func open(_ lesson: LessonSummary) {
        guard let path else { return }
        switch lesson.status {
        case .locked:
            environment.haptics.warning()
            showNoticeAlert(
                title: L("Урок пока закрыт"),
                message: L("Он откроется, когда вы пройдёте предыдущий урок.")
            )
            return
        case .completed:
            // Backend не открывает пройденный урок повторно (409 lesson_completed).
            showNoticeAlert(title: L("Урок пройден"), message: L("Этот урок вы уже завершили."))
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
        alert.addAction(UIAlertAction(title: L("Понятно"), style: .default))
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
            NextLessonCell.self,
            forCellReuseIdentifier: NextLessonCell.reuseIdentifier
        )
        tableView.register(
            PathStatisticsCell.self,
            forCellReuseIdentifier: PathStatisticsCell.reuseIdentifier
        )
        tableView.register(
            PathFinishCell.self,
            forCellReuseIdentifier: PathFinishCell.reuseIdentifier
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
        let hasLessons = path.totalLessonCount > 0
        let isPathCompleted = hasLessons && path.completedLessonCount == path.totalLessonCount
        if let next = nextLesson(in: path) {
            rows.append(.nextLesson(next))
        } else if isPathCompleted {
            rows.append(.nextLesson(nil))
        }
        if let statistics {
            rows.append(.statistics(statistics))
        }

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
        if hasLessons {
            rows.append(.finish)
        }
        return rows
    }

    private func nextLesson(in path: LearningPath) -> LessonSummary? {
        path.allLessons.first { $0.status == .available || $0.status == .inProgress }
    }

    private func makeSummaryMenu(for path: LearningPath) -> UIMenu {
        let copyGoal = UIAction(
            title: L("Скопировать цель"),
            image: .symbol("doc.on.doc")
        ) { _ in
            UIPasteboard.general.string = path.learningGoal
        }
        let newPath = UIAction(
            title: L("Создать новый маршрут"),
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
        case .nextLesson(let lesson):
            let cell = tableView.dequeueReusableCell(
                withIdentifier: NextLessonCell.reuseIdentifier,
                for: indexPath
            )
            (cell as? NextLessonCell)?.configure(lesson: lesson) { [weak self] in
                guard let self else { return }
                if let lesson {
                    self.open(lesson)
                } else {
                    self.openDirections()
                }
            }
            return cell
        case .statistics(let statistics):
            let cell = tableView.dequeueReusableCell(
                withIdentifier: PathStatisticsCell.reuseIdentifier,
                for: indexPath
            )
            (cell as? PathStatisticsCell)?.configure(statistics: statistics)
            return cell
        case .finish:
            let cell = tableView.dequeueReusableCell(
                withIdentifier: PathFinishCell.reuseIdentifier,
                for: indexPath
            )
            if let path {
                let isReached = path.completedLessonCount == path.totalLessonCount
                (cell as? PathFinishCell)?.configure(goal: path.learningGoal, isReached: isReached)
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
        case .nextLesson, .statistics, .stage, .finish:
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
            title: L("Открыть"),
            image: .symbol("arrow.up.right"),
            attributes: lesson.status == .locked ? .disabled : []
        ) { [weak self] _ in
            self?.open(lesson)
        }
        let copyTitle = UIAction(
            title: L("Скопировать название"),
            image: .symbol("doc.on.doc")
        ) { _ in
            UIPasteboard.general.string = lesson.title
        }
        return UIMenu(children: [openAction, copyTitle])
    }
}
