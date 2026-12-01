import UIKit

/// Результат проверки одного блока: символ, комментарий и (если есть) подсказка.
final class FeedbackView: UIStackView {
    private static let symbolPointSize: CGFloat = 20

    private let iconView = UIImageView()
    private let feedbackLabel = UILabel.make(.subheadline, weight: .semibold)
    private let hintLabel = UILabel.make(.footnote, color: .secondaryLabel)

    override init(frame: CGRect) {
        super.init(frame: frame)
        setUpLayout()
        isHidden = true
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) {
        fatalError("Экран создаётся только в коде")
    }

    func show(_ result: BlockResult?) {
        guard let result else {
            isHidden = true
            return
        }

        let symbolName = result.isCorrect ? SymbolName.completed : SymbolName.incorrect
        iconView.image = .symbol(symbolName, pointSize: Self.symbolPointSize)
        iconView.tintColor = result.isCorrect ? .systemGreen : .systemRed
        feedbackLabel.text = result.feedback
        hintLabel.text = result.hint
        hintLabel.isHidden = result.hint == nil
        isHidden = false
    }

    private func setUpLayout() {
        axis = .horizontal
        alignment = .top
        spacing = Layout.stackSpacing

        iconView.setContentHuggingPriority(.required, for: .horizontal)
        iconView.isAccessibilityElement = false

        let textStack = UIStackView(arrangedSubviews: [feedbackLabel, hintLabel])
        textStack.axis = .vertical
        textStack.spacing = 2

        addArrangedSubview(iconView)
        addArrangedSubview(textStack)
    }
}
