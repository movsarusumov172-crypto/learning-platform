import UIKit

/// Баннер курса, как `.learning-banner` на сайте: тёмная «ночная» карточка, салатовая подпись
/// и полоса прогресса.
final class PathSummaryCell: UITableViewCell {
    static let reuseIdentifier = "PathSummaryCell"

    private static let cardInset: CGFloat = 20
    private static let progressHeight: CGFloat = 8
    private static let bannerText = UIColor(hex: 0xE7E9FC)
    private static let bannerCaption = UIColor(hex: 0xC2C8E8)

    private let topicLabel = UILabel.make(.footnote, weight: .bold, color: Palette.lime)
    private let titleLabel = UILabel.make(.title1, weight: .heavy, color: .white)
    private let goalLabel = UILabel.make(.subheadline, color: PathSummaryCell.bannerText)
    private let progressView = UIProgressView(progressViewStyle: .default)
    private let progressLabel = UILabel.make(.footnote, color: PathSummaryCell.bannerText)
    private let noticeLabel = UILabel.make(.footnote, color: PathSummaryCell.bannerCaption)
    private let activityIndicator = UIActivityIndicatorView(style: .medium)

    override init(style: UITableViewCell.CellStyle, reuseIdentifier: String?) {
        super.init(style: style, reuseIdentifier: reuseIdentifier)
        setUpLayout()
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) {
        fatalError("Экран создаётся только в коде")
    }

    func configure(path: LearningPath, isDemo: Bool) {
        topicLabel.text = path.topic.uppercased()
        titleLabel.text = path.title
        goalLabel.text = "Цель: \(path.learningGoal)"

        let total = path.totalLessonCount
        let completed = path.completedLessonCount
        let isGenerating = path.status == .generating

        progressView.isHidden = isGenerating || total == 0
        progressLabel.isHidden = progressView.isHidden
        progressView.setProgress(
            total == 0 ? 0 : Float(completed) / Float(total),
            animated: !UIAccessibility.isReduceMotionEnabled
        )
        progressLabel.text = "Пройдено уроков: \(completed) из \(total)"

        if isGenerating {
            activityIndicator.startAnimating()
        } else {
            activityIndicator.stopAnimating()
        }

        noticeLabel.text = Self.noticeText(for: path.status, isDemo: isDemo)
        noticeLabel.isHidden = noticeLabel.text == nil
    }

    private func setUpLayout() {
        selectionStyle = .none
        // Своя «ночная» подложка: у системной insetGrouped-ячейки она белая.
        backgroundColor = Palette.night
        progressView.progressTintColor = Palette.lime
        progressView.trackTintColor = UIColor.white.withAlphaComponent(0.2)
        activityIndicator.color = .white

        let progressStack = UIStackView(arrangedSubviews: [progressView, progressLabel])
        progressStack.axis = .vertical
        progressStack.spacing = 6

        let stack = UIStackView(arrangedSubviews: [
            topicLabel, titleLabel, goalLabel, progressStack, activityIndicator, noticeLabel
        ])
        stack.axis = .vertical
        stack.alignment = .fill
        stack.spacing = 6
        stack.setCustomSpacing(Layout.stackSpacing + 4, after: goalLabel)
        stack.translatesAutoresizingMaskIntoConstraints = false
        contentView.addSubview(stack)

        let inset = Self.cardInset
        NSLayoutConstraint.activate([
            progressView.heightAnchor.constraint(equalToConstant: Self.progressHeight),
            stack.topAnchor.constraint(equalTo: contentView.topAnchor, constant: inset),
            stack.bottomAnchor.constraint(equalTo: contentView.bottomAnchor, constant: -inset),
            stack.leadingAnchor.constraint(equalTo: contentView.leadingAnchor, constant: inset),
            stack.trailingAnchor.constraint(equalTo: contentView.trailingAnchor, constant: -inset)
        ])
    }

    private static func noticeText(for status: PathStatus, isDemo: Bool) -> String? {
        switch status {
        case .generating:
            return "Маршрут ещё собирается. Потяните вниз, чтобы обновить."
        case .failed:
            return "Не удалось собрать маршрут. Создайте новый на вкладке «Главная»."
        case .active, .completed:
            return isDemo ? "Демо: примерное содержимое, ответы проверяет приложение." : nil
        }
    }
}
