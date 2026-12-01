import UIKit

/// Общая основа ячеек урока: вертикальный стек с системными отступами внутри карточки
/// (карточку рисует сама `insetGrouped`-таблица).
class BlockCardCell: UITableViewCell {
    let contentStack = UIStackView()

    override init(style: UITableViewCell.CellStyle, reuseIdentifier: String?) {
        super.init(style: style, reuseIdentifier: reuseIdentifier)
        selectionStyle = .none

        contentStack.axis = .vertical
        contentStack.alignment = .fill
        contentStack.spacing = Layout.stackSpacing
        contentStack.translatesAutoresizingMaskIntoConstraints = false
        contentView.addSubview(contentStack)

        let verticalInset = Layout.stackSpacing
        NSLayoutConstraint.activate([
            contentStack.topAnchor.constraint(
                equalTo: contentView.topAnchor,
                constant: verticalInset + 4
            ),
            contentStack.bottomAnchor.constraint(
                equalTo: contentView.bottomAnchor,
                constant: -(verticalInset + 4)
            ),
            contentStack.leadingAnchor.constraint(
                equalTo: contentView.layoutMarginsGuide.leadingAnchor
            ),
            contentStack.trailingAnchor.constraint(
                equalTo: contentView.layoutMarginsGuide.trailingAnchor
            )
        ])
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) {
        fatalError("Экран создаётся только в коде")
    }
}
