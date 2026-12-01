import Foundation

/// Клиент HTTP API `/api/v1`. Авторизация, пагинация и асинхронная генерация в контракте
/// пока не определены, поэтому здесь их нет.
struct APIClient: Sendable {
    private static let pathPrefix = ["api", "v1"]
    private static let requestTimeoutSeconds: TimeInterval = 30

    let baseURL: URL
    let session: URLSession

    init(baseURL: URL, session: URLSession = .shared) {
        self.baseURL = baseURL
        self.session = session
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
            throw AppError.validation("Не удалось подготовить запрос \(requestName).")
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
        if let body {
            request.httpBody = body
            request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        }

        let (data, response) = try await send(request, requestName: requestName)

        guard let httpResponse = response as? HTTPURLResponse else {
            throw AppError.network(request: requestName, reason: "ответ не HTTP")
        }
        guard (200..<300).contains(httpResponse.statusCode) else {
            throw makeServerError(data: data, status: httpResponse.statusCode, name: requestName)
        }

        do {
            return try JSONCoding.makeDecoder().decode(Response.self, from: data)
        } catch let error as DecodingError {
            throw AppError.decoding(request: requestName, reason: error.readableDescription)
        } catch {
            throw AppError.decoding(request: requestName, reason: error.localizedDescription)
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
        } catch {
            throw AppError.network(request: requestName, reason: error.localizedDescription)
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

/// Формат ошибки из контракта: `{ "error": { "code": "...", "message": "..." } }`.
private struct ErrorEnvelope: Decodable {
    struct Body: Decodable {
        let code: String
        let message: String
    }

    let error: Body
}
