import UIKit

/// Блок `multiple_choice`: вопрос и варианты-кнопки. Выбор один.
final class ChoiceBlockCell: BlockCardCell {
    static let reuseIdentifier = "ChoiceBlockCell"

    private static let optionCornerRadius: CGFloat = 12

    private let promptLabel = UILabel.make(.headline)
    private let optionsStack = UIStackView()
    private let feedbackView = FeedbackView()
    private var optionButtons: [String: UIButton] = [:]
    private var onSelect: ((String) -> Void)?

    override init(style: UITableViewCell.CellStyle, reuseIdentifier: String?) {
        super.init(style: style, reuseIdentifier: reuseIdentifier)

        optionsStack.axis = .vertical
        optionsStack.spacing = 8

        contentStack.addArrangedSubview(promptLabel)
        contentStack.addArrangedSubview(optionsStack)
        contentStack.addArrangedSubview(feedbackView)
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) {
        fatalError("Экран создаётся только в коде")
    }

    func configure(
        _ content: MultipleChoiceContent,
        selectedOptionID: String?,
        result: BlockResult?,
        onSelect: @escaping (String) -> Void
    ) {
        self.onSelect = onSelect
        promptLabel.text = content.prompt
        feedbackView.show(result)
        rebuildOptions(content.options, selectedOptionID: selectedOptionID)
    }

    private func rebuildOptions(_ options: [ChoiceOption], selectedOptionID: String?) {
        optionsStack.arrangedSubviews.forEach { $0.removeFromSuperview() }
        optionButtons = [:]

        for option in options {
            let button = makeOptionButton(for: option)
            button.isSelected = option.id == selectedOptionID
            optionButtons[option.id] = button
            optionsStack.addArrangedSubview(button)
        }
    }

    private func makeOptionButton(for option: ChoiceOption) -> UIButton {
        var configuration = UIButton.Configuration.plain()
        configuration.title = option.text
        configuration.imagePadding = Layout.stackSpacing
        configuration.contentInsets = NSDirectionalEdgeInsets(
            top: Layout.stackSpacing,
            leading: Layout.stackSpacing,
            bottom: Layout.stackSpacing,
            trailing: Layout.stackSpacing
        )
        configuration.background.cornerRadius = Self.optionCornerRadius
        configuration.titleTextAttributesTransformer = UIConfigurationTextAttributesTransformer {
            incoming in
            var outgoing = incoming
            outgoing.font = .scaled(.body)
            outgoing.foregroundColor = .label
            return outgoing
        }

        let button = UIButton(configuration: configuration)
        button.contentHorizontalAlignment = .leading
        button.configurationUpdateHandler = { button in
            var updated = button.configuration
            let isSelected = button.isSelected
            updated?.image = .symbol(isSelected ? SymbolName.completed : SymbolName.available)
            updated?.imageColorTransformer = UIConfigurationColorTransformer { _ in
                isSelected ? Palette.accent : .secondaryLabel
            }
            updated?.background.backgroundColor =
                isSelected ? Palette.accentTile : .tertiarySystemFill
            button.configuration = updated
        }
        button.addAction(
            UIAction { [weak self] _ in self?.select(optionID: option.id) },
            for: .primaryActionTriggered
        )
        button.accessibilityTraits.insert(.button)
        return button
    }

    private func select(optionID: String) {
        for (id, button) in optionButtons {
            button.isSelected = id == optionID
        }
        feedbackView.show(nil)
        onSelect?(optionID)
    }
}
