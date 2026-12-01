import UIKit

/// Кружок с инициалами имени; без имени — силуэт человека.
final class AvatarView: UIView {
    private let initialsLabel = UILabel()
    private let placeholderView = UIImageView(image: .symbol("person.fill"))

    override init(frame: CGRect) {
        super.init(frame: frame)
        setUpLayout()
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) {
        fatalError("Экран создаётся только в коде")
    }

    func configure(name: String, fontSize: CGFloat) {
        let initials = name
            .split(separator: " ")
            .prefix(2)
            .compactMap(\.first)
            .map { String($0).uppercased() }
            .joined()
        initialsLabel.text = initials
        initialsLabel.font = .systemFont(ofSize: fontSize, weight: .bold)
        initialsLabel.isHidden = initials.isEmpty
        placeholderView.isHidden = !initials.isEmpty
        placeholderView.preferredSymbolConfiguration = UIImage.SymbolConfiguration(
            pointSize: fontSize
        )
    }

    override func layoutSubviews() {
        super.layoutSubviews()
        layer.cornerRadius = bounds.height / 2
    }

    private func setUpLayout() {
        isAccessibilityElement = false
        backgroundColor = Palette.buttonFill
        initialsLabel.textColor = .white
        initialsLabel.textAlignment = .center
        placeholderView.tintColor = .white
        placeholderView.contentMode = .center

        for subview in [initialsLabel, placeholderView] {
            subview.translatesAutoresizingMaskIntoConstraints = false
            addSubview(subview)
            NSLayoutConstraint.activate([
                subview.centerXAnchor.constraint(equalTo: centerXAnchor),
                subview.centerYAnchor.constraint(equalTo: centerYAnchor)
            ])
        }
    }
}

/// Верхняя строка настроек: аватар, имя и переход в профиль.
final class ProfileSummaryCell: UITableViewCell {
    static let reuseIdentifier = "ProfileSummaryCell"

    private static let avatarSize: CGFloat = 56
    private static let initialsFontSize: CGFloat = 22
    private static let verticalInset: CGFloat = 8

    private let avatarView = AvatarView()
    private let nameLabel = UILabel.make(.title3, weight: .semibold)
    private let detailLabel = UILabel.make(.subheadline, color: .secondaryLabel)

    override init(style: UITableViewCell.CellStyle, reuseIdentifier: String?) {
        super.init(style: style, reuseIdentifier: reuseIdentifier)
        setUpLayout()
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) {
        fatalError("Экран создаётся только в коде")
    }

    func configure(name: String) {
        avatarView.configure(name: name, fontSize: Self.initialsFontSize)
        nameLabel.text = name.isEmpty ? L("Гость") : name
        detailLabel.text = L("Профиль и статистика")
        accessibilityLabel = [nameLabel.text ?? "", L("Профиль и статистика")]
            .joined(separator: ". ")
    }

    private func setUpLayout() {
        accessoryType = .disclosureIndicator
        isAccessibilityElement = true
        accessibilityTraits = .button

        let textStack = UIStackView(arrangedSubviews: [nameLabel, detailLabel])
        textStack.axis = .vertical
        textStack.spacing = 2

        let rowStack = UIStackView(arrangedSubviews: [avatarView, textStack])
        rowStack.axis = .horizontal
        rowStack.alignment = .center
        rowStack.spacing = Layout.stackSpacing + 2
        rowStack.translatesAutoresizingMaskIntoConstraints = false
        contentView.addSubview(rowStack)

        let margins = contentView.layoutMarginsGuide
        NSLayoutConstraint.activate([
            avatarView.widthAnchor.constraint(equalToConstant: Self.avatarSize),
            avatarView.heightAnchor.constraint(equalToConstant: Self.avatarSize),

            rowStack.topAnchor.constraint(
                equalTo: margins.topAnchor,
                constant: Self.verticalInset
            ),
            rowStack.bottomAnchor.constraint(
                equalTo: margins.bottomAnchor,
                constant: -Self.verticalInset
            ),
            rowStack.leadingAnchor.constraint(equalTo: margins.leadingAnchor),
            rowStack.trailingAnchor.constraint(equalTo: margins.trailingAnchor)
        ])
    }
}
