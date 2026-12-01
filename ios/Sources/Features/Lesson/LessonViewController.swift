import UIKit

/// Урок по шагам: на экране один блок, сверху полоса прогресса, внизу большая кнопка.
/// Блоки идут в том порядке, в котором их прислал Backend. Все ответы уходят на проверку
/// разом на последнем шаге: так устроен Backend. После неудачной проверки остаются шаги
/// только с ошибками, ответы на остальные блоки сохраняются.
final class LessonViewController: UIViewController {
    /// Вызывается, когда урок пройден и карту пути нужно перечитать.
    var onProgressChanged: (() -> Void)?

    private static let sectionSpacing = Layout.blockSpacing
    private static let progressBarHeight: CGFloat = 10
    private static let progressBarTopInset: CGFloat = 8

    private let environment: AppEnvironment
    private let pathID: String
    private let lessonSummary: LessonSummary

    private var lesson: Lesson?
    private var answers: [String: AnswerValue] = [:]
    private var results: [String: BlockResult] = [:]
    private var isCompleted = false
    private var task: Task<Void, Never>?

    /// Индексы блоков, которые проходит ученик: сначала все, после ошибок — только неверные.
    private var steps: [Int] = []
    private var stepPosition = 0
    private var isFixingMistakes = false

    private let progressView = UIProgressView(progressViewStyle: .default)
    private let tableView = UITableView(frame: .zero, style: .insetGrouped)
    private let actionBar = BottomActionBar()
    private let loadingOverlay = LoadingOverlayView()
    private let emptyState = EmptyStateView()

    init(environment: AppEnvironment, pathID: String, lesson: LessonSummary) {
        self.environment = environment
        self.pathID = pathID
        self.lessonSummary = lesson
        super.init(nibName: nil, bundle: nil)
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) {
        fatalError("Экран создаётся только в коде")
    }

