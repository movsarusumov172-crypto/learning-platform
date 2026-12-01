import Foundation

/// Клиент HTTP API `/api/v1` того же Backend, к которому ходит сайт. Авторизация гостевая:
/// cookie `learning_guest` выдаётся при создании курса и хранится в `GuestSessionStore`.
struct APIClient: Sendable {
    private static let pathPrefix = ["api", "v1"]
    /// Как на сайте (`learning-api.ts`): проверка ответов моделью может занимать десятки секунд.
    private static let requestTimeoutSeconds: TimeInterval = 90

    let baseURL: URL
    let session: URLSession
    let guestSession: GuestSessionStore?

    init(baseURL: URL, session: URLSession = .shared, guestSession: GuestSessionStore? = nil) {
        self.baseURL = baseURL
        self.session = session
        self.guestSession = guestSession
    }

    func get<Response: Decodable>(_ segments: [String]) async throws -> Response {
        try await perform(method: "GET", segments: segments, body: nil)
    }

    func post<Response: Decodable>(_ segments: [String]) async throws -> Response {
        try await perform(method: "POST", segments: segments, body: nil)
    }

    func post<Body: Encodable, Response: Decodable>(
        _ segments: [String],
        body: Body
    ) async throws -> Response {
        let requestName = "POST " + segments.joined(separator: "/")
        let data: Data
        do {
            data = try JSONCoding.makeEncoder().encode(body)
        } catch {
            throw AppError.validation(L("Не удалось подготовить запрос %@.", requestName))
        }
        return try await perform(method: "POST", segments: segments, body: data)
    }

    // MARK: - Выполнение запроса

    private func perform<Response: Decodable>(
        method: String,
        segments: [String],
        body: Data?
    ) async throws -> Response {
        let requestName = method + " " + segments.joined(separator: "/")

        var request = URLRequest(url: try makeURL(segments))
        request.httpMethod = method
        request.timeoutInterval = Self.requestTimeoutSeconds
        request.setValue("application/json", forHTTPHeaderField: "Accept")
        // Cookie ведём сами (см. GuestSessionStore), поэтому системный jar отключён.
        request.httpShouldHandleCookies = false
        if let cookieHeader = guestSession?.cookieHeader(for: baseURL) {
            request.setValue(cookieHeader, forHTTPHeaderField: "Cookie")
        }
        if let body {
            request.httpBody = body
            request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        }

        let (data, response) = try await send(request, requestName: requestName)

        guard let httpResponse = response as? HTTPURLResponse else {
            throw AppError.network(request: requestName, reason: L("ответ не HTTP"))
        }
        guard (200..<300).contains(httpResponse.statusCode) else {
            throw makeServerError(data: data, status: httpResponse.statusCode, name: requestName)
        }
        try rememberGuestSession(from: httpResponse, requestName: requestName)

        do {
            return try JSONCoding.makeDecoder().decode(Response.self, from: data)
        } catch let error as DecodingError {
            throw AppError.decoding(request: requestName, reason: error.readableDescription)
        } catch {
            throw AppError.decoding(request: requestName, reason: error.localizedDescription)
        }
    }

    private func rememberGuestSession(from response: HTTPURLResponse, requestName: String) throws {
        do {
            try guestSession?.update(from: response, serverURL: baseURL)
        } catch {
            // Без сохранённой cookie курс не восстановится после перезапуска: сообщаем сразу.
            throw AppError.guestSessionNotSaved(request: requestName)
        }
    }

    private func send(
        _ request: URLRequest,
        requestName: String
    ) async throws -> (Data, URLResponse) {
        do {
            return try await session.data(for: request)
        } catch let error as URLError where error.code == .cancelled {
            // Отмена — штатная ситуация (экран закрыт), пользователю её не показываем.
            throw CancellationError()
        } catch let error as URLError {
            throw AppError.network(
                request: requestName,
                reason: Self.describe(error, address: baseURL.absoluteString)
            )
        } catch {
            throw AppError.network(request: requestName, reason: error.localizedDescription)
        }
    }

    /// Причина плюс адрес и числовой код: по ним с телефона можно сразу понять, что случилось
    /// (-1022 — ATS, -1009 — нет сети, -1004 — сервер не принял соединение, -1001 — таймаут).
    private static func describe(_ error: URLError, address: String) -> String {
        let suffix = " " + L("Адрес: %@, код %ld.", address, error.code.rawValue)
        switch error.code {
        case .cannotConnectToHost, .cannotFindHost, .networkConnectionLost:
            return L("сервер не отвечает. Проверьте адрес и что сервер запущен.") + suffix
        case .timedOut:
            return L("сервер не ответил вовремя.") + suffix
        case .notConnectedToInternet:
            return L("нет подключения к сети.") + suffix
        case .appTransportSecurityRequiresSecureConnection:
            return L("iOS не разрешает http для этого адреса, нужен https.") + suffix
        default:
            return error.localizedDescription + suffix
        }
    }

    private func makeServerError(data: Data, status: Int, name: String) -> AppError {
        let envelope = try? JSONCoding.makeDecoder().decode(ErrorEnvelope.self, from: data)
        return .server(
            request: name,
            status: status,
            code: envelope?.error.code,
            message: envelope?.error.message
        )
    }

    // MARK: - Адрес

    private func makeURL(_ segments: [String]) throws -> URL {
        guard var components = URLComponents(url: baseURL, resolvingAgainstBaseURL: false) else {
            throw AppError.invalidServerURL(baseURL.absoluteString)
        }

        var basePath = components.percentEncodedPath
        if basePath.hasSuffix("/") {
            basePath.removeLast()
        }
        let encodedSegments = (Self.pathPrefix + segments).map(Self.encodePathSegment)
        components.percentEncodedPath = basePath + "/" + encodedSegments.joined(separator: "/")

        guard let url = components.url else {
            throw AppError.invalidServerURL(baseURL.absoluteString)
        }
        return url
    }

    /// Идентификаторы приходят с сервера; «/» внутри идентификатора не должен менять маршрут.
    private static func encodePathSegment(_ segment: String) -> String {
        var allowed = CharacterSet.urlPathAllowed
        allowed.remove(charactersIn: "/")
        return segment.addingPercentEncoding(withAllowedCharacters: allowed) ?? segment
    }
}

/// Формат ошибки Backend: `{ "error": { "code", "message", "details" } }`.
private struct ErrorEnvelope: Decodable {
    struct Body: Decodable {
        let code: String
        let message: String
    }

    let error: Body
}
