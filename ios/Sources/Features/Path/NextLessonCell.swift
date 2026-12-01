import UIKit

/// Карточка под баннером курса: следующий урок и большая кнопка, чтобы начать его сразу.
/// Когда все уроки пройдены, предлагает собрать новый маршрут.
final class NextLessonCell: UITableViewCell {
    static let reuseIdentifier = "NextLessonCell"

    private static let cardInset: CGFloat = 16
    private static let verticalMargin: CGFloat = 6

    private let cardView = UIView()
    private let captionLabel = UILabel.make(.footnote, weight: .bold, color: Palette.accent)
    private let titleLabel = UILabel.make(.title3, weight: .bold)
    private let actionButton = UIButton(type: .system)
    private var onAction: (() -> Void)?

    override init(style: UITableViewCell.CellStyle, reuseIdentifier: String?) {
        super.init(style: style, reuseIdentifier: reuseIdentifier)
        setUpLayout()
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) {
        fatalError("Экран создаётся только в коде")
    }

    /// `lesson == nil` — открытых уроков не осталось, маршрут пройден.
    func configure(lesson: LessonSummary?, onAction: @escaping () -> Void) {
        self.onAction = onAction
        guard let lesson else {
            captionLabel.text = L("МАРШРУТ ПРОЙДЕН")
            titleLabel.text = L("Все уроки пройдены")
            actionButton.configuration = GlassStyle.prominentButton(
                title: L("Новый маршрут"),
                symbolName: SymbolName.add
            )
            return
        }

        captionLabel.text = L("СЛЕДУЮЩИЙ УРОК")
        titleLabel.text = lesson.title
        let title = lesson.status == .inProgress ? L("Продолжить урок") : L("Начать урок")
        actionButton.configuration = GlassStyle.prominentButton(
            title: title,
            symbolName: SymbolName.nodeStart
        )
    }

    private func setUpLayout() {
        selectionStyle = .none
        backgroundColor = .clear

        cardView.backgroundColor = .secondarySystemBackground
        cardView.layer.cornerRadius = Layout.cardCornerRadius
        cardView.layer.cornerCurve = .continuous
        cardView.translatesAutoresizingMaskIntoConstraints = false
        contentView.addSubview(cardView)

        actionButton.addAction(
            UIAction { [weak self] _ in self?.onAction?() },
            for: .primaryActionTriggered
        )

        let stack = UIStackView(arrangedSubviews: [captionLabel, titleLabel, actionButton])
        stack.axis = .vertical
        stack.spacing = 6
        stack.setCustomSpacing(Layout.stackSpacing + 2, after: titleLabel)
        stack.translatesAutoresizingMaskIntoConstraints = false
        cardView.addSubview(stack)

        let inset = Self.cardInset
        NSLayoutConstraint.activate([
            cardView.topAnchor.constraint(
                equalTo: contentView.topAnchor,
                constant: Self.verticalMargin
            ),
            cardView.bottomAnchor.constraint(
                equalTo: contentView.bottomAnchor,
                constant: -Self.verticalMargin
            ),
            cardView.leadingAnchor.constraint(
                equalTo: contentView.leadingAnchor,
                constant: Layout.screenMargin
            ),
            cardView.trailingAnchor.constraint(
                equalTo: contentView.trailingAnchor,
                constant: -Layout.screenMargin
            ),

            stack.topAnchor.constraint(equalTo: cardView.topAnchor, constant: inset),
            stack.bottomAnchor.constraint(equalTo: cardView.bottomAnchor, constant: -inset),
            stack.leadingAnchor.constraint(equalTo: cardView.leadingAnchor, constant: inset),
            stack.trailingAnchor.constraint(equalTo: cardView.trailingAnchor, constant: -inset)
        ])
    }
}