    deinit {
        task?.cancel()
    }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .systemGroupedBackground
        title = lessonSummary.title
        navigationItem.largeTitleDisplayMode = .never
        setUpNavigationItems()
        setUpSubviews()
        startLesson()
    }

    // MARK: - Загрузка урока

    private func startLesson() {
        task?.cancel()
        emptyState.isHidden = true
        actionBar.isHidden = true
        loadingOverlay.setLoading(true, message: L("Открываем урок…"))

        task = Task { [weak self] in
            guard let self else { return }
            do {
                let repository = try environment.makeRepository()
                let loadedLesson = try await repository.startLesson(
                    pathID: pathID,
                    lessonID: lessonSummary.id
                )
                show(loadedLesson)
            } catch is CancellationError {
                return
            } catch {
                showLoadFailure(error)
            }
        }
    }

    private func show(_ loadedLesson: Lesson) {
        lesson = loadedLesson
        steps = Array(loadedLesson.blocks.indices)
        stepPosition = 0
        isFixingMistakes = false
        loadingOverlay.setLoading(false)
        actionBar.isHidden = steps.isEmpty
        showStep(animated: false)
        onProgressChanged?()
    }

    private func showLoadFailure(_ error: Error) {
        loadingOverlay.setLoading(false)
        emptyState.show(
            symbolName: SymbolName.warning,
            title: L("Урок не открылся"),
            message: error.localizedDescription,
            actionTitle: L("Повторить"),
            action: { [weak self] in self?.startLesson() }
        )
        emptyState.isHidden = false
    }

    // MARK: - Ответы

    private func record(_ value: AnswerValue, forBlock blockID: String) {
        answers[blockID] = value
        results[blockID] = nil
        updateActionButton()
    }

    private var canSubmit: Bool {
        guard let lesson else { return false }
        return lesson.answerableBlocks.allSatisfy { answers[$0.id]?.isFilled == true }
    }

    private var currentBlock: LessonBlock? {
        guard let lesson, steps.indices.contains(stepPosition) else { return nil }
        return lesson.blocks[steps[stepPosition]]
    }

    private var isLastStep: Bool {
        stepPosition == steps.count - 1
    }

    /// Теорию и код можно пролистать, на вопрос нужно ответить, чтобы идти дальше.
    private var isCurrentStepAnswered: Bool {
        guard let block = currentBlock, block.isAnswerable else { return true }
        return answers[block.id]?.isFilled == true
    }

    private func updateActionButton() {
        if isCompleted {
            actionBar.button.isEnabled = true
            return
        }
        actionBar.button.isEnabled = isCurrentStepAnswered && (!isLastStep || canSubmit)
    }

    private func actionTapped() {
        if isCompleted {
            navigationController?.popViewController(animated: true)
        } else if !isLastStep {
            goToStep(stepPosition + 1)
        } else {
            // Урок без заданий тоже уходит на сервер с пустым списком ответов: так Backend
            // засчитывает его и открывает следующий.
            submit()
        }
    }

    // MARK: - Шаги

    private func goToStep(_ position: Int) {
        guard steps.indices.contains(position) else { return }
        view.endEditing(true)
        environment.haptics.selectionChanged()
        stepPosition = position
        showStep(animated: true)
    }

    private func showStep(animated: Bool) {
        refreshStepChrome()
        let reload = {
            self.tableView.reloadData()
            self.tableView.setContentOffset(
                CGPoint(x: 0, y: -self.tableView.adjustedContentInset.top),
                animated: false
            )
        }
        if animated {
            Motion.crossDissolve(tableView, changes: reload)
        } else {
            reload()
        }
        updateActionButton()
    }

    /// Заголовок, полоса прогресса, кнопка «назад» и подпись главной кнопки.
    private func refreshStepChrome() {
        let total = steps.count
        if total == 0 {
            navigationItem.title = lessonSummary.title
        } else {
            let format = isFixingMistakes ? L("Исправляем %ld из %ld") : L("Шаг %ld из %ld")
            navigationItem.title = String(format: format, stepPosition + 1, total)
        }
        progressView.setProgress(
            total == 0 ? 0 : Float(stepPosition + 1) / Float(total),
            animated: !UIAccessibility.isReduceMotionEnabled
        )
        navigationItem.rightBarButtonItem?.isEnabled = stepPosition > 0 && !isCompleted

        if isCompleted {
            actionBar.setTitle(L("К карте пути"), symbolName: "map")
        } else if isLastStep && lesson?.answerableBlocks.isEmpty == true {
            actionBar.setTitle(L("Завершить урок"), symbolName: "checkmark")
        } else if isLastStep {
            let title = isFixingMistakes ? L("Проверить снова") : L("Проверить")
            actionBar.setTitle(title, symbolName: "paperplane.fill")
        } else {
            actionBar.setTitle(L("Дальше"), symbolName: "arrow.right")
        }
    }

    private func setUpNavigationItems() {
        navigationItem.hidesBackButton = true

        let closeButton = UIBarButtonItem(
            image: .symbol("xmark"),
            primaryAction: UIAction { [weak self] _ in self?.requestClose() }
        )
        closeButton.accessibilityLabel = L("Закрыть урок")
        navigationItem.leftBarButtonItem = closeButton

        let previousButton = UIBarButtonItem(
            image: .symbol("chevron.backward"),
            primaryAction: UIAction { [weak self] _ in
                guard let self else { return }
                self.goToStep(self.stepPosition - 1)
            }
        )
        previousButton.accessibilityLabel = L("Предыдущий шаг")
        previousButton.isEnabled = false
        navigationItem.rightBarButtonItem = previousButton
    }

    private func setNavigationButtonsEnabled(_ isEnabled: Bool) {
        navigationItem.leftBarButtonItem?.isEnabled = isEnabled
        navigationItem.rightBarButtonItem?.isEnabled = isEnabled
    }

    /// Выход посреди урока: введённые ответы не сохраняются, поэтому спрашиваем.
    private func requestClose() {
        guard !answers.isEmpty, !isCompleted else {
            navigationController?.popViewController(animated: true)
            return
        }
        let alert = UIAlertController(
            title: L("Выйти из урока?"),
            message: L("Введённые ответы не сохранятся. Урок можно открыть снова."),
            preferredStyle: .alert
        )
        alert.addAction(UIAlertAction(title: L("Остаться"), style: .cancel))
        alert.addAction(
            UIAlertAction(title: L("Выйти"), style: .destructive) { [weak self] _ in
                self?.navigationController?.popViewController(animated: true)
            }
        )
        present(alert, animated: true)
    }

    private func submit() {
        guard let lesson else { return }
        view.endEditing(true)

        let payload = lesson.answerableBlocks.compactMap { block in
            answers[block.id].map { Answer(blockId: block.id, value: $0) }
        }
        actionBar.button.isEnabled = false
        setNavigationButtonsEnabled(false)
        loadingOverlay.setLoading(true, message: L("Проверяем ответы…"))

        task = Task { [weak self] in
            guard let self else { return }
            do {
                let repository = try environment.makeRepository()
                let result = try await repository.submit(lessonID: lesson.id, answers: payload)
                handleSubmission(result)
            } catch is CancellationError {
                return
            } catch {
                loadingOverlay.setLoading(false)
                setNavigationButtonsEnabled(true)
                refreshStepChrome()
                updateActionButton()
                environment.haptics.error()
                presentError(error) { [weak self] in self?.submit() }
            }
        }
    }

    private func handleSubmission(_ result: SubmissionResult) {
        loadingOverlay.setLoading(false)
        // Данные с сервера: при повторе block_id берём первый результат, а не падаем.
        results = Dictionary(result.results.map { ($0.blockId, $0) }) { first, _ in first }
        isCompleted = result.isLessonCompleted
        setNavigationButtonsEnabled(true)

        if isCompleted {
            environment.haptics.success()
            onProgressChanged?()
        } else {
            environment.haptics.warning()
            startFixingMistakes()
        }
        showStep(animated: true)
        presentResult(result)
    }

    /// Остаются только блоки с ошибками, в порядке сервера. Если сервер не пометил ни одного
    /// неверным, урок проходится заново целиком: ответы при этом сохранены.
    private func startFixingMistakes() {
        guard let lesson else { return }
        let mistakeSteps = lesson.blocks.indices.filter { index in
            results[lesson.blocks[index].id]?.isCorrect == false
        }
        steps = mistakeSteps.isEmpty ? Array(lesson.blocks.indices) : mistakeSteps
        stepPosition = 0
        isFixingMistakes = true
    }

    private func presentResult(_ result: SubmissionResult) {
        let hints = result.results.compactMap(\.hint)
        let resultScreen = LessonResultViewController(result: result, hints: hints)
        resultScreen.onPrimaryAction = { [weak self] in
            guard let self, self.isCompleted else { return }
            self.navigationController?.popViewController(animated: true)
        }

        resultScreen.modalPresentationStyle = .pageSheet
        if let sheet = resultScreen.sheetPresentationController {
            sheet.detents = [.medium(), .large()]
            sheet.prefersGrabberVisible = true
        }
        present(resultScreen, animated: true)
    }

    // MARK: - Сборка

    private func setUpSubviews() {
        tableView.dataSource = self
        tableView.delegate = self
        tableView.keyboardDismissMode = .interactive
        tableView.estimatedRowHeight = 120
        tableView.rowHeight = UITableView.automaticDimension
        tableView.register(
            TheoryBlockCell.self,
            forCellReuseIdentifier: TheoryBlockCell.reuseIdentifier
        )
        tableView.register(
            CodeBlockCell.self,
            forCellReuseIdentifier: CodeBlockCell.reuseIdentifier
        )
        tableView.register(
            ChoiceBlockCell.self,
            forCellReuseIdentifier: ChoiceBlockCell.reuseIdentifier
        )
        tableView.register(
            TextAnswerBlockCell.self,
            forCellReuseIdentifier: TextAnswerBlockCell.reuseIdentifier
        )
        tableView.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(tableView)

        progressView.progressTintColor = Palette.accent
        progressView.trackTintColor = Palette.accentTile
        progressView.layer.cornerRadius = Self.progressBarHeight / 2
        progressView.clipsToBounds = true
        progressView.isAccessibilityElement = false
        progressView.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(progressView)

        actionBar.isHidden = true
        actionBar.button.addAction(
            UIAction { [weak self] _ in self?.actionTapped() },
            for: .primaryActionTriggered
        )
        actionBar.install(in: view, below: tableView)

        emptyState.isHidden = true
        emptyState.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(emptyState)

        loadingOverlay.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(loadingOverlay)

        NSLayoutConstraint.activate([
            progressView.topAnchor.constraint(
                equalTo: view.safeAreaLayoutGuide.topAnchor,
                constant: Self.progressBarTopInset
            ),
            progressView.heightAnchor.constraint(equalToConstant: Self.progressBarHeight),
            progressView.leadingAnchor.constraint(
                equalTo: view.leadingAnchor,
                constant: Layout.screenMargin
            ),
            progressView.trailingAnchor.constraint(
                equalTo: view.trailingAnchor,
                constant: -Layout.screenMargin
            ),

            tableView.topAnchor.constraint(
                equalTo: progressView.bottomAnchor,
                constant: Self.progressBarTopInset
            ),
            tableView.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            tableView.trailingAnchor.constraint(equalTo: view.trailingAnchor),

            emptyState.topAnchor.constraint(equalTo: view.topAnchor),
            emptyState.bottomAnchor.constraint(equalTo: view.bottomAnchor),
            emptyState.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            emptyState.trailingAnchor.constraint(equalTo: view.trailingAnchor),

            loadingOverlay.topAnchor.constraint(equalTo: view.topAnchor),
            loadingOverlay.bottomAnchor.constraint(equalTo: view.bottomAnchor),
            loadingOverlay.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            loadingOverlay.trailingAnchor.constraint(equalTo: view.trailingAnchor)
        ])
    }

    /// Текстовое поле выросло: пересчитываем высоту строк и не даём каретке уйти под клавиатуру.
    private func textViewDidGrow(_ textView: UITextView) {
        tableView.performBatchUpdates(nil)
        guard let selectedRange = textView.selectedTextRange else { return }
        let caretRect = textView.caretRect(for: selectedRange.end)
        let rectInTable = tableView.convert(caretRect, from: textView)
        tableView.scrollRectToVisible(
            rectInTable.insetBy(dx: 0, dy: -Layout.stackSpacing),
            animated: false
        )
    }
}

