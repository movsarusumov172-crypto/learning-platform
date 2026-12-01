import UIKit

/// Второй шаг создания пути: специализация или своя тема, уровень, цель.
final class PathSetupViewController: UIViewController {
    private enum Section: Int, CaseIterable {
        case topic
        case level
        case goal
    }

    private static let topicCellIdentifier = "TopicCell"
    private static let levelCellIdentifier = "LevelCell"

    private let environment: AppEnvironment
    private let source: TopicSource

    private var selectedSpecialization: Specialization?
    private var customTopic = ""
    private var level = LearnerLevel.beginner
    private var goal = ""
    private var createTask: Task<Void, Never>?

    private let tableView = UITableView(frame: .zero, style: .insetGrouped)
    private let actionBar = BottomActionBar()
    private let loadingOverlay = LoadingOverlayView()

    init(environment: AppEnvironment, source: TopicSource) {
        self.environment = environment
        self.source = source
        super.init(nibName: nil, bundle: nil)
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) {
        fatalError("Экран создаётся только в коде")
    }

    deinit {
        createTask?.cancel()
    }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .systemGroupedBackground
        navigationItem.largeTitleDisplayMode = .never
        title = L("Новый маршрут")
        setUpSubviews()
        updateCreateButton()
    }

    // MARK: - Создание пути

    private func createPath() {
        let request: CreatePathRequest
        do {
            request = try CreatePathRequest.make(
                source: source,
                specialization: selectedSpecialization,
                customTopic: customTopic,
                level: level,
                goal: goal
            )
        } catch {
            presentError(error)
            return
        }

        view.endEditing(true)
        loadingOverlay.setLoading(true, message: L("Собираем маршрут…"))

        createTask = Task { [weak self] in
            guard let self else { return }
            do {
                let repository = try environment.makeRepository()
                let path = try await repository.createPath(request)
                finishCreating(path)
            } catch is CancellationError {
                return
            } catch {
                loadingOverlay.setLoading(false)
                environment.haptics.error()
                presentError(error) { [weak self] in self?.createPath() }
            }
        }
    }

    private func finishCreating(_ path: LearningPath) {
        loadingOverlay.setLoading(false)
        environment.haptics.success()
        environment.settings.currentPathID = path.id
        navigationController?.popToRootViewController(animated: false)
        tabBarController?.selectedIndex = RootTabBarController.pathTabIndex
    }

    private func updateCreateButton() {
        let isGoalFilled = !goal.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
        var isTopicFilled = true
        if case .customTopic = source {
            isTopicFilled = !customTopic.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
        }
        actionBar.button.isEnabled = isGoalFilled && isTopicFilled
    }

    // MARK: - Сборка

    private func setUpSubviews() {
        tableView.dataSource = self
        tableView.delegate = self
        tableView.keyboardDismissMode = .interactive
        tableView.register(
            TextFieldCell.self,
            forCellReuseIdentifier: TextFieldCell.reuseIdentifier
        )
        tableView.register(
            UITableViewCell.self,
            forCellReuseIdentifier: Self.levelCellIdentifier
        )
        tableView.register(UITableViewCell.self, forCellReuseIdentifier: Self.topicCellIdentifier)
        tableView.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(tableView)

        actionBar.setTitle(L("Создать маршрут"), symbolName: "wand.and.stars")
        actionBar.button.addAction(
            UIAction { [weak self] _ in self?.createPath() },
            for: .primaryActionTriggered
        )
        actionBar.install(in: view, below: tableView)

        loadingOverlay.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(loadingOverlay)

        NSLayoutConstraint.activate([
            tableView.topAnchor.constraint(equalTo: view.topAnchor),
            tableView.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            tableView.trailingAnchor.constraint(equalTo: view.trailingAnchor),

            loadingOverlay.topAnchor.constraint(equalTo: view.topAnchor),
            loadingOverlay.bottomAnchor.constraint(equalTo: view.bottomAnchor),
            loadingOverlay.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            loadingOverlay.trailingAnchor.constraint(equalTo: view.trailingAnchor)
        ])
    }

    private func makeSpecializationMenu(for direction: Direction) -> UIMenu {
        let noneAction = UIAction(
            title: L("Любая"),
            state: selectedSpecialization == nil ? .on : .off
        ) { [weak self] _ in
            self?.selectedSpecialization = nil
            self?.environment.haptics.selectionChanged()
        }
        let specializationActions = direction.specializations.map { specialization in
            UIAction(
                title: specialization.title,
                state: selectedSpecialization == specialization ? .on : .off
            ) { [weak self] _ in
                self?.selectedSpecialization = specialization
                self?.environment.haptics.selectionChanged()
            }
        }
        return UIMenu(children: [noneAction] + specializationActions)
    }
}

// MARK: - Таблица

