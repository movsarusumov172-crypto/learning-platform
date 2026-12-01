import UIKit

/// Урок: блоки в том порядке, в котором их прислал Backend, и кнопка проверки внизу.
final class LessonViewController: UIViewController {
    /// Вызывается, когда урок пройден и карту пути нужно перечитать.
    var onProgressChanged: (() -> Void)?

    private static let sectionSpacing = Layout.blockSpacing

    private let environment: AppEnvironment
    private let pathID: String
    private let lessonSummary: LessonSummary

    private var lesson: Lesson?
    private var answers: [String: AnswerValue] = [:]
    private var results: [String: BlockResult] = [:]
    private var isCompleted = false
    private var task: Task<Void, Never>?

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
        setUpSubviews()
        startLesson()
    }

    // MARK: - Загрузка урока

    private func startLesson() {
        task?.cancel()
        emptyState.isHidden = true
        actionBar.isHidden = true
        loadingOverlay.setLoading(true, message: "Открываем урок…")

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
        loadingOverlay.setLoading(false)
        tableView.reloadData()

        let hasQuestions = !loadedLesson.answerableBlocks.isEmpty
        actionBar.isHidden = !hasQuestions
        actionBar.setTitle("Проверить", symbolName: "paperplane.fill")
        updateActionButton()
        onProgressChanged?()
    }

    private func showLoadFailure(_ error: Error) {
        loadingOverlay.setLoading(false)
        emptyState.show(
            symbolName: SymbolName.warning,
            title: "Урок не открылся",
            message: error.localizedDescription,
            actionTitle: "Повторить",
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

    private func updateActionButton() {
        actionBar.button.isEnabled = isCompleted || canSubmit
    }

    private func actionTapped() {
        if isCompleted {
            navigationController?.popViewController(animated: true)
        } else {
            submit()
        }
    }

    private func submit() {
        guard let lesson else { return }
        view.endEditing(true)

        let payload = lesson.answerableBlocks.compactMap { block in
            answers[block.id].map { Answer(blockId: block.id, value: $0) }
        }
        actionBar.button.isEnabled = false
        loadingOverlay.setLoading(true, message: "Проверяем ответы…")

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

        Motion.crossDissolve(tableView) { self.tableView.reloadData() }

        if isCompleted {
            environment.haptics.success()
            actionBar.setTitle("К карте пути", symbolName: "map")
            onProgressChanged?()
        } else {
            environment.haptics.warning()
            actionBar.setTitle("Проверить снова", symbolName: "paperplane.fill")
        }
        updateActionButton()
        presentResult(result)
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
            tableView.topAnchor.constraint(equalTo: view.topAnchor),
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
    /// Каждый блок — своя секция: между карточками появляется системный просвет.
    func numberOfSections(in tableView: UITableView) -> Int {
        lesson?.blocks.count ?? 0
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
        guard let block = lesson?.blocks[indexPath.section] else { return UITableViewCell() }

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
                placeholder: "Напишите решение",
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