// MARK: - Таблица

extension LessonViewController: UITableViewDataSource, UITableViewDelegate {
    /// На экране один блок текущего шага.
    func numberOfSections(in tableView: UITableView) -> Int {
        currentBlock == nil ? 0 : 1
    }

    func tableView(_ tableView: UITableView, numberOfRowsInSection section: Int) -> Int {
        1
    }

    func tableView(_ tableView: UITableView, heightForHeaderInSection section: Int) -> CGFloat {
        Self.sectionSpacing
    }

    func tableView(_ tableView: UITableView, heightForFooterInSection section: Int) -> CGFloat {
        .leastNormalMagnitude
    }

    func tableView(
        _ tableView: UITableView,
        cellForRowAt indexPath: IndexPath
    ) -> UITableViewCell {
        guard let block = currentBlock else { return UITableViewCell() }

        switch block.content {
        case .theory(let content):
            let cell = tableView.dequeueReusableCell(
                withIdentifier: TheoryBlockCell.reuseIdentifier,
                for: indexPath
            )
            (cell as? TheoryBlockCell)?.configure(content)
            return cell
        case .code(let content):
            let cell = tableView.dequeueReusableCell(
                withIdentifier: CodeBlockCell.reuseIdentifier,
                for: indexPath
            )
            (cell as? CodeBlockCell)?.configure(content)
            return cell
        case .multipleChoice(let content):
            return choiceCell(for: block, content: content, at: indexPath)
        case .textInput(let content):
            let configuration = TextAnswerConfiguration(
                prompt: content.prompt,
                instructions: nil,
                languageName: nil,
                placeholder: content.placeholder ?? "",
                style: content.isMultiline ? .multiline : .singleLine
            )
            return textAnswerCell(for: block, configuration: configuration, at: indexPath)
        case .practice(let content):
            let configuration = TextAnswerConfiguration(
                prompt: content.prompt,
                instructions: content.instructions,
                languageName: content.language,
                placeholder: L("Напишите решение"),
                style: .code
            )
            return textAnswerCell(for: block, configuration: configuration, at: indexPath)
        }
    }

