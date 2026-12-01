import UIKit

/// Строка-карточка темы на главной: плитка с символом, название, специализации и стрелка.
final class DirectionCell: UICollectionViewCell {
    private static let symbolPointSize: CGFloat = 24
    private static let tileSize: CGFloat = 52
    private static let contentInset: CGFloat = 16
    private static let fallbackSymbol = "book.closed"
    private static let customTopicSymbol = "pencil.line"
    /// Контракт не передаёт иконок: символы подобраны по id направлений Backend и демо.
    private static let symbolByDirectionID = [
        "programming": "chevron.left.forwardslash.chevron.right",
        "english": "character.bubble",
        "neural-networks": "brain.head.profile",
        "exam-preparation": "graduationcap",
        "languages": "character.bubble",
        "math": "function",
        "design": "pencil.and.ruler"
    ]

    private let tileView = UIView()
    private let symbolView = UIImageView()
    private let titleLabel = UILabel.make(.headline)
    private let subtitleLabel = UILabel.make(.subheadline, color: .secondaryLabel)
    private let chevronView = UIImageView(image: .symbol("chevron.right"))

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

        // Пустая подпись лучше, чем «Без специализаций»: это звучит как пустой курс.
        let specializations = direction.specializations.map(\.title).joined(separator: ", ")
        subtitleLabel.text = specializations
        subtitleLabel.isHidden = specializations.isEmpty
        accessibilityLabel = [direction.title, specializations]
            .filter { !$0.isEmpty }
            .joined(separator: ". ")
    }

    func configureCustomTopic() {
        symbolView.image = .symbol(Self.customTopicSymbol, pointSize: Self.symbolPointSize)
        titleLabel.text = L("Своя тема")
        subtitleLabel.text = L("Опишите, что хотите изучить")
        subtitleLabel.isHidden = false
        accessibilityLabel = L("Своя тема. Опишите, что хотите изучить")
    }

    override var isHighlighted: Bool {
        didSet {
            Motion.animate { self.alpha = self.isHighlighted ? 0.6 : 1 }
        }
    }

    private func setUpLayout() {
        isAccessibilityElement = true
        accessibilityTraits = .button

        contentView.backgroundColor = .secondarySystemGroupedBackground
        contentView.layer.cornerRadius = Layout.cardCornerRadius
        contentView.layer.cornerCurve = .continuous

        tileView.backgroundColor = Palette.accentTile
        tileView.layer.cornerRadius = Self.tileSize / 4
        tileView.layer.cornerCurve = .continuous
        tileView.translatesAutoresizingMaskIntoConstraints = false

        symbolView.tintColor = Palette.accent
        symbolView.contentMode = .center
        symbolView.translatesAutoresizingMaskIntoConstraints = false
        tileView.addSubview(symbolView)

        chevronView.tintColor = .tertiaryLabel
        chevronView.setContentHuggingPriority(.required, for: .horizontal)
        chevronView.setContentCompressionResistancePriority(.required, for: .horizontal)

        let textStack = UIStackView(arrangedSubviews: [titleLabel, subtitleLabel])
        textStack.axis = .vertical
        textStack.spacing = 2

        let rowStack = UIStackView(arrangedSubviews: [tileView, textStack, chevronView])
        rowStack.axis = .horizontal
        rowStack.alignment = .center
        rowStack.spacing = Layout.stackSpacing + 2
        rowStack.translatesAutoresizingMaskIntoConstraints = false
        contentView.addSubview(rowStack)

        let inset = Self.contentInset
        NSLayoutConstraint.activate([
            tileView.widthAnchor.constraint(equalToConstant: Self.tileSize),
            tileView.heightAnchor.constraint(equalToConstant: Self.tileSize),
            symbolView.centerXAnchor.constraint(equalTo: tileView.centerXAnchor),
            symbolView.centerYAnchor.constraint(equalTo: tileView.centerYAnchor),

            rowStack.topAnchor.constraint(equalTo: contentView.topAnchor, constant: inset),
            rowStack.bottomAnchor.constraint(equalTo: contentView.bottomAnchor, constant: -inset),
            rowStack.leadingAnchor.constraint(equalTo: contentView.leadingAnchor, constant: inset),
            rowStack.trailingAnchor.constraint(
                equalTo: contentView.trailingAnchor,
                constant: -inset
            )
        ])
    }
}
