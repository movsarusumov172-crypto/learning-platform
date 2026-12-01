import UIKit

/// Шапка карты: тема, название, цель, прогресс.
final class PathSummaryCell: UITableViewCell {
    static let reuseIdentifier = "PathSummaryCell"

    private let topicLabel = UILabel.make(.footnote, weight: .semibold, color: .secondaryLabel)
    private let titleLabel = UILabel.make(.title2, weight: .bold)
    private let goalLabel = UILabel.make(.subheadline, color: .secondaryLabel)
    private let progressView = UIProgressView(progressViewStyle: .default)
    private let progressLabel = UILabel.make(.footnote, color: .secondaryLabel)
    private let noticeLabel = UILabel.make(.footnote, color: .secondaryLabel)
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

    // MARK: - Сборка

    private func setUpLayout() {
        selectionStyle = .none
        progressView.tintColor = Palette.accent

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

        let inset = Layout.stackSpacing
        NSLayoutConstraint.activate([
            stack.topAnchor.constraint(equalTo: contentView.topAnchor, constant: inset + 4),
            stack.bottomAnchor.constraint(
                equalTo: contentView.bottomAnchor,
                constant: -(inset + 4)
            ),
            stack.leadingAnchor.constraint(equalTo: contentView.layoutMarginsGuide.leadingAnchor),
            stack.trailingAnchor.constraint(equalTo: contentView.layoutMarginsGuide.trailingAnchor)
        ])
    }

    private static func noticeText(for status: PathStatus, isDemo: Bool) -> String? {
        switch status {
        case .generating:
            return "Путь ещё собирается. Потяните вниз, чтобы обновить."
        case .failed:
            return "Не удалось собрать путь. Создайте новый на вкладке «Направления»."
        case .active, .completed:
            return isDemo ? "Демо-режим: содержимое примерное, ответы оценивает приложение." : nil
        }
    }
}
