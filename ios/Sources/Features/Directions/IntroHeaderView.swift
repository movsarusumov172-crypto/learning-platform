import UIKit

/// Вступление над сеткой тем на главном экране.
final class IntroHeaderView: UICollectionReusableView {
    private let titleLabel = UILabel.make(.title2, weight: .bold)
    private let subtitleLabel = UILabel.make(.subheadline, color: .secondaryLabel)

    override init(frame: CGRect) {
        super.init(frame: frame)
        setUpLayout()
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) {
        fatalError("Экран создаётся только в коде")
    }

    func configure(title: String, subtitle: String) {
        titleLabel.text = title
        subtitleLabel.text = subtitle
    }

    private func setUpLayout() {
        titleLabel.accessibilityTraits.insert(.header)

        let stack = UIStackView(arrangedSubviews: [titleLabel, subtitleLabel])
        stack.axis = .vertical
        stack.spacing = 4
        stack.translatesAutoresizingMaskIntoConstraints = false
        addSubview(stack)

        NSLayoutConstraint.activate([
            stack.topAnchor.constraint(equalTo: topAnchor, constant: Layout.stackSpacing),
            stack.bottomAnchor.constraint(equalTo: bottomAnchor, constant: -Layout.stackSpacing),
            stack.leadingAnchor.constraint(equalTo: leadingAnchor),
            stack.trailingAnchor.constraint(equalTo: trailingAnchor)
        ])
    }
}
