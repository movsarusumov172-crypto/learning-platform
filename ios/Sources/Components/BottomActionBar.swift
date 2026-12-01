import UIKit

/// Нижняя панель с одной главной кнопкой. Едет вместе с клавиатурой.
final class BottomActionBar: UIVisualEffectView {
    private static let verticalPadding: CGFloat = 12

    let button = UIButton(type: .system)
    private let separator = UIView()

    init() {
        super.init(effect: GlassStyle.bottomBarEffect)
        translatesAutoresizingMaskIntoConstraints = false
        setUpLayout()
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) {
        fatalError("Экран создаётся только в коде")
    }

    func setTitle(_ title: String, symbolName: String? = nil) {
        button.configuration = GlassStyle.prominentButton(title: title, symbolName: symbolName)
    }

    /// Ставит панель под таблицу, а её нижний край привязывает к клавиатуре.
    func install(in view: UIView, below tableView: UITableView) {
        view.addSubview(self)
        NSLayoutConstraint.activate([
            tableView.bottomAnchor.constraint(equalTo: topAnchor),
            leadingAnchor.constraint(equalTo: view.leadingAnchor),
            trailingAnchor.constraint(equalTo: view.trailingAnchor),
            bottomAnchor.constraint(equalTo: view.keyboardLayoutGuide.topAnchor)
        ])
    }

    private func setUpLayout() {
        button.translatesAutoresizingMaskIntoConstraints = false
        contentView.addSubview(button)

        // Линия нужна только там, где панель — полоса блюра. На iOS 26 панели нет, есть кнопка.
        separator.backgroundColor = .separator
        separator.isHidden = !(effect != nil)
        separator.translatesAutoresizingMaskIntoConstraints = false
        contentView.addSubview(separator)

        NSLayoutConstraint.activate([
            separator.topAnchor.constraint(equalTo: contentView.topAnchor),
            separator.leadingAnchor.constraint(equalTo: contentView.leadingAnchor),
            separator.trailingAnchor.constraint(equalTo: contentView.trailingAnchor),
            separator.heightAnchor.constraint(equalToConstant: 1 / UIScreen.main.scale),

            button.topAnchor.constraint(
                equalTo: contentView.topAnchor,
                constant: Self.verticalPadding
            ),
            button.bottomAnchor.constraint(
                equalTo: contentView.bottomAnchor,
                constant: -Self.verticalPadding
            ),
            button.leadingAnchor.constraint(
                equalTo: contentView.leadingAnchor,
                constant: Layout.screenMargin
            ),
            button.trailingAnchor.constraint(
                equalTo: contentView.trailingAnchor,
                constant: -Layout.screenMargin
            )
        ])
    }
}
