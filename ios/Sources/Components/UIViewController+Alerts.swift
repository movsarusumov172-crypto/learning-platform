import UIKit

extension UIViewController {
    /// Показывает ошибку системным алертом. Отмену запроса (экран закрыт) пользователю
    /// не показываем.
    func presentError(_ error: Error, retry: (() -> Void)? = nil) {
        guard !(error is CancellationError) else { return }

        let alert = UIAlertController(
            title: L("Не получилось"),
            message: error.localizedDescription,
            preferredStyle: .alert
        )
        if let retry {
            alert.addAction(UIAlertAction(title: L("Повторить"), style: .default) { _ in retry() })
        }
        alert.addAction(UIAlertAction(title: L("Закрыть"), style: .cancel))
        present(alert, animated: true)
    }
}