extension PathSetupViewController: UITableViewDataSource, UITableViewDelegate {
    func numberOfSections(in tableView: UITableView) -> Int {
        Section.allCases.count
    }

    func tableView(_ tableView: UITableView, numberOfRowsInSection section: Int) -> Int {
        switch Section(rawValue: section) {
        case .topic:
            if case .direction = source { return 2 }
            return 1
        case .level:
            return LearnerLevel.allCases.count
        case .goal, .none:
            return 1
        }
    }

    func tableView(_ tableView: UITableView, titleForHeaderInSection section: Int) -> String? {
        switch Section(rawValue: section) {
        case .topic:
            return L("Тема")
        case .level:
            return L("Ваш уровень")
        case .goal:
            return L("Цель обучения")
        case .none:
            return nil
        }
    }

    func tableView(_ tableView: UITableView, titleForFooterInSection section: Int) -> String? {
        guard case .goal = Section(rawValue: section) else { return nil }
        return L("Цель помогает подобрать уроки и их порядок.")
    }

    func tableView(
        _ tableView: UITableView,
        cellForRowAt indexPath: IndexPath
    ) -> UITableViewCell {
        switch Section(rawValue: indexPath.section) {
        case .topic:
            return topicCell(for: indexPath, in: tableView)
        case .level:
            return levelCell(in: tableView, for: indexPath)
        case .goal, .none:
            return goalCell(in: tableView, for: indexPath)
        }
    }

    private func topicCell(
        for indexPath: IndexPath,
        in tableView: UITableView
    ) -> UITableViewCell {
        guard case .direction(let direction) = source else {
            let cell = tableView.dequeueReusableCell(
                withIdentifier: TextFieldCell.reuseIdentifier,
                for: indexPath
            )
            (cell as? TextFieldCell)?.configure(
                placeholder: L("Например, основы шахмат"),
                text: customTopic,
                onTextChange: { [weak self] text in
                    self?.customTopic = text
                    self?.updateCreateButton()
                }
            )
            return cell
        }

        let cell = tableView.dequeueReusableCell(
            withIdentifier: Self.topicCellIdentifier,
            for: indexPath
        )
        cell.selectionStyle = .none
        cell.accessoryView = nil

        var content = cell.defaultContentConfiguration()
        if indexPath.row == 0 {
            content.text = direction.title
            content.secondaryText = L("Направление")
        } else {
            content.text = L("Специализация")
            cell.accessoryView = makeSpecializationButton(for: direction)
        }
        cell.contentConfiguration = content
        return cell
    }

    private func makeSpecializationButton(for direction: Direction) -> UIButton {
        var configuration = UIButton.Configuration.plain()
        configuration.title = selectedSpecialization?.title ?? L("Любая")

        let button = UIButton(configuration: configuration)
        button.menu = makeSpecializationMenu(for: direction)
        button.showsMenuAsPrimaryAction = true
        button.changesSelectionAsPrimaryAction = true
        button.accessibilityLabel = L("Специализация")
        button.sizeToFit()
        return button
    }

    /// Уровень — три строки с галочкой, как карточки выбора на сайте.
    private func levelCell(
        in tableView: UITableView,
        for indexPath: IndexPath
    ) -> UITableViewCell {
        let cell = tableView.dequeueReusableCell(
            withIdentifier: Self.levelCellIdentifier,
            for: indexPath
        )
        let rowLevel = LearnerLevel.allCases[indexPath.row]

        var content = cell.defaultContentConfiguration()
        content.text = rowLevel.title
        content.secondaryText = rowLevel.detail
        cell.contentConfiguration = content
        cell.accessoryType = rowLevel == level ? .checkmark : .none
        cell.accessibilityTraits = rowLevel == level ? [.button, .selected] : [.button]
        return cell
    }

    func tableView(_ tableView: UITableView, didSelectRowAt indexPath: IndexPath) {
        tableView.deselectRow(at: indexPath, animated: true)
        guard case .level = Section(rawValue: indexPath.section) else { return }

        level = LearnerLevel.allCases[indexPath.row]
        environment.haptics.selectionChanged()
        tableView.reloadSections([indexPath.section], with: .none)
    }

    func tableView(_ tableView: UITableView, shouldHighlightRowAt indexPath: IndexPath) -> Bool {
        guard case .level = Section(rawValue: indexPath.section) else { return false }
        return true
    }

    private func goalCell(in tableView: UITableView, for indexPath: IndexPath) -> UITableViewCell {
        let cell = tableView.dequeueReusableCell(
            withIdentifier: TextFieldCell.reuseIdentifier,
            for: indexPath
        )
        (cell as? TextFieldCell)?.configure(
            placeholder: L("Например, написать небольшую программу"),
            text: goal,
            onTextChange: { [weak self] text in
                self?.goal = text
                self?.updateCreateButton()
            }
        )
        return cell
    }
}
