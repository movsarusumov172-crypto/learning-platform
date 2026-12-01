import UIKit

/// Ячейка с одним текстовым полем (`UITextField`).
final class TextFieldCell: UITableViewCell, UITextFieldDelegate {
    static let reuseIdentifier = "TextFieldCell"

    private let textField = UITextField()
    private var onTextChange: ((String) -> Void)?
    private var onCommit: ((String) -> Void)?

    override init(style: UITableViewCell.CellStyle, reuseIdentifier: String?) {
        super.init(style: style, reuseIdentifier: reuseIdentifier)
        setUpLayout()
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) {
        fatalError("Экран создаётся только в коде")
    }

    /// `onTextChange` вызывается на каждый символ, `onCommit` — когда пользователь закончил ввод.
    func configure(
        placeholder: String,
        text: String,
        isAddress: Bool = false,
        onTextChange: ((String) -> Void)? = nil,
        onCommit: ((String) -> Void)? = nil
    ) {
        textField.placeholder = placeholder
        textField.accessibilityLabel = placeholder
        textField.text = text
        textField.keyboardType = isAddress ? .URL : .default
        textField.autocapitalizationType = isAddress ? .none : .sentences
        textField.autocorrectionType = isAddress ? .no : .default
        self.onTextChange = onTextChange
        self.onCommit = onCommit
    }

    func textFieldShouldReturn(_ textField: UITextField) -> Bool {
        textField.resignFirstResponder()
        return true
    }

    private func setUpLayout() {
        selectionStyle = .none

        textField.font = .scaled(.body)
        textField.adjustsFontForContentSizeCategory = true
        textField.clearButtonMode = .whileEditing
        textField.returnKeyType = .done
        textField.autocapitalizationType = .sentences
        textField.delegate = self
        textField.addAction(
            UIAction { [weak self] _ in
                self?.onTextChange?(self?.textField.text ?? "")
            },
            for: .editingChanged
        )
        textField.addAction(
            UIAction { [weak self] _ in
                self?.onCommit?(self?.textField.text ?? "")
            },
            for: .editingDidEnd
        )
        textField.translatesAutoresizingMaskIntoConstraints = false
        contentView.addSubview(textField)

        let margins = contentView.layoutMarginsGuide
        NSLayoutConstraint.activate([
            textField.topAnchor.constraint(equalTo: margins.topAnchor),
            textField.bottomAnchor.constraint(equalTo: margins.bottomAnchor),
            textField.leadingAnchor.constraint(equalTo: margins.leadingAnchor),
            textField.trailingAnchor.constraint(equalTo: margins.trailingAnchor),
            textField.heightAnchor.constraint(
                greaterThanOrEqualToConstant: Layout.minimumTapSize - 16
            )
        ])
    }
}

/// Ячейка с `UISegmentedControl`.
final class SegmentedControlCell: UITableViewCell {
    static let reuseIdentifier = "SegmentedControlCell"

    private let segmentedControl = UISegmentedControl()
    private var onSelectionChange: ((Int) -> Void)?

    override init(style: UITableViewCell.CellStyle, reuseIdentifier: String?) {
        super.init(style: style, reuseIdentifier: reuseIdentifier)
        setUpLayout()
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) {
        fatalError("Экран создаётся только в коде")
    }

    func configure(
        titles: [String],
        selectedIndex: Int,
        accessibilityLabel: String,
        onSelectionChange: @escaping (Int) -> Void
    ) {
        segmentedControl.removeAllSegments()
        for (index, title) in titles.enumerated() {
            segmentedControl.insertSegment(withTitle: title, at: index, animated: false)
        }
        segmentedControl.selectedSegmentIndex = selectedIndex
        segmentedControl.accessibilityLabel = accessibilityLabel
        self.onSelectionChange = onSelectionChange
    }

    private func setUpLayout() {
        selectionStyle = .none

        // Фиолетовая плашка выбранного сегмента: «активные элементы» из дизайн-задачи.
        segmentedControl.selectedSegmentTintColor = Palette.buttonFill
        segmentedControl.setTitleTextAttributes([.foregroundColor: UIColor.white], for: .selected)
        segmentedControl.addAction(
            UIAction { [weak self] _ in
                guard let self else { return }
                self.onSelectionChange?(self.segmentedControl.selectedSegmentIndex)
            },
            for: .valueChanged
        )
        segmentedControl.translatesAutoresizingMaskIntoConstraints = false
        contentView.addSubview(segmentedControl)

        let margins = contentView.layoutMarginsGuide
        NSLayoutConstraint.activate([
            segmentedControl.topAnchor.constraint(equalTo: margins.topAnchor),
            segmentedControl.bottomAnchor.constraint(equalTo: margins.bottomAnchor),
            segmentedControl.leadingAnchor.constraint(equalTo: margins.leadingAnchor),
            segmentedControl.trailingAnchor.constraint(equalTo: margins.trailingAnchor)
        ])
    }
}
