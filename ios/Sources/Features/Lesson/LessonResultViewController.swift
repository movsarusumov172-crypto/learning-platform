import UIKit

/// Итог проверки в шторке (`UISheetPresentationController`): результат, счёт, прогресс, подсказки.
final class LessonResultViewController: UIViewController {
    private static let symbolPointSize: CGFloat = 56

    /// Нажата главная кнопка. Шторка закрывается сама; экран урока решает, что делать дальше.
    var onPrimaryAction: (() -> Void)?

    private let result: SubmissionResult
    private let hints: [String]
    private let iconView = UIImageView()

    init(result: SubmissionResult, hints: [String]) {
        self.result = result
        self.hints = hints
        super.init(nibName: nil, bundle: nil)
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) {
        fatalError("Экран создаётся только в коде")
    }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .systemGroupedBackground
        setUpLayout()
    }

    override func viewDidAppear(_ animated: Bool) {
        super.viewDidAppear(animated)
        playIconEffect()
    }

    // MARK: - Сборка

    private func setUpLayout() {
        let scrollView = UIScrollView()
        scrollView.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(scrollView)

        let stack = UIStackView(arrangedSubviews: makeContentViews())
        stack.axis = .vertical
        stack.alignment = .fill
        stack.spacing = Layout.stackSpacing
        stack.translatesAutoresizingMaskIntoConstraints = false
        scrollView.addSubview(stack)

        let margin = Layout.screenMargin
        NSLayoutConstraint.activate([
            scrollView.topAnchor.constraint(equalTo: view.topAnchor),
            scrollView.bottomAnchor.constraint(equalTo: view.bottomAnchor),
            scrollView.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            scrollView.trailingAnchor.constraint(equalTo: view.trailingAnchor),

            stack.topAnchor.constraint(
                equalTo: scrollView.contentLayoutGuide.topAnchor,
                constant: margin
            ),
            stack.bottomAnchor.constraint(
                equalTo: scrollView.contentLayoutGuide.bottomAnchor,
                constant: -margin
            ),
            stack.leadingAnchor.constraint(equalTo: view.leadingAnchor, constant: margin),
            stack.trailingAnchor.constraint(equalTo: view.trailingAnchor, constant: -margin)
        ])
    }

    private func makeContentViews() -> [UIView] {
        var views: [UIView] = [makeHeader(), makeProgressBlock()]

        let feedbackLabel = UILabel.make(.body, color: .secondaryLabel)
        feedbackLabel.text = result.feedback
        feedbackLabel.textAlignment = .center
        views.append(feedbackLabel)

        if !hints.isEmpty {
            views.append(makeHintsBlock())
        }
        views.append(makePrimaryButton())
        return views
    }

    private func makeHeader() -> UIView {
        let symbolName = result.isLessonCompleted
            ? "checkmark.seal.fill"
            : "arrow.counterclockwise.circle.fill"
        iconView.image = .symbol(symbolName, pointSize: Self.symbolPointSize)
        iconView.tintColor = result.isLessonCompleted ? Palette.accent : .secondaryLabel
        iconView.contentMode = .scaleAspectFit
        iconView.isAccessibilityElement = false

        let titleLabel = UILabel.make(.title2, weight: .bold)
        titleLabel.text = result.isLessonCompleted
            ? L("Урок пройден")
            : L("Есть над чем поработать")
        titleLabel.textAlignment = .center

        let scoreLabel = UILabel.make(.headline, color: .secondaryLabel)
        let earned = result.score.value.formatted()
        let maximum = result.score.maximum.formatted()
        scoreLabel.text = L("Результат: %@ из %@", earned, maximum)
        scoreLabel.textAlignment = .center

        let stack = UIStackView(arrangedSubviews: [iconView, titleLabel, scoreLabel])
        stack.axis = .vertical
        stack.spacing = 6
        return stack
    }

    private func makeProgressBlock() -> UIView {
        let progress = result.progress
        let progressView = UIProgressView(progressViewStyle: .default)
        progressView.tintColor = Palette.accent
        if progress.totalLessons > 0 {
            progressView.progress = Float(progress.completedLessons) / Float(progress.totalLessons)
        }

        let label = UILabel.make(.footnote, color: .secondaryLabel)
        label.text = L(
            "Пройдено уроков: %ld из %ld",
            progress.completedLessons,
            progress.totalLessons
        )
        label.textAlignment = .center

        let stack = UIStackView(arrangedSubviews: [progressView, label])
        stack.axis = .vertical
        stack.spacing = 6
        return stack
    }

    private func makeHintsBlock() -> UIView {
        let titleLabel = UILabel.make(.headline)
        titleLabel.text = L("Подсказки")

        let stack = UIStackView(arrangedSubviews: [titleLabel] + hints.map(makeHintRow))
        stack.axis = .vertical
        stack.spacing = 8
        return stack
    }

    private func makeHintRow(_ hint: String) -> UIView {
        let icon = UIImageView(image: .symbol(SymbolName.hint))
        icon.tintColor = Palette.accent
        icon.setContentHuggingPriority(.required, for: .horizontal)
        icon.isAccessibilityElement = false

        let label = UILabel.make(.subheadline)
        label.text = hint

        let row = UIStackView(arrangedSubviews: [icon, label])
        row.axis = .horizontal
        row.alignment = .firstBaseline
        row.spacing = 8
        return row
    }

    private func makePrimaryButton() -> UIButton {
        let title = result.isLessonCompleted ? L("К карте пути") : L("Исправить ответы")
        let button = UIButton(type: .system)
        button.configuration = GlassStyle.prominentButton(title: title)
        button.addAction(
            UIAction { [weak self] _ in
                self?.dismiss(animated: true) { self?.onPrimaryAction?() }
            },
            for: .primaryActionTriggered
        )
        return button
    }

    /// Лёгкий отскок символа; на iOS 16 и при «Уменьшении движения» его нет.
    private func playIconEffect() {
        guard !UIAccessibility.isReduceMotionEnabled else { return }
        if #available(iOS 17, *) {
            iconView.addSymbolEffect(.bounce)
        }
    }
}
