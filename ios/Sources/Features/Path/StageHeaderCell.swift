import UIKit

/// Название этапа над узлами уроков: мягкая капсула по центру тропы.
final class StageHeaderCell: UITableViewCell {
    static let reuseIdentifier = "StageHeaderCell"

    private static let verticalInset: CGFloat = 16
    private static let capsuleVerticalPadding: CGFloat = 8
    private static let capsuleHorizontalPadding: CGFloat = 16

    private let capsuleView = UIView()
    private let titleLabel = UILabel.make(.subheadline, weight: .semibold, color: Palette.accent)

    override init(style: UITableViewCell.CellStyle, reuseIdentifier: String?) {
        super.init(style: style, reuseIdentifier: reuseIdentifier)
        setUpLayout()
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) {
        fatalError("Экран создаётся только в коде")
    }

    func configure(title: String) {
        titleLabel.text = title
        accessibilityLabel = L("Этап: %@", title)
    }

    override func layoutSubviews() {
        super.layoutSubviews()
        capsuleView.layer.cornerRadius = capsuleView.bounds.height / 2
    }

    private func setUpLayout() {
        selectionStyle = .none
        backgroundColor = .clear
        isAccessibilityElement = true
        accessibilityTraits = .header

        capsuleView.backgroundColor = Palette.accentTile
        capsuleView.translatesAutoresizingMaskIntoConstraints = false
        contentView.addSubview(capsuleView)

        titleLabel.textAlignment = .center
        titleLabel.translatesAutoresizingMaskIntoConstraints = false
        capsuleView.addSubview(titleLabel)

        let margins = contentView.layoutMarginsGuide
        NSLayoutConstraint.activate([
            capsuleView.topAnchor.constraint(
                equalTo: contentView.topAnchor,
                constant: Self.verticalInset
            ),
            capsuleView.bottomAnchor.constraint(
                equalTo: contentView.bottomAnchor,
                constant: -Self.verticalInset
            ),
            capsuleView.centerXAnchor.constraint(equalTo: contentView.centerXAnchor),
            capsuleView.leadingAnchor.constraint(greaterThanOrEqualTo: margins.leadingAnchor),
            capsuleView.trailingAnchor.constraint(lessThanOrEqualTo: margins.trailingAnchor),

            titleLabel.topAnchor.constraint(
                equalTo: capsuleView.topAnchor,
                constant: Self.capsuleVerticalPadding
            ),
            titleLabel.bottomAnchor.constraint(
                equalTo: capsuleView.bottomAnchor,
                constant: -Self.capsuleVerticalPadding
            ),
            titleLabel.leadingAnchor.constraint(
                equalTo: capsuleView.leadingAnchor,
                constant: Self.capsuleHorizontalPadding
            ),
            titleLabel.trailingAnchor.constraint(
                equalTo: capsuleView.trailingAnchor,
                constant: -Self.capsuleHorizontalPadding
            )
        ])
    }
}