    private func choiceCell(
        for block: LessonBlock,
        content: MultipleChoiceContent,
        at indexPath: IndexPath
    ) -> UITableViewCell {
        let cell = tableView.dequeueReusableCell(
            withIdentifier: ChoiceBlockCell.reuseIdentifier,
            for: indexPath
        )
        var selectedOptionID: String?
        if case .option(let optionID) = answers[block.id] {
            selectedOptionID = optionID
        }

        (cell as? ChoiceBlockCell)?.configure(
            content,
            selectedOptionID: selectedOptionID,
            result: results[block.id]
        ) { [weak self] optionID in
            self?.environment.haptics.selectionChanged()
            self?.record(.option(optionID), forBlock: block.id)
            self?.tableView.performBatchUpdates(nil)
        }
        return cell
    }

    private func textAnswerCell(
        for block: LessonBlock,
        configuration: TextAnswerConfiguration,
        at indexPath: IndexPath
    ) -> UITableViewCell {
        let cell = tableView.dequeueReusableCell(
            withIdentifier: TextAnswerBlockCell.reuseIdentifier,
            for: indexPath
        )
        var text = ""
        if case .text(let savedText) = answers[block.id] {
            text = savedText
        }

        (cell as? TextAnswerBlockCell)?.configure(
            configuration,
            text: text,
            result: results[block.id],
            onTextChange: { [weak self] newText in
                self?.record(.text(newText), forBlock: block.id)
            },
            onContentSizeChange: { [weak self] textView in
                self?.textViewDidGrow(textView)
            }
        )
        return cell
    }
}
