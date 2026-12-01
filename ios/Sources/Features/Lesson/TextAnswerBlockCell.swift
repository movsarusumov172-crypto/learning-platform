import UIKit

/// Как выглядит поле ответа: однострочное, многострочное или для кода.
enum TextAnswerStyle {
    case singleLine
    case multiline
    case code
}

struct TextAnswerConfiguration {
    let prompt: String
    let instructions: String?
    let languageName: String?
    let placeholder: String
    let style: TextAnswerStyle
}

/// Блоки `text_input` и `practice`. Однострочный ответ — `UITextField`, остальные — `UITextView`.
final class TextAnswerBlockCell: BlockCardCell, UITextFieldDelegate, UITextViewDelegate {
    static let reuseIdentifier = "TextAnswerBlockCell"

    private static let fieldInset: CGFloat = 12
    private static let multilineMinimumHeight: CGFloat = 112

    private let promptLabel = UILabel.make(.headline)
    private let instructionsLabel = UILabel.make(.subheadline, color: .secondaryLabel)
    private let languageLabel = UILabel.make(.caption1, weight: .semibold, color: .secondaryLabel)
    private let fieldContainer = UIView()
    private let textField = UITextField()
    private let textView = UITextView()
    private let placeholderLabel = UILabel.make(.body, color: .placeholderText)
    private let feedbackView = FeedbackView()

    /// Минимальная высота нужна только многострочному полю; у однострочного она раздула бы ячейку.
    private lazy var textViewMinimumHeight = textView.heightAnchor.constraint(
        greaterThanOrEqualToConstant: Self.multilineMinimumHeight - Self.fieldInset * 2
    )

    private var onTextChange: ((String) -> Void)?
    /// Вызывается, когда `UITextView` изменил высоту и таблице нужно пересчитать строки.
    private var onContentSizeChange: ((UITextView) -> Void)?

    override init(style: UITableViewCell.CellStyle, reuseIdentifier: String?) {
        super.init(style: style, reuseIdentifier: reuseIdentifier)
        setUpLayout()
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) {
        fatalError("Экран создаётся только в коде")
    }

    func configure(
        _ configuration: TextAnswerConfiguration,
        text: String,
        result: BlockResult?,
        onTextChange: @escaping (String) -> Void,
        onContentSizeChange: @escaping (UITextView) -> Void
    ) {
        self.onTextChange = onTextChange
        self.onContentSizeChange = onContentSizeChange

        promptLabel.text = configuration.prompt
        instructionsLabel.text = configuration.instructions
        instructionsLabel.isHidden = configuration.instructions == nil
        languageLabel.text = configuration.languageName?.uppercased()
        languageLabel.isHidden = configuration.languageName == nil
        feedbackView.show(result)

        let isSingleLine = configuration.style == .singleLine
        textField.isHidden = !isSingleLine
        textView.isHidden = isSingleLine
        textViewMinimumHeight.isActive = !isSingleLine
        placeholderLabel.isHidden = isSingleLine || !text.isEmpty
        placeholderLabel.text = configuration.placeholder

        if isSingleLine {
            textField.placeholder = configuration.placeholder
            textField.accessibilityLabel = configuration.prompt
            setTextIfChanged(text, in: textField)
        } else {
            applyTextViewStyle(configuration.style)
            textView.accessibilityLabel = configuration.prompt
            if textView.text != text {
                textView.text = text
            }
        }
    }

    // MARK: - UITextFieldDelegate

    func textFieldShouldReturn(_ textField: UITextField) -> Bool {
        textField.resignFirstResponder()
        return true
    }

    // MARK: - UITextViewDelegate

    func textViewDidChange(_ textView: UITextView) {
        placeholderLabel.isHidden = !textView.text.isEmpty
        feedbackView.show(nil)
        onTextChange?(textView.text)
        onContentSizeChange?(textView)
    }

    // MARK: - Сборка

