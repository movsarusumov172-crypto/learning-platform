import XCTest
@testable import LearningPlatform

/// Подменяет сеть: запрос не уходит из процесса, ответ задаёт тест.
private final class StubURLProtocol: URLProtocol {
    typealias Handler = (URLRequest) -> (statusCode: Int, headers: [String: String], body: String)

    nonisolated(unsafe) static var handler: Handler?

    override class func canInit(with request: URLRequest) -> Bool { true }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }

    override func startLoading() {
        guard let handler = StubURLProtocol.handler, let url = request.url else {
            client?.urlProtocol(self, didFailWithError: URLError(.badServerResponse))
            return
        }
        let stub = handler(request)
        let response = HTTPURLResponse(
            url: url,
            statusCode: stub.statusCode,
            httpVersion: "HTTP/1.1",
            headerFields: stub.headers
        )!
        client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: Data(stub.body.utf8))
        client?.urlProtocolDidFinishLoading(self)
    }

    override func stopLoading() {}
}

private final class MemorySecretStorage: SecretStorage {
    var items: [String: Data] = [:]

    func read(account: String) -> Data? { items[account] }
    func write(_ data: Data, account: String) throws { items[account] = data }
    func delete(account: String) { items[account] = nil }
}

final class APIClientTests: XCTestCase {
    private let serverURL = URL(string: "http://127.0.0.1:8000")!
    private let token = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQ"

    override func setUp() {
        super.setUp()
        // Тексты ошибок сверяются по-русски, а язык приложения на симуляторе может быть другим.
        Localization.language = .russian
    }

    override func tearDown() {
        StubURLProtocol.handler = nil
        super.tearDown()
    }

    private func makeClient(guestSession: GuestSessionStore? = nil) -> APIClient {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [StubURLProtocol.self]
        return APIClient(
            baseURL: serverURL,
            session: URLSession(configuration: configuration),
            guestSession: guestSession
        )
    }

    private let pathJSON = """
    {"id":"p1","title":"Основы Python","topic":"Python","current_level":"beginner",
     "learning_goal":"Цель","status":"active","stages":[{"id":"s1","title":"Первые программы",
     "lessons":[{"id":"l1","title":"Переменные","status":"available"}]}]}
    """

    func testDirectionsAreReadFromEnvelope() async throws {
        StubURLProtocol.handler = { request in
            XCTAssertEqual(request.url?.path, "/api/v1/directions")
            let body = """
            {"directions":[{"id":"programming","title":"Программирование",
             "specializations":[{"id":"python","title":"Python"}]}]}
            """
            return (200, [:], body)
        }
        let repository = RemoteLearningRepository(client: makeClient())

        let directions = try await repository.loadDirections()

        XCTAssertEqual(directions.map(\.id), ["programming"])
        XCTAssertEqual(directions.first?.specializations.map(\.title), ["Python"])
    }

    func testCreatedPathSavesGuestCookieAndNextRequestSendsIt() async throws {
        let store = GuestSessionStore(storage: MemorySecretStorage())
        var cookiesSeenByServer: [String?] = []
        let pathJSON = pathJSON
        let token = token
        StubURLProtocol.handler = { request in
            cookiesSeenByServer.append(request.value(forHTTPHeaderField: "Cookie"))
            if request.httpMethod == "POST" {
                let cookie = "learning_guest=\(token); Max-Age=2592000; Path=/api/v1; HttpOnly"
                return (201, ["Set-Cookie": cookie], pathJSON)
            }
            return (200, [:], pathJSON)
        }
        let repository = RemoteLearningRepository(client: makeClient(guestSession: store))
        let request = try CreatePathRequest.make(
            source: .customTopic,
            specialization: nil,
            customTopic: "Python",
            level: .beginner,
            goal: "Цель"
        )

        _ = try await repository.createPath(request)
        _ = try await repository.loadPath(id: "p1")

        XCTAssertEqual(cookiesSeenByServer.count, 2)
        XCTAssertNil(cookiesSeenByServer[0])
        XCTAssertEqual(cookiesSeenByServer[1], "learning_guest=\(token)")
    }

