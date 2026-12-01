import UIKit

/// Статистика курса с сервера: верные ответы, ошибки, точность и уроки, которые стоит
/// повторить. Пока ответов нет, вместо нулей — подсказка, когда появятся данные.
final class PathStatisticsCell: UITableViewCell {
    static let reuseIdentifier = "PathStatisticsCell"

    private static let cardInset: CGFloat = 16
    private static let verticalMargin: CGFloat = 6

    private let cardView = UIView()
    private let titleLabel = UILabel.make(.headline)
    private let correctTile = StatisticTileView()
    private let incorrectTile = StatisticTileView()
    private let accuracyTile = StatisticTileView()
    private let noteLabel = UILabel.make(.footnote, color: .secondaryLabel)

    override init(style: UITableViewCell.CellStyle, reuseIdentifier: String?) {
        super.init(style: style, reuseIdentifier: reuseIdentifier)
        setUpLayout()
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) {
        fatalError("Экран создаётся только в коде")
    }

    func configure(statistics: PathStatistics) {
        correctTile.configure(value: "\(statistics.correctAnswers)", caption: L("Верных ответов"))
        incorrectTile.configure(value: "\(statistics.incorrectAnswers)", caption: L("Ошибок"))
        let accuracy = statistics.successPercent.map { "\(Int($0.rounded()))%" } ?? "—"
        accuracyTile.configure(value: accuracy, caption: L("Точность"))

        if !statistics.hasAnswers {
            noteLabel.text = L("Цифры появятся после первой проверки ответов.")
        } else if statistics.weakTopics.isEmpty {
            noteLabel.text = L("Ошибок пока нет — так держать.")
        } else {
            let titles = statistics.weakTopics.map(\.title).joined(separator: ", ")
            noteLabel.text = L("Стоит повторить: %@", titles)
        }
    }

    private func setUpLayout() {
        selectionStyle = .none
        backgroundColor = .clear

        cardView.backgroundColor = .secondarySystemBackground
        cardView.layer.cornerRadius = Layout.cardCornerRadius
        cardView.layer.cornerCurve = .continuous
        cardView.translatesAutoresizingMaskIntoConstraints = false
        contentView.addSubview(cardView)

        titleLabel.text = L("Статистика")
        titleLabel.accessibilityTraits.insert(.header)

        let tilesStack = UIStackView(arrangedSubviews: [correctTile, incorrectTile, accuracyTile])
        tilesStack.axis = .horizontal
        tilesStack.distribution = .fillEqually
        tilesStack.spacing = 8

        let stack = UIStackView(arrangedSubviews: [titleLabel, tilesStack, noteLabel])
        stack.axis = .vertical
        stack.spacing = Layout.stackSpacing - 2
        stack.translatesAutoresizingMaskIntoConstraints = false
        cardView.addSubview(stack)

        let inset = Self.cardInset
        NSLayoutConstraint.activate([
            cardView.topAnchor.constraint(
                equalTo: contentView.topAnchor,
                constant: Self.verticalMargin
            ),
            cardView.bottomAnchor.constraint(
                equalTo: contentView.bottomAnchor,
                constant: -Self.verticalMargin
            ),
            cardView.leadingAnchor.constraint(
                equalTo: contentView.leadingAnchor,
                constant: Layout.screenMargin
            ),
            cardView.trailingAnchor.constraint(
                equalTo: contentView.trailingAnchor,
                constant: -Layout.screenMargin
            ),

            stack.topAnchor.constraint(equalTo: cardView.topAnchor, constant: inset),
            stack.bottomAnchor.constraint(equalTo: cardView.bottomAnchor, constant: -inset),
            stack.leadingAnchor.constraint(equalTo: cardView.leadingAnchor, constant: inset),
            stack.trailingAnchor.constraint(equalTo: cardView.trailingAnchor, constant: -inset)
        ])
    }
}

/// Одна плитка статистики: крупное число и подпись под ним.
final class StatisticTileView: UIView {
    private static let padding: CGFloat = 12
    private static let cornerRadius: CGFloat = 14

    private let valueLabel = UILabel.make(.title2, weight: .bold, color: Palette.accent)
    private let captionLabel = UILabel.make(.caption1, color: .secondaryLabel)

    override init(frame: CGRect) {
        super.init(frame: frame)
        setUpLayout()
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) {
        fatalError("Экран создаётся только в коде")
    }

    func configure(value: String, caption: String) {
        valueLabel.text = value
        captionLabel.text = caption
        accessibilityLabel = "\(caption): \(value)"
    }

    private func setUpLayout() {
        isAccessibilityElement = true
        backgroundColor = Palette.accentTile
        layer.cornerRadius = Self.cornerRadius
        layer.cornerCurve = .continuous

        valueLabel.adjustsFontSizeToFitWidth = true
        valueLabel.minimumScaleFactor = 0.6
        valueLabel.numberOfLines = 1

        let stack = UIStackView(arrangedSubviews: [valueLabel, captionLabel])
        stack.axis = .vertical
        stack.spacing = 2
        stack.translatesAutoresizingMaskIntoConstraints = false
        addSubview(stack)

        let padding = Self.padding
        NSLayoutConstraint.activate([
            stack.topAnchor.constraint(equalTo: topAnchor, constant: padding),
            stack.bottomAnchor.constraint(equalTo: bottomAnchor, constant: -padding),
            stack.leadingAnchor.constraint(equalTo: leadingAnchor, constant: padding),
            stack.trailingAnchor.constraint(equalTo: trailingAnchor, constant: -padding)
        ])
    }
}
