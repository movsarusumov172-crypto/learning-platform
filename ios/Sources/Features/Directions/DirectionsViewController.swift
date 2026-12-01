import UIKit

/// Вкладка «Направления»: сетка карточек и отдельная карточка «Своя тема».
final class DirectionsViewController: UIViewController {
    private enum Section: Int {
        case directions
        case customTopic
    }

    private enum Item: Hashable {
        case direction(Direction)
        case customTopic
    }

    private static let gridColumnCount = 2
    private static let cardHeight: CGFloat = 156
    private static let customCardHeight: CGFloat = 112
    private static let introHeaderHeight: CGFloat = 72

    private let environment: AppEnvironment
    private var loadTask: Task<Void, Never>?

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
        loadTask?.cancel()
    }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .systemGroupedBackground
        // Вкладка называется «Главная», а заголовок экрана — название продукта, как на сайте.
        navigationItem.title = "Точка роста"
        setUpSubviews()

        NotificationCenter.default.addObserver(
            self,
            selector: #selector(reloadDirections),
            name: .learningStateDidChange,
            object: nil
        )
        reloadDirections()
    }

    // MARK: - Загрузка

    @objc private func reloadDirections() {
        loadTask?.cancel()
        setState(loading: true)

        loadTask = Task { [weak self] in
            guard let self else { return }
            do {
                let repository = try environment.makeRepository()
                let directions = try await repository.loadDirections()
                show(directions)
            } catch is CancellationError {
                return
            } catch {
                showFailure(error)
            }
        }
    }

    private func show(_ directions: [Direction]) {
        var snapshot = NSDiffableDataSourceSnapshot<Section, Item>()
        snapshot.appendSections([.directions, .customTopic])
        snapshot.appendItems(directions.map(Item.direction), toSection: .directions)
        snapshot.appendItems([.customTopic], toSection: .customTopic)
        dataSource.apply(snapshot, animatingDifferences: !UIAccessibility.isReduceMotionEnabled)
        setState(loading: false)
    }

    private func showFailure(_ error: Error) {
        setState(loading: false, collectionHidden: true)
        emptyState.show(
            symbolName: SymbolName.warning,
            title: "Темы не загрузились",
            message: error.localizedDescription,
            actionTitle: "Повторить",
            action: { [weak self] in self?.reloadDirections() }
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

    private func makeLayout() -> UICollectionViewLayout {
        UICollectionViewCompositionalLayout { sectionIndex, _ in
            let isGrid = sectionIndex == Section.directions.rawValue
            let columnCount = isGrid ? Self.gridColumnCount : 1
            let height = isGrid ? Self.cardHeight : Self.customCardHeight

            let item = NSCollectionLayoutItem(
                layoutSize: NSCollectionLayoutSize(
                    widthDimension: .fractionalWidth(1),
                    heightDimension: .fractionalHeight(1)
                )
            )
            let group = NSCollectionLayoutGroup.horizontal(
                layoutSize: NSCollectionLayoutSize(
                    widthDimension: .fractionalWidth(1),
                    heightDimension: .estimated(height)
                ),
                repeatingSubitem: item,
                count: columnCount
            )
            group.interItemSpacing = .fixed(Layout.stackSpacing)

            let section = NSCollectionLayoutSection(group: group)
            if isGrid {
                section.boundarySupplementaryItems = [Self.makeIntroHeaderItem()]
            }
            section.interGroupSpacing = Layout.stackSpacing
            section.contentInsets = NSDirectionalEdgeInsets(
                top: Layout.stackSpacing,
                leading: Layout.screenMargin,
                bottom: Layout.stackSpacing,
                trailing: Layout.screenMargin
            )
            return section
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
        let registration = UICollectionView.CellRegistration<DirectionCell, Item> {
            cell, _, item in
            switch item {
            case .direction(let direction):
                cell.configure(direction: direction)
            case .customTopic:
                cell.configureCustomTopic()
            }
        }
        let headerRegistration = UICollectionView.SupplementaryRegistration<IntroHeaderView>(
            elementKind: UICollectionView.elementKindSectionHeader
        ) { header, _, _ in
            header.configure(
                title: "Чему хотите научиться?",
                subtitle: "Выберите тему — соберём маршрут под ваш уровень и цель."
            )
        }

        let dataSource = UICollectionViewDiffableDataSource<Section, Item>(
            collectionView: collectionView
        ) { collectionView, indexPath, item in
            collectionView.dequeueConfiguredReusableCell(
                using: registration,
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

        let source: TopicSource
        switch item {
        case .direction(let direction):
            source = .direction(direction)
        case .customTopic:
            source = .customTopic
        }

        environment.haptics.selectionChanged()
        let setup = PathSetupViewController(environment: environment, source: source)
        navigationController?.pushViewController(setup, animated: true)
    }
}
