import UIKit

/// Финиш в конце тропы: кубок и цель, ради которой собран маршрут.
final class PathFinishCell: UITableViewCell {
    static let reuseIdentifier = "PathFinishCell"

    private static let badgeSize: CGFloat = 68
    private static let symbolPointSize: CGFloat = 28
    private static let verticalInset: CGFloat = 20

    private let badgeView = UIView()
    private let symbolView = UIImageView()
    private let titleLabel = UILabel.make(.headline)
    private let goalLabel = UILabel.make(.subheadline, color: .secondaryLabel)

    override init(style: UITableViewCell.CellStyle, reuseIdentifier: String?) {
        super.init(style: style, reuseIdentifier: reuseIdentifier)
        setUpLayout()
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) {
        fatalError("Экран создаётся только в коде")
    }

    func configure(goal: String, isReached: Bool) {
        titleLabel.text = isReached ? L("Финиш пройден") : L("Финиш")
        goalLabel.text = L("Цель: %@", goal)
        badgeView.backgroundColor = isReached ? Palette.lime : .tertiarySystemFill
        symbolView.tintColor = isReached ? Palette.night : .secondaryLabel
        accessibilityLabel = [titleLabel.text ?? "", L("Цель: %@", goal)].joined(separator: ". ")
    }

    private func setUpLayout() {
        selectionStyle = .none
        backgroundColor = .clear
        isAccessibilityElement = true

        badgeView.layer.cornerRadius = Self.badgeSize / 2
        badgeView.translatesAutoresizingMaskIntoConstraints = false

        symbolView.image = .symbol("trophy.fill", pointSize: Self.symbolPointSize)
        symbolView.contentMode = .center
        symbolView.translatesAutoresizingMaskIntoConstraints = false
        badgeView.addSubview(symbolView)

        titleLabel.textAlignment = .center
        goalLabel.textAlignment = .center

        let stack = UIStackView(arrangedSubviews: [badgeView, titleLabel, goalLabel])
        stack.axis = .vertical
        stack.alignment = .center
        stack.spacing = 6
        stack.setCustomSpacing(Layout.stackSpacing, after: badgeView)
        stack.translatesAutoresizingMaskIntoConstraints = false
        contentView.addSubview(stack)

        let margins = contentView.layoutMarginsGuide
        NSLayoutConstraint.activate([
            badgeView.widthAnchor.constraint(equalToConstant: Self.badgeSize),
            badgeView.heightAnchor.constraint(equalToConstant: Self.badgeSize),
            symbolView.centerXAnchor.constraint(equalTo: badgeView.centerXAnchor),
            symbolView.centerYAnchor.constraint(equalTo: badgeView.centerYAnchor),

            stack.topAnchor.constraint(
                equalTo: contentView.topAnchor,
                constant: Self.verticalInset
            ),
            stack.bottomAnchor.constraint(
                equalTo: contentView.bottomAnchor,
                constant: -Self.verticalInset
            ),
            stack.leadingAnchor.constraint(equalTo: margins.leadingAnchor),
            stack.trailingAnchor.constraint(equalTo: margins.trailingAnchor)
        ])
    }
}
