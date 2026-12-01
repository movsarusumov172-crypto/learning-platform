import UIKit

/// Строка урока на карте, как `.learning-lesson-row` на сайте: плитка со статусом, название
/// и подпись. Пройденный урок зелёный, закрытый приглушён.
final class LessonRowCell: UITableViewCell {
    static let reuseIdentifier = "LessonRowCell"

    private static let symbolPointSize: CGFloat = 20
    private static let tileCornerRadius: CGFloat = 10

    private let tileView = UIView()
    private let symbolView = UIImageView()
    private let titleLabel = UILabel.make(.headline)
    private let subtitleLabel = UILabel.make(.footnote, color: .secondaryLabel)

    override init(style: UITableViewCell.CellStyle, reuseIdentifier: String?) {
        super.init(style: style, reuseIdentifier: reuseIdentifier)
        setUpLayout()
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) {
        fatalError("Экран создаётся только в коде")
    }

    func configure(lesson: LessonSummary) {
        titleLabel.text = lesson.title
        subtitleLabel.text = lesson.status.title
        titleLabel.textColor = lesson.status == .locked ? .secondaryLabel : .label

        symbolView.image = .symbol(lesson.status.symbolName, pointSize: Self.symbolPointSize)
        symbolView.tintColor = lesson.status.symbolColor
        tileView.backgroundColor = lesson.status.tileColor

        // Открыть можно только доступный урок: пройденный Backend повторно не отдаёт (409).
        let isOpenable = lesson.status == .available || lesson.status == .inProgress
        accessoryType = isOpenable ? .disclosureIndicator : .none
        selectionStyle = isOpenable ? .default : .none

        accessibilityLabel = "\(lesson.title). \(lesson.status.title)"
    }

    private func setUpLayout() {
        tileView.layer.cornerRadius = Self.tileCornerRadius
        tileView.layer.cornerCurve = .continuous
        tileView.translatesAutoresizingMaskIntoConstraints = false

        symbolView.contentMode = .center
        symbolView.translatesAutoresizingMaskIntoConstraints = false
        symbolView.isAccessibilityElement = false
        tileView.addSubview(symbolView)

        let textStack = UIStackView(arrangedSubviews: [titleLabel, subtitleLabel])
        textStack.axis = .vertical
        textStack.spacing = 2

        let rowStack = UIStackView(arrangedSubviews: [tileView, textStack])
        rowStack.axis = .horizontal
        rowStack.alignment = .center
        rowStack.spacing = Layout.stackSpacing
        rowStack.translatesAutoresizingMaskIntoConstraints = false
        contentView.addSubview(rowStack)

        let verticalInset = Layout.stackSpacing - 2
        NSLayoutConstraint.activate([
            tileView.widthAnchor.constraint(equalToConstant: Layout.iconTileSize),
            tileView.heightAnchor.constraint(equalToConstant: Layout.iconTileSize),
            symbolView.centerXAnchor.constraint(equalTo: tileView.centerXAnchor),
            symbolView.centerYAnchor.constraint(equalTo: tileView.centerYAnchor),

            rowStack.topAnchor.constraint(
                equalTo: contentView.topAnchor,
                constant: verticalInset
            ),
            rowStack.bottomAnchor.constraint(
                equalTo: contentView.bottomAnchor,
                constant: -verticalInset
            ),
            rowStack.leadingAnchor.constraint(
                equalTo: contentView.layoutMarginsGuide.leadingAnchor
            ),
            rowStack.trailingAnchor.constraint(
                equalTo: contentView.layoutMarginsGuide.trailingAnchor
            )
        ])
    }
}
