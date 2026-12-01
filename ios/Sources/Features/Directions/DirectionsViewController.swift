import OSLog
import UIKit

/// Вкладка «Главная»: карточка текущего курса, список тем и «Своя тема».
final class DirectionsViewController: UIViewController {
    private enum Section: Int {
        case continueLearning
        case directions
        case customTopic
    }

    private enum Item: Hashable {
        case continueLearning
        case direction(Direction)
        case customTopic
    }

    private static let estimatedRowHeight: CGFloat = 84
    private static let estimatedContinueHeight: CGFloat = 220
    private static let introHeaderHeight: CGFloat = 72
    private static let logger = Logger(subsystem: "learning-platform", category: "home")

    private let environment: AppEnvironment
    private var directions: [Direction] = []
    private var hasLoadedDirections = false
    private var currentPath: LearningPath?
    private var directionsTask: Task<Void, Never>?
    private var pathTask: Task<Void, Never>?

    private lazy var collectionView = UICollectionView(
        frame: .zero,
        collectionViewLayout: makeLayout()
    )
    private lazy var dataSource = makeDataSource()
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
        directionsTask?.cancel()
        pathTask?.cancel()
    }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .systemGroupedBackground
        // Вкладка называется «Главная», а заголовок экрана — название продукта, как на сайте.
        navigationItem.title = L("Точка роста")
        setUpSubviews()
        // Источник данных создаём сразу, а не лениво внутри первой раскладки коллекции.
        _ = dataSource

        NotificationCenter.default.addObserver(
            self,
            selector: #selector(reloadContent),
            name: .learningStateDidChange,
            object: nil
        )
        NotificationCenter.default.addObserver(
            self,
            selector: #selector(reloadGreeting),
            name: .profileDidChange,
            object: nil
        )
        reloadContent()
    }

    override func viewWillAppear(_ animated: Bool) {
        super.viewWillAppear(animated)
        // Урок мог быть пройден на другой вкладке: прогресс в карточке курса обновляем.
        if hasLoadedDirections {
            reloadCurrentPath()
        }
    }

    // MARK: - Загрузка

    @objc private func reloadContent() {
        reloadDirections()
        reloadCurrentPath()
    }

    private func reloadDirections() {
        directionsTask?.cancel()
        if directions.isEmpty {
            setState(loading: true)
        }

        directionsTask = Task { [weak self] in
            guard let self else { return }
            do {
                let repository = try environment.makeRepository()
                directions = try await repository.loadDirections()
                hasLoadedDirections = true
                setState(loading: false)
                applySnapshot()
            } catch is CancellationError {
                return
            } catch {
                showFailure(error)
            }
        }
    }

    /// Карточка курса — дополнение к главной. Если путь не загрузился, карточки просто нет:
    /// саму ошибку пользователь увидит на вкладке «Мой маршрут», здесь она только в логе.
    private func reloadCurrentPath() {
        pathTask?.cancel()
        guard let pathID = environment.settings.currentPathID else {
            currentPath = nil
            applySnapshot()
            return
        }

        pathTask = Task { [weak self] in
            guard let self else { return }
            do {
                let repository = try environment.makeRepository()
                currentPath = try await repository.loadPath(id: pathID)
            } catch is CancellationError {
                return
            } catch {
                Self.logger.error(
                    "Не удалось загрузить курс для главной: \(error.localizedDescription)"
                )
                currentPath = nil
            }
            applySnapshot()
        }
    }

    /// Имя в приветствии сменилось: перерисовываем секцию тем вместе с её заголовком.
    @objc private func reloadGreeting() {
        var snapshot = dataSource.snapshot()
        guard snapshot.sectionIdentifiers.contains(.directions) else { return }
        snapshot.reloadSections([.directions])
        dataSource.apply(snapshot, animatingDifferences: false)
    }

    private func applySnapshot() {
        // Пока каталог не пришёл, карточку курса не показываем отдельно от тем.
        guard hasLoadedDirections else { return }

        let wasCardShown = dataSource.snapshot().itemIdentifiers.contains(.continueLearning)
        var snapshot = NSDiffableDataSourceSnapshot<Section, Item>()
        if currentPath != nil {
            snapshot.appendSections([.continueLearning])
            snapshot.appendItems([.continueLearning], toSection: .continueLearning)
            if wasCardShown {
                // Данные курса меняются без смены идентификатора: карточку перенастраиваем.
                snapshot.reconfigureItems([.continueLearning])
            }
        }
        snapshot.appendSections([.directions, .customTopic])
        snapshot.appendItems(directions.map(Item.direction), toSection: .directions)
        snapshot.appendItems([.customTopic], toSection: .customTopic)
        dataSource.apply(snapshot, animatingDifferences: !UIAccessibility.isReduceMotionEnabled)
    }

    private func showFailure(_ error: Error) {
        setState(loading: false, collectionHidden: true)
        emptyState.show(
            symbolName: SymbolName.warning,
            title: L("Темы не загрузились"),
            message: error.localizedDescription,
            actionTitle: L("Повторить"),
            action: { [weak self] in self?.reloadContent() }
        )
        emptyState.isHidden = false
    }

    private func setState(loading: Bool, collectionHidden: Bool = false) {
        collectionView.isHidden = loading || collectionHidden
        emptyState.isHidden = true
        if loading {
            activityIndicator.startAnimating()
        } else {
            activityIndicator.stopAnimating()
        }
    }

    // MARK: - Сборка

    private func setUpSubviews() {
        collectionView.backgroundColor = .clear
        collectionView.delegate = self
        collectionView.alwaysBounceVertical = true
        collectionView.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(collectionView)

        activityIndicator.hidesWhenStopped = true
        activityIndicator.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(activityIndicator)

        emptyState.isHidden = true
        emptyState.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(emptyState)

        NSLayoutConstraint.activate([
            collectionView.topAnchor.constraint(equalTo: view.topAnchor),
            collectionView.bottomAnchor.constraint(equalTo: view.bottomAnchor),
            collectionView.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            collectionView.trailingAnchor.constraint(equalTo: view.trailingAnchor),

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

    /// Одна колонка карточек во всю ширину: на телефоне две колонки не помещают длинные
    /// названия тем.
    private func makeLayout() -> UICollectionViewLayout {
        UICollectionViewCompositionalLayout { [weak self] sectionIndex, _ in
            let section = self?.dataSource.sectionIdentifier(for: sectionIndex)
            let estimatedHeight = section == .continueLearning
                ? Self.estimatedContinueHeight
                : Self.estimatedRowHeight
            let size = NSCollectionLayoutSize(
                widthDimension: .fractionalWidth(1),
                heightDimension: .estimated(estimatedHeight)
            )
            let item = NSCollectionLayoutItem(layoutSize: size)
            let group = NSCollectionLayoutGroup.horizontal(layoutSize: size, subitems: [item])

            let layoutSection = NSCollectionLayoutSection(group: group)
            if section == .directions {
                layoutSection.boundarySupplementaryItems = [Self.makeIntroHeaderItem()]
            }
            layoutSection.interGroupSpacing = Layout.stackSpacing
            layoutSection.contentInsets = NSDirectionalEdgeInsets(
                top: Layout.stackSpacing,
                leading: Layout.screenMargin,
                bottom: Layout.stackSpacing,
                trailing: Layout.screenMargin
            )
            return layoutSection
        }
    }

    private static func makeIntroHeaderItem() -> NSCollectionLayoutBoundarySupplementaryItem {
        NSCollectionLayoutBoundarySupplementaryItem(
            layoutSize: NSCollectionLayoutSize(
                widthDimension: .fractionalWidth(1),
                heightDimension: .estimated(Self.introHeaderHeight)
            ),
            elementKind: UICollectionView.elementKindSectionHeader,
            alignment: .top
        )
    }

    private func makeDataSource() -> UICollectionViewDiffableDataSource<Section, Item> {
        let directionRegistration = UICollectionView.CellRegistration<DirectionCell, Item> {
            cell, _, item in
            switch item {
            case .direction(let direction):
                cell.configure(direction: direction)
            case .customTopic:
                cell.configureCustomTopic()
            case .continueLearning:
                break
            }
        }
        let continueRegistration = UICollectionView.CellRegistration<ContinueCardCell, Item> {
            [weak self] cell, _, _ in
            if let path = self?.currentPath {
                cell.configure(path: path)
            }
        }
        let headerRegistration = UICollectionView.SupplementaryRegistration<IntroHeaderView>(
            elementKind: UICollectionView.elementKindSectionHeader
        ) { [weak self] header, _, _ in
            let name = self?.environment.settings.profileName ?? ""
            header.configure(
                title: name.isEmpty
                    ? L("Чему хотите научиться?")
                    : L("%@, чему хотите научиться?", name),
                subtitle: L("Выберите тему — соберём маршрут под ваш уровень и цель.")
            )
        }

        let dataSource = UICollectionViewDiffableDataSource<Section, Item>(
            collectionView: collectionView
        ) { collectionView, indexPath, item in
            if case .continueLearning = item {
                return collectionView.dequeueConfiguredReusableCell(
                    using: continueRegistration,
                    for: indexPath,
                    item: item
                )
            }
            return collectionView.dequeueConfiguredReusableCell(
                using: directionRegistration,
                for: indexPath,
                item: item
            )
        }
        dataSource.supplementaryViewProvider = { collectionView, _, indexPath in
            collectionView.dequeueConfiguredReusableSupplementary(
                using: headerRegistration,
                for: indexPath
            )
        }
        return dataSource
    }
}

extension DirectionsViewController: UICollectionViewDelegate {
    func collectionView(_ collectionView: UICollectionView, didSelectItemAt indexPath: IndexPath) {
        collectionView.deselectItem(at: indexPath, animated: true)
        guard let item = dataSource.itemIdentifier(for: indexPath) else { return }

        environment.haptics.selectionChanged()
        let source: TopicSource
        switch item {
        case .continueLearning:
            tabBarController?.selectedIndex = RootTabBarController.pathTabIndex
            return
        case .direction(let direction):
            source = .direction(direction)
        case .customTopic:
            source = .customTopic
        }

        let setup = PathSetupViewController(environment: environment, source: source)
        navigationController?.pushViewController(setup, animated: true)
    }
}
