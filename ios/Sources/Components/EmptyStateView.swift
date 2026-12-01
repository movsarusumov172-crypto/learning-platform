import UIKit

/// Заглушка для пустого экрана и ошибки загрузки: символ, заголовок, пояснение, кнопка.
final class EmptyStateView: UIView {
    private static let symbolPointSize: CGFloat = 52
    private static let maximumContentWidth: CGFloat = 340

    private let imageView = UIImageView()
    private let titleLabel = UILabel.make(.title2, weight: .semibold)
    private let messageLabel = UILabel.make(.body, color: .secondaryLabel)
    private let actionButton = UIButton(type: .system)
    private var onAction: (() -> Void)?

    override init(frame: CGRect) {
        super.init(frame: frame)
        setUpLayout()
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) {
        fatalError("Экран создаётся только в коде")
    }

    func show(
        symbolName: String,
        title: String,
        message: String,
        actionTitle: String? = nil,
        action: (() -> Void)? = nil
    ) {
        imageView.image = .symbol(symbolName, pointSize: Self.symbolPointSize)
        titleLabel.text = title
        messageLabel.text = message
        onAction = action

        let hasAction = actionTitle != nil && action != nil
        actionButton.isHidden = !hasAction
        if let actionTitle {
            actionButton.configuration = GlassStyle.prominentButton(title: actionTitle)
        }
    }

    private func setUpLayout() {
        imageView.tintColor = Palette.accent
        imageView.contentMode = .scaleAspectFit
        imageView.setContentHuggingPriority(.required, for: .vertical)
        imageView.isAccessibilityElement = false

        titleLabel.textAlignment = .center
        messageLabel.textAlignment = .center

        actionButton.addAction(
            UIAction { [weak self] _ in self?.onAction?() },
            for: .primaryActionTriggered
        )

        let stack = UIStackView(
            arrangedSubviews: [imageView, titleLabel, messageLabel, actionButton]
        )
        stack.axis = .vertical
        stack.alignment = .center
        stack.spacing = Layout.stackSpacing
        stack.setCustomSpacing(Layout.screenMargin, after: messageLabel)
        stack.translatesAutoresizingMaskIntoConstraints = false
        addSubview(stack)

        let preferredWidth = stack.widthAnchor.constraint(
            equalToConstant: Self.maximumContentWidth
        )
        preferredWidth.priority = .defaultHigh
        NSLayoutConstraint.activate([
            stack.centerYAnchor.constraint(equalTo: safeAreaLayoutGuide.centerYAnchor),
            stack.centerXAnchor.constraint(equalTo: centerXAnchor),
            stack.leadingAnchor.constraint(
                greaterThanOrEqualTo: layoutMarginsGuide.leadingAnchor,
                constant: Layout.screenMargin
            ),
            stack.trailingAnchor.constraint(
                lessThanOrEqualTo: layoutMarginsGuide.trailingAnchor,
                constant: -Layout.screenMargin
            ),
            preferredWidth
        ])
    }
}
