import UIKit

/// Карточка направления в сетке: плитка с символом, название, число специализаций.
final class DirectionCell: UICollectionViewCell {
    static let reuseIdentifier = "DirectionCell"

    private static let symbolPointSize: CGFloat = 22
    private static let fallbackSymbol = "book.closed"
    private static let customTopicSymbol = "pencil.line"
    /// Символы для демо-направлений. Контракт не передаёт иконок, поэтому для неизвестных
    /// направлений с сервера используется запасной символ.
    private static let symbolByDirectionID = [
        "programming": "chevron.left.forwardslash.chevron.right",
        "languages": "character.bubble",
        "math": "function",
        "design": "pencil.and.ruler"
    ]

    private let tileView = UIView()
    private let symbolView = UIImageView()
    private let titleLabel = UILabel.make(.headline)
    private let subtitleLabel = UILabel.make(.footnote, color: .secondaryLabel)

    override init(frame: CGRect) {
        super.init(frame: frame)
        setUpLayout()
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) {
        fatalError("Экран создаётся только в коде")
    }

    func configure(direction: Direction) {
        let symbolName = Self.symbolByDirectionID[direction.id] ?? Self.fallbackSymbol
        symbolView.image = .symbol(symbolName, pointSize: Self.symbolPointSize)
        titleLabel.text = direction.title
        subtitleLabel.text = Self.specializationsText(count: direction.specializations.count)
    }

    func configureCustomTopic() {
        symbolView.image = .symbol(Self.customTopicSymbol, pointSize: Self.symbolPointSize)
        titleLabel.text = "Своя тема"
        subtitleLabel.text = "Опишите, что хотите изучить"
    }

    override var isHighlighted: Bool {
        didSet {
            Motion.animate { self.alpha = self.isHighlighted ? 0.6 : 1 }
        }
    }

    private func setUpLayout() {
        contentView.backgroundColor = .secondarySystemGroupedBackground
        contentView.layer.cornerRadius = Layout.cardCornerRadius
        contentView.layer.cornerCurve = .continuous

        tileView.backgroundColor = Palette.accentTile
        tileView.layer.cornerRadius = Layout.iconTileSize / 4
        tileView.layer.cornerCurve = .continuous
        tileView.translatesAutoresizingMaskIntoConstraints = false

        symbolView.tintColor = Palette.accent
        symbolView.contentMode = .center
        symbolView.translatesAutoresizingMaskIntoConstraints = false
        symbolView.isAccessibilityElement = false
        tileView.addSubview(symbolView)

        let textStack = UIStackView(arrangedSubviews: [titleLabel, subtitleLabel])
        textStack.axis = .vertical
        textStack.spacing = 2

        let stack = UIStackView(arrangedSubviews: [tileView, UIView(), textStack])
        stack.axis = .vertical
        stack.alignment = .leading
        stack.spacing = Layout.stackSpacing
        stack.translatesAutoresizingMaskIntoConstraints = false
        contentView.addSubview(stack)

        let inset = Layout.stackSpacing + 4
        NSLayoutConstraint.activate([
            tileView.widthAnchor.constraint(equalToConstant: Layout.iconTileSize),
            tileView.heightAnchor.constraint(equalToConstant: Layout.iconTileSize),
            symbolView.centerXAnchor.constraint(equalTo: tileView.centerXAnchor),
            symbolView.centerYAnchor.constraint(equalTo: tileView.centerYAnchor),

            stack.topAnchor.constraint(equalTo: contentView.topAnchor, constant: inset),
            stack.leadingAnchor.constraint(equalTo: contentView.leadingAnchor, constant: inset),
            stack.trailingAnchor.constraint(equalTo: contentView.trailingAnchor, constant: -inset),
            stack.bottomAnchor.constraint(equalTo: contentView.bottomAnchor, constant: -inset)
        ])
    }

    private static func specializationsText(count: Int) -> String {
        switch count {
        case 0:
            return "Без специализаций"
        case 1:
            return "1 специализация"
        case 2...4:
            return "\(count) специализации"
        default:
            return "\(count) специализаций"
        }
    }
}
