import UIKit

final class TheoryBlockCell: BlockCardCell {
    static let reuseIdentifier = "TheoryBlockCell"

    private let bodyLabel = UILabel()
    private var markdown = ""

    override init(style: UITableViewCell.CellStyle, reuseIdentifier: String?) {
        super.init(style: style, reuseIdentifier: reuseIdentifier)
        bodyLabel.numberOfLines = 0
        contentStack.addArrangedSubview(bodyLabel)
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) {
        fatalError("Экран создаётся только в коде")
    }

    func configure(_ content: TheoryContent) {
        markdown = content.body
        renderMarkdown()
    }

    /// Шрифты в атрибутах не пересчитываются сами при смене размера текста в системе.
    override func traitCollectionDidChange(_ previousTraitCollection: UITraitCollection?) {
        super.traitCollectionDidChange(previousTraitCollection)
        if traitCollection.preferredContentSizeCategory
            != previousTraitCollection?.preferredContentSizeCategory {
            renderMarkdown()
        }
    }

    private func renderMarkdown() {
        bodyLabel.attributedText = InlineMarkdown.attributedString(from: markdown, style: .body)
    }
}
