import UIKit

/// Фрагмент кода. Только показывается как текст, никогда не выполняется.
/// Долгое нажатие открывает контекстное меню (`UIContextMenuInteraction`) с копированием.
final class CodeBlockCell: BlockCardCell, UIContextMenuInteractionDelegate {
    static let reuseIdentifier = "CodeBlockCell"

    private static let snippetInset: CGFloat = 12

    private let languageLabel = UILabel.make(.caption1, weight: .semibold, color: .secondaryLabel)
    private let codeLabel = UILabel.make(.callout)
    private let snippetView = UIView()
    private var code = ""

    override init(style: UITableViewCell.CellStyle, reuseIdentifier: String?) {
        super.init(style: style, reuseIdentifier: reuseIdentifier)
        setUpLayout()
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) {
        fatalError("Экран создаётся только в коде")
    }

    func configure(_ content: CodeContent) {
        code = content.code
        languageLabel.text = content.language.uppercased()
        codeLabel.text = content.code
        codeLabel.accessibilityLabel = "Код на языке \(content.language): \(content.code)"
    }

    // MARK: - UIContextMenuInteractionDelegate

    func contextMenuInteraction(
        _ interaction: UIContextMenuInteraction,
        configurationForMenuAtLocation location: CGPoint
    ) -> UIContextMenuConfiguration? {
        UIContextMenuConfiguration(identifier: nil, previewProvider: nil) { [weak self] _ in
            let copyAction = UIAction(
                title: "Скопировать код",
                image: .symbol("doc.on.doc")
            ) { _ in
                UIPasteboard.general.string = self?.code
            }
            return UIMenu(children: [copyAction])
        }
    }

    // MARK: - Сборка

    private func setUpLayout() {
        codeLabel.font = .scaledMonospaced(.callout)
        codeLabel.translatesAutoresizingMaskIntoConstraints = false

        snippetView.backgroundColor = .tertiarySystemFill
        snippetView.layer.cornerRadius = Layout.stackSpacing
        snippetView.layer.cornerCurve = .continuous
        snippetView.addSubview(codeLabel)
        snippetView.addInteraction(UIContextMenuInteraction(delegate: self))

        NSLayoutConstraint.activate([
            codeLabel.topAnchor.constraint(
                equalTo: snippetView.topAnchor,
                constant: Self.snippetInset
            ),
            codeLabel.bottomAnchor.constraint(
                equalTo: snippetView.bottomAnchor,
                constant: -Self.snippetInset
            ),
            codeLabel.leadingAnchor.constraint(
                equalTo: snippetView.leadingAnchor,
                constant: Self.snippetInset
            ),
            codeLabel.trailingAnchor.constraint(
                equalTo: snippetView.trailingAnchor,
                constant: -Self.snippetInset
            )
        ])

        contentStack.addArrangedSubview(languageLabel)
        contentStack.addArrangedSubview(snippetView)
    }
}
