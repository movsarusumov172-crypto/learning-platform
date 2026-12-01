import UIKit

/// Карточка «Продолжить обучение» на главной: текущий курс, прогресс и следующий урок.
/// Вся карточка — одна кнопка, поэтому «Продолжить» нарисована подписью, а не UIButton.
final class ContinueCardCell: UICollectionViewCell {
    private static let contentInset: CGFloat = 20
    private static let progressHeight: CGFloat = 8
    private static let actionVerticalPadding: CGFloat = 10
    private static let actionHorizontalPadding: CGFloat = 18
    private static let bannerText = UIColor(hex: 0xE7E9FC)
    private static let actionCornerRadius: CGFloat = 14

    private let captionLabel = UILabel.make(.footnote, weight: .bold, color: Palette.lime)
    private let titleLabel = UILabel.make(.title2, weight: .heavy, color: .white)
    private let progressView = UIProgressView(progressViewStyle: .default)
    private let detailLabel = UILabel.make(.subheadline, color: ContinueCardCell.bannerText)
    private let actionBackground = UIView()
    private let actionLabel = UILabel.make(.headline, weight: .bold, color: Palette.night)

    override init(frame: CGRect) {
        super.init(frame: frame)
        setUpLayout()
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) {
        fatalError("Экран создаётся только в коде")
    }

    func configure(path: LearningPath) {
        let completed = path.completedLessonCount
        let total = path.totalLessonCount
        let nextLesson = path.allLessons.first {
            $0.status == .available || $0.status == .inProgress
        }

        captionLabel.text = L("ПРОДОЛЖИТЬ ОБУЧЕНИЕ · %@", path.topic.uppercased())
        titleLabel.text = path.title
        progressView.setProgress(total == 0 ? 0 : Float(completed) / Float(total), animated: false)

        var details = [L("Пройдено уроков: %ld из %ld", completed, total)]
        if let nextLesson {
            details.append(L("Следующий урок: %@", nextLesson.title))
        }
        detailLabel.text = details.joined(separator: "\n")
        actionLabel.text = completed == total && total > 0 ? L("Открыть маршрут") : L("Продолжить")
        accessibilityLabel = [path.title, detailLabel.text ?? ""].joined(separator: ". ")
    }

    override var isHighlighted: Bool {
        didSet {
            Motion.animate { self.alpha = self.isHighlighted ? 0.7 : 1 }
        }
    }

    private func setUpLayout() {
        isAccessibilityElement = true
        accessibilityTraits = .button

        contentView.backgroundColor = Palette.night
        contentView.layer.cornerRadius = Layout.cardCornerRadius
        contentView.layer.cornerCurve = .continuous

        progressView.progressTintColor = Palette.lime
        progressView.trackTintColor = UIColor.white.withAlphaComponent(0.2)
        progressView.layer.cornerRadius = Self.progressHeight / 2
        progressView.clipsToBounds = true

        actionBackground.backgroundColor = Palette.lime
        actionBackground.layer.cornerRadius = Self.actionCornerRadius
        actionBackground.layer.cornerCurve = .continuous
        actionLabel.translatesAutoresizingMaskIntoConstraints = false
        actionBackground.addSubview(actionLabel)

        let stack = UIStackView(arrangedSubviews: [
            captionLabel, titleLabel, progressView, detailLabel, actionBackground
        ])
        stack.axis = .vertical
        stack.alignment = .fill
        stack.spacing = 8
        stack.setCustomSpacing(Layout.stackSpacing, after: titleLabel)
        stack.setCustomSpacing(Layout.stackSpacing + 4, after: detailLabel)
        stack.translatesAutoresizingMaskIntoConstraints = false
        contentView.addSubview(stack)

        let inset = Self.contentInset
        NSLayoutConstraint.activate([
            progressView.heightAnchor.constraint(equalToConstant: Self.progressHeight),

            actionLabel.topAnchor.constraint(
                equalTo: actionBackground.topAnchor,
                constant: Self.actionVerticalPadding
            ),
            actionLabel.bottomAnchor.constraint(
                equalTo: actionBackground.bottomAnchor,
                constant: -Self.actionVerticalPadding
            ),
            actionLabel.leadingAnchor.constraint(
                equalTo: actionBackground.leadingAnchor,
                constant: Self.actionHorizontalPadding
            ),
            actionLabel.trailingAnchor.constraint(
                equalTo: actionBackground.trailingAnchor,
                constant: -Self.actionHorizontalPadding
            ),

            stack.topAnchor.constraint(equalTo: contentView.topAnchor, constant: inset),
            stack.bottomAnchor.constraint(equalTo: contentView.bottomAnchor, constant: -inset),
            stack.leadingAnchor.constraint(equalTo: contentView.leadingAnchor, constant: inset),
            stack.trailingAnchor.constraint(equalTo: contentView.trailingAnchor, constant: -inset)
        ])
        actionLabel.textAlignment = .center
    }
}