    func testServerErrorCodeIsTranslated() async {
        StubURLProtocol.handler = { _ in
            let body = """
            {"error":{"code":"lesson_locked","message":"Complete the previous lesson first.",
             "details":{}}}
            """
            return (409, [:], body)
        }
        let repository = RemoteLearningRepository(client: makeClient())

        do {
            _ = try await repository.startLesson(pathID: "p1", lessonID: "l2")
            XCTFail("Ожидалась ошибка 409")
        } catch let error as AppError {
            XCTAssertEqual(error.localizedDescription, "Сначала пройдите предыдущий урок.")
        } catch {
            XCTFail("Неожиданная ошибка: \(error)")
        }
    }

    func testMissingGuestSessionIsRecognized() async {
        StubURLProtocol.handler = { _ in
            let body = """
            {"error":{"code":"guest_session_required",
             "message":"A valid guest session is required.","details":{}}}
            """
            return (401, [:], body)
        }
        let repository = RemoteLearningRepository(client: makeClient())

        do {
            _ = try await repository.loadPath(id: "p1")
            XCTFail("Ожидалась ошибка 401")
        } catch let error as AppError {
            XCTAssertTrue(error.isGuestSessionLost)
        } catch {
            XCTFail("Неожиданная ошибка: \(error)")
        }
    }

    func testLessonFromServerKeepsBlockOrder() async throws {
        StubURLProtocol.handler = { request in
            XCTAssertEqual(request.httpMethod, "POST")
            XCTAssertEqual(request.url?.path, "/api/v1/learning-paths/p1/lessons/l1/start")
            let body = """
            {"contract_version":"1.0","id":"l1","path_id":"p1","title":"Переменные",
             "status":"in_progress","blocks":[
              {"id":"theory","type":"theory","content":{"format":"markdown","body":"Текст"}},
              {"id":"example","type":"code","content":{"language":"python","code":"score = 7"}},
              {"id":"valid-name","type":"multiple_choice","content":{"prompt":"Q",
               "options":[{"id":"a","text":"2score"},{"id":"b","text":"my_score"}]}},
              {"id":"example-name","type":"text_input","content":{"prompt":"Имя?"}},
              {"id":"assignment","type":"practice","content":{"prompt":"Код","language":"python"}}
             ]}
            """
            return (200, [:], body)
        }
        let repository = RemoteLearningRepository(client: makeClient())

        let lesson = try await repository.startLesson(pathID: "p1", lessonID: "l1")

        XCTAssertEqual(
            lesson.blocks.map(\.id),
            ["theory", "example", "valid-name", "example-name", "assignment"]
        )
        XCTAssertEqual(lesson.answerableBlocks.count, 3)
    }

    func testSubmissionResultWithHintIsDecoded() async throws {
        StubURLProtocol.handler = { request in
            XCTAssertEqual(request.url?.path, "/api/v1/lessons/l1/submissions")
            let body = """
            {"lesson_id":"l1","status":"submitted","score":{"value":2,"maximum":3},
             "feedback":"Изучите подсказки и попробуйте ещё раз.",
             "results":[
              {"block_id":"valid-name","is_correct":true,"feedback":"Верно.","hint":null},
              {"block_id":"assignment","is_correct":false,"feedback":"Пока неверно.",
               "hint":"Поставьте имя слева."}],
             "progress":{"completed_lessons":0,"total_lessons":2}}
            """
            return (200, [:], body)
        }
        let repository = RemoteLearningRepository(client: makeClient())

        let result = try await repository.submit(
            lessonID: "l1",
            answers: [Answer(blockId: "valid-name", value: .option("b"))]
        )

        XCTAssertEqual(result.status, .submitted)
        XCTAssertEqual(result.results.last?.hint, "Поставьте имя слева.")
        XCTAssertEqual(result.progress.totalLessons, 2)
    }
}
