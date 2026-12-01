import Foundation

/// Общие зависимости приложения. Передаётся в экраны через инициализатор.
@MainActor
final class AppEnvironment {
    let settings: AppSettings
    let haptics: Haptics
    let guestSession: GuestSessionStore
    private let demoRepository: DemoLearningRepository

    init(
        settings: AppSettings = AppSettings(),
        guestSession: GuestSessionStore = .makeDefault()
    ) {
        self.settings = settings
        self.haptics = Haptics(settings: settings)
        self.guestSession = guestSession
        self.demoRepository = DemoLearningRepository()
    }

    /// Репозиторий выбирается при каждом обращении, чтобы смена режима в настройках
    /// действовала сразу. Демо-репозиторий один на всё приложение: в нём живёт демо-путь.
    func makeRepository() throws -> LearningRepository {
        switch settings.dataSource {
        case .demo:
            return demoRepository
        case .server:
            let baseURL = try ServerURL.parse(settings.serverURLString)
            let client = APIClient(baseURL: baseURL, guestSession: guestSession)
            return RemoteLearningRepository(client: client)
        }
    }
}