    private func setTextIfChanged(_ text: String, in field: UITextField) {
        if field.text != text {
            field.text = text
        }
    }

    /// Для кода отключаем автозамену: «умные» кавычки и тире ломают исходный текст.
    private func applyTextViewStyle(_ style: TextAnswerStyle) {
        let isCode = style == .code
        textView.font = isCode ? .scaledMonospaced(.body) : .scaled(.body)
        placeholderLabel.font = textView.font
        textView.autocorrectionType = isCode ? .no : .default
        textView.autocapitalizationType = isCode ? .none : .sentences
        textView.smartQuotesType = isCode ? .no : .default
        textView.smartDashesType = isCode ? .no : .default
    }

    private func setUpLayout() {
        textField.font = .scaled(.body)
        textField.adjustsFontForContentSizeCategory = true
        textField.clearButtonMode = .whileEditing
        textField.returnKeyType = .done
        textField.delegate = self
        textField.addAction(
            UIAction { [weak self] _ in
                guard let self else { return }
                self.feedbackView.show(nil)
                self.onTextChange?(self.textField.text ?? "")
            },
            for: .editingChanged
        )

        textView.adjustsFontForContentSizeCategory = true
        textView.isScrollEnabled = false
        textView.backgroundColor = .clear
        textView.textContainerInset = .zero
        textView.textContainer.lineFragmentPadding = 0
        textView.delegate = self

        fieldContainer.backgroundColor = .tertiarySystemFill
        fieldContainer.layer.cornerRadius = Layout.stackSpacing
        fieldContainer.layer.cornerCurve = .continuous

        for subview in [textField, textView, placeholderLabel] {
            subview.translatesAutoresizingMaskIntoConstraints = false
            fieldContainer.addSubview(subview)
        }
        placeholderLabel.isUserInteractionEnabled = false
        placeholderLabel.isAccessibilityElement = false

        let inset = Self.fieldInset
        let insetGuide = UILayoutGuide()
        fieldContainer.addLayoutGuide(insetGuide)
        NSLayoutConstraint.activate([
            insetGuide.topAnchor.constraint(equalTo: fieldContainer.topAnchor, constant: inset),
            insetGuide.bottomAnchor.constraint(
                equalTo: fieldContainer.bottomAnchor,
                constant: -inset
            ),
            insetGuide.leadingAnchor.constraint(
                equalTo: fieldContainer.leadingAnchor,
                constant: inset
            ),
            insetGuide.trailingAnchor.constraint(
                equalTo: fieldContainer.trailingAnchor,
                constant: -inset
            ),

            textField.topAnchor.constraint(equalTo: insetGuide.topAnchor),
            textField.bottomAnchor.constraint(equalTo: insetGuide.bottomAnchor),
            textField.leadingAnchor.constraint(equalTo: insetGuide.leadingAnchor),
            textField.trailingAnchor.constraint(equalTo: insetGuide.trailingAnchor),

            textView.topAnchor.constraint(equalTo: insetGuide.topAnchor),
            textView.bottomAnchor.constraint(equalTo: insetGuide.bottomAnchor),
            textView.leadingAnchor.constraint(equalTo: insetGuide.leadingAnchor),
            textView.trailingAnchor.constraint(equalTo: insetGuide.trailingAnchor),

            placeholderLabel.topAnchor.constraint(equalTo: textView.topAnchor),
            placeholderLabel.leadingAnchor.constraint(equalTo: textView.leadingAnchor),
            placeholderLabel.trailingAnchor.constraint(equalTo: textView.trailingAnchor)
        ])

        contentStack.addArrangedSubview(promptLabel)
        contentStack.addArrangedSubview(instructionsLabel)
        contentStack.addArrangedSubview(languageLabel)
        contentStack.setCustomSpacing(4, after: languageLabel)
        contentStack.addArrangedSubview(fieldContainer)
        contentStack.addArrangedSubview(feedbackView)
    }
}
