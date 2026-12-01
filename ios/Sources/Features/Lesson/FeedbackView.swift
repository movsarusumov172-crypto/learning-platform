import UIKit

/// Результат проверки одного блока: символ, комментарий и (если есть) подсказка.
final class FeedbackView: UIStackView {
    private static let symbolPointSize: CGFloat = 20

    private let iconView = UIImageView()
    private let feedbackLabel = UILabel.make(.subheadline, weight: .semibold)
    private let hintLabel = UILabel.make(.footnote, color: .label)

    override init(frame: CGRect) {
        super.init(frame: frame)
        setUpLayout()
        isHidden = true
    }

    @available(*, unavailable)
    required init(coder: NSCoder) {
        fatalError("Экран создаётся только в коде")
    }

    func show(_ result: BlockResult?) {
        guard let result else {
            isHidden = true
            return
        }

        let symbolName = result.isCorrect ? SymbolName.completed : SymbolName.incorrect
        let tone = result.isCorrect ? UIColor.systemGreen : UIColor.systemOrange
        iconView.image = .symbol(symbolName, pointSize: Self.symbolPointSize)
        iconView.tintColor = tone
        // Тёплая плашка для ошибки и зелёная для верного ответа, как `.lesson-feedback` на сайте.
        backgroundColor = tone.withAlphaComponent(0.14)
        feedbackLabel.text = result.feedback
        hintLabel.text = result.hint.map { L("Подсказка: %@", $0) }
        hintLabel.isHidden = result.hint == nil
        isHidden = false
    }

    private func setUpLayout() {
        axis = .horizontal
        alignment = .top
        spacing = Layout.stackSpacing
        isLayoutMarginsRelativeArrangement = true
        layoutMargins = UIEdgeInsets(top: 12, left: 12, bottom: 12, right: 12)
        layer.cornerRadius = Layout.stackSpacing
        layer.cornerCurve = .continuous

        iconView.setContentHuggingPriority(.required, for: .horizontal)
        iconView.isAccessibilityElement = false

        let textStack = UIStackView(arrangedSubviews: [feedbackLabel, hintLabel])
        textStack.axis = .vertical
        textStack.spacing = 2

        addArrangedSubview(iconView)
        addArrangedSubview(textStack)
    }
}
