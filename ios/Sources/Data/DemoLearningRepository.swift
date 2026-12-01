import Foundation

/// Демо-режим: путь и уроки лежат в бандле, состояние живёт только в памяти.
///
/// Ключи ответов лежат в приложении — это допустимо только для демо. Настоящая проверка
/// выполняется на Backend, а публичный урок ключей не содержит (`CONTENT_CONTRACT.md`).
/// Свободные текстовые ответы демо не оценивает: засчитывается любой непустой.
actor DemoLearningRepository: LearningRepository {
    private enum ResourceName {
        static let directions = "demo_directions"
        static let path = "demo_path"
        static let lessons = "demo_lessons"
        static let answerKeys = "demo_answer_keys"
    }

    /// Пауза имитирует сеть, чтобы пользователь видел индикатор загрузки.
    private static let simulatedLatencyNanoseconds: UInt64 = 700_000_000

    private let bundle: Bundle
    private var catalog: Catalog?
    private var currentPath: LearningPath?

    init(bundle: Bundle = .main) {
        self.bundle = bundle
    }

    // MARK: - LearningRepository

    /// Демо попыток не хранит, поэтому честной статистики у него нет.
    func loadStatistics(pathID: String?) async throws -> PathStatistics? {
        nil
    }

    func loadDirections() async throws -> [Direction] {
        try await simulateLatency()
        return try loadResource(ResourceName.directions, as: [Direction].self)
    }

    func createPath(_ request: CreatePathRequest) async throws -> LearningPath {
        try await simulateLatency()
        let template = try loadCatalog().pathTemplate
        let path = template.withSetup(level: request.currentLevel, goal: request.learningGoal)
        currentPath = path
        return path
    }

    func loadPath(id: String) async throws -> LearningPath {
        try await simulateLatency()
        return try requirePath(id: id)
    }

    func startLesson(pathID: String, lessonID: String) async throws -> Lesson {
        try await simulateLatency()
        let path = try requirePath(id: pathID)
        let catalog = try loadCatalog()

        guard let summary = path.lesson(withID: lessonID),
              let lesson = catalog.lessons.first(where: { $0.id == lessonID })
        else {
            throw Self.notFoundError(L("Урок %@ не найден в демо-пути.", lessonID))
        }
        guard summary.status != .locked else {
            throw AppError.server(
                request: "start",
                status: 409,
                code: "lesson_locked",
                message: L("Этот урок откроется после предыдущего.")
            )
        }

        if summary.status == .available {
            currentPath = path.mappingLessonStatuses { lesson, _ in
                lesson.id == lessonID ? .inProgress : lesson.status
            }
        }
        return lesson.withStatus(.inProgress)
    }

    func submit(lessonID: String, answers: [Answer]) async throws -> SubmissionResult {
        try await simulateLatency()
        let catalog = try loadCatalog()
        guard let lesson = catalog.lessons.first(where: { $0.id == lessonID }) else {
            throw Self.notFoundError(L("Урок %@ не найден в демо-пути.", lessonID))
        }

        let results = try evaluate(answers: answers, lesson: lesson, catalog: catalog)
        let correctCount = results.filter(\.isCorrect).count
        let isEveryBlockAnswered = results.count == lesson.answerableBlocks.count
        let isCompleted = isEveryBlockAnswered && correctCount == results.count

        if isCompleted {
            completeLesson(id: lessonID)
        }
        return makeSubmissionResult(
            lessonID: lessonID,
            results: results,
            correctCount: correctCount,
            isCompleted: isCompleted
        )
    }

    // MARK: - Проверка ответов

    private func evaluate(
        answers: [Answer],
        lesson: Lesson,
        catalog: Catalog
    ) throws -> [BlockResult] {
        let answerableBlocks = Dictionary(
            uniqueKeysWithValues: lesson.answerableBlocks.map { ($0.id, $0) }
        )
        let submittedIDs = answers.map(\.blockId)
        guard Set(submittedIDs).count == submittedIDs.count else {
            throw AppError.validation(L("В ответе один и тот же блок указан дважды."))
        }

        return try answers.map { answer in
            guard let block = answerableBlocks[answer.blockId] else {
                throw AppError.validation(L("Блок %@ не принимает ответ.", answer.blockId))
            }
            return try evaluate(answer: answer, block: block, catalog: catalog)
        }
    }

    private func evaluate(
        answer: Answer,
        block: LessonBlock,
        catalog: Catalog
    ) throws -> BlockResult {
        switch (block.content, answer.value) {
        case (.multipleChoice, .option(let optionID)):
            let isCorrect = catalog.correctOptionByBlockID[block.id] == optionID
            return BlockResult(
                blockId: block.id,
                isCorrect: isCorrect,
                feedback: isCorrect ? L("Верно.") : L("Пока не то."),
                hint: isCorrect ? nil : L("Вернитесь к теории и примеру кода выше.")
            )
        case (.textInput, .text(let text)), (.practice, .text(let text)):
            let isFilled = AnswerValue.text(text).isFilled
            return BlockResult(
                blockId: block.id,
                isCorrect: isFilled,
                feedback: L("Демо-режим: свободный ответ принят без оценки ИИ."),
                hint: nil
            )
        default:
            throw AppError.validation(L("Форма ответа для блока %@ не подходит.", block.id))
        }
    }

    private func makeSubmissionResult(
        lessonID: String,
        results: [BlockResult],
        correctCount: Int,
        isCompleted: Bool
    ) -> SubmissionResult {
        let path = currentPath
        return SubmissionResult(
            lessonId: lessonID,
            status: isCompleted ? .completed : .submitted,
            score: Score(value: Double(correctCount), maximum: Double(results.count)),
            feedback: isCompleted
                ? L("Все ответы верны. Следующий урок открыт.")
                : L(
                    "Верно %ld из %ld. Исправьте ответы и проверьте снова.",
                    correctCount,
                    results.count
                ),
            results: results,
            progress: LessonProgress(
                completedLessons: path?.completedLessonCount ?? 0,
                totalLessons: path?.totalLessonCount ?? 0
            )
        )
    }

    /// Закрывает урок и открывает следующий по порядку на карте.
    private func completeLesson(id lessonID: String) {
        guard let path = currentPath,
              let completedIndex = path.allLessons.firstIndex(where: { $0.id == lessonID })
        else { return }

        currentPath = path.mappingLessonStatuses { lesson, index in
            if index == completedIndex { return .completed }
            if index == completedIndex + 1 && lesson.status == .locked { return .available }
            return lesson.status
        }
    }

    // MARK: - Данные

    private struct Catalog {
        let pathTemplate: LearningPath
        let lessons: [Lesson]
        let correctOptionByBlockID: [String: String]
    }

    private struct AnswerKey: Decodable {
        let blockId: String
        let correctOptionId: String
    }

    private func loadCatalog() throws -> Catalog {
        if let catalog {
            return catalog
        }
        let keys = try loadResource(ResourceName.answerKeys, as: [AnswerKey].self)
        let loaded = Catalog(
            pathTemplate: try loadResource(ResourceName.path, as: LearningPath.self),
            lessons: try loadResource(ResourceName.lessons, as: [Lesson].self),
            correctOptionByBlockID: Dictionary(
                uniqueKeysWithValues: keys.map { ($0.blockId, $0.correctOptionId) }
            )
        )
        catalog = loaded
        return loaded
    }

    private func loadResource<Value: Decodable>(
        _ name: String,
        as type: Value.Type
    ) throws -> Value {
        guard let url = bundle.url(forResource: name, withExtension: "json") else {
            throw AppError.demoData(L("в приложении нет файла %@.json", name))
        }
        do {
            let data = try Data(contentsOf: url)
            return try JSONCoding.makeDecoder().decode(Value.self, from: data)
        } catch let error as DecodingError {
            throw AppError.demoData("\(name).json: \(error.readableDescription)")
        } catch {
            throw AppError.demoData("\(name).json: \(error.localizedDescription)")
        }
    }

    private func requirePath(id: String) throws -> LearningPath {
        guard let path = currentPath, path.id == id else {
            throw Self.notFoundError(L("Демо-путь не найден. Создайте его заново."))
        }
        return path
    }

    private func simulateLatency() async throws {
        try await Task.sleep(nanoseconds: Self.simulatedLatencyNanoseconds)
    }

    private static func notFoundError(_ message: String) -> AppError {
        .server(
            request: "demo",
            status: AppError.notFoundStatus,
            code: "not_found",
            message: message
        )
    }
}
