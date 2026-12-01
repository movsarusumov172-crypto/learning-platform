import UIKit

/// Фрагмент кода на тёмной плашке, как `.code-block` на сайте. Только показывается как текст,
/// никогда не выполняется. Долгое нажатие открывает контекстное меню
/// (`UIContextMenuInteraction`) с копированием.
final class CodeBlockCell: BlockCardCell, UIContextMenuInteractionDelegate {
    static let reuseIdentifier = "CodeBlockCell"

    private static let snippetInset: CGFloat = 14

    private let languageLabel = UILabel.make(
        .caption1,
        weight: .semibold,
        color: Palette.codeCaption
    )
    private let codeLabel = UILabel.make(.callout, color: Palette.codeText)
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
        codeLabel.accessibilityLabel = L("Код на языке %@: %@", content.language, content.code)
    }

    // MARK: - UIContextMenuInteractionDelegate

    func contextMenuInteraction(
        _ interaction: UIContextMenuInteraction,
        configurationForMenuAtLocation location: CGPoint
    ) -> UIContextMenuConfiguration? {
        UIContextMenuConfiguration(identifier: nil, previewProvider: nil) { [weak self] _ in
            let copyAction = UIAction(
                title: L("Скопировать код"),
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

        snippetView.backgroundColor = Palette.codeSurface
        snippetView.layer.cornerRadius = Layout.stackSpacing
        snippetView.layer.cornerCurve = .continuous
        snippetView.addInteraction(UIContextMenuInteraction(delegate: self))

        let snippetStack = UIStackView(arrangedSubviews: [languageLabel, codeLabel])
        snippetStack.axis = .vertical
        snippetStack.spacing = 6
        snippetStack.translatesAutoresizingMaskIntoConstraints = false
        snippetView.addSubview(snippetStack)

        let inset = Self.snippetInset
        NSLayoutConstraint.activate([
            snippetStack.topAnchor.constraint(equalTo: snippetView.topAnchor, constant: inset),
            snippetStack.bottomAnchor.constraint(
                equalTo: snippetView.bottomAnchor,
                constant: -inset
            ),
            snippetStack.leadingAnchor.constraint(
                equalTo: snippetView.leadingAnchor,
                constant: inset
            ),
            snippetStack.trailingAnchor.constraint(
                equalTo: snippetView.trailingAnchor,
                constant: -inset
            )
        ])

        contentStack.addArrangedSubview(snippetView)
    }
}
