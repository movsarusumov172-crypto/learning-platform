import OSLog
import UIKit

/// Вкладка «Настройки»: профиль, обучение, напоминания, оформление и сведения о приложении.
/// Технические параметры (сервер, демо) — на отдельном экране «Для разработчиков».
final class SettingsViewController: UIViewController {
    private enum Row {
        case profile
        case newPath
        case resetPath
        case reminder
        case reminderTime
        case language
        case appearance
        case haptics
        case version
        case developer
    }

    private struct Section {
        let title: String?
        let footer: String?
        let rows: [Row]
    }

    private static let valueCellIdentifier = "ValueCell"
    private static let logger = Logger(subsystem: "learning-platform", category: "settings")

    private let environment: AppEnvironment
    private let tableView = UITableView(frame: .zero, style: .insetGrouped)
    /// Последняя постановка напоминания. Новое действие отменяет прежнее, чтобы запоздавший
    /// ответ системы не включил напоминание, которое пользователь уже выключил.
    private var reminderTask: Task<Void, Never>?

    init(environment: AppEnvironment) {
        self.environment = environment
        super.init(nibName: nil, bundle: nil)
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) {
        fatalError("Экран создаётся только в коде")
    }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .systemGroupedBackground
        setUpTableView()
    }

    override func viewWillAppear(_ animated: Bool) {
        super.viewWillAppear(animated)
        // Имя в профиле или текущий путь могли поменяться на других экранах.
        tableView.reloadData()
    }

    // MARK: - Структура таблицы

    private var sections: [Section] {
        let reminderRows: [Row] = environment.settings.isReminderEnabled
            ? [.reminder, .reminderTime]
            : [.reminder]
        return [
            Section(title: nil, footer: nil, rows: [.profile]),
            Section(title: L("Обучение"), footer: nil, rows: [.newPath, .resetPath]),
            Section(
                title: L("Напоминания"),
                footer: L("Ежедневное уведомление, чтобы не пропускать занятия."),
                rows: reminderRows
            ),
            Section(
                title: L("Приложение"),
                footer: L("Курсы и уроки приходят с сервера на русском языке."),
                rows: [.language, .appearance, .haptics]
            ),
            Section(title: L("О приложении"), footer: nil, rows: [.version, .developer])
        ]
    }

    private func setUpTableView() {
        tableView.dataSource = self
        tableView.delegate = self
        tableView.register(
            ProfileSummaryCell.self,
            forCellReuseIdentifier: ProfileSummaryCell.reuseIdentifier
        )
        tableView.register(UITableViewCell.self, forCellReuseIdentifier: Self.valueCellIdentifier)
        tableView.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(tableView)

        NSLayoutConstraint.activate([
            tableView.topAnchor.constraint(equalTo: view.topAnchor),
            tableView.bottomAnchor.constraint(equalTo: view.bottomAnchor),
            tableView.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            tableView.trailingAnchor.constraint(equalTo: view.trailingAnchor)
        ])
    }

    // MARK: - Действия

    private func openProfile() {
        let profile = ProfileViewController(environment: environment)
        navigationController?.pushViewController(profile, animated: true)
    }

    private func openDeveloperSettings() {
        let developer = DeveloperSettingsViewController(environment: environment)
        navigationController?.pushViewController(developer, animated: true)
    }

    private func openDirections() {
        tabBarController?.selectedIndex = RootTabBarController.directionsTabIndex
    }

    private func confirmResetPath() {
        let alert = UIAlertController(
            title: L("Сбросить текущий маршрут?"),
            message: L("Он исчезнет с вкладки «Мой маршрут». Новый можно создать в любой момент."),
            preferredStyle: .actionSheet
        )
        alert.addAction(
            UIAlertAction(title: L("Сбросить"), style: .destructive) { [weak self] _ in
                self?.environment.settings.currentPathID = nil
                self?.environment.haptics.warning()
                self?.tableView.reloadData()
            }
        )
        alert.addAction(UIAlertAction(title: L("Отмена"), style: .cancel))
        present(alert, animated: true)
    }

    private func setReminderEnabled(_ isEnabled: Bool) {
        reminderTask?.cancel()
        guard isEnabled else {
            StudyReminder.cancel()
            environment.settings.isReminderEnabled = false
            reloadReminderSection()
            return
        }
        scheduleReminder(at: environment.settings.reminderTime)
    }

    private func changeReminderTime(to date: Date) {
        let time = Calendar.current.dateComponents([.hour, .minute], from: date)
        environment.settings.reminderTime = time
        reminderTask?.cancel()
        scheduleReminder(at: time)
    }

    private func scheduleReminder(at time: DateComponents) {
        reminderTask = Task { [weak self] in
            var failure: Error?
            do {
                try await StudyReminder.schedule(at: time)
            } catch {
                failure = error
            }
            guard let self else { return }
            if Task.isCancelled {
                // Пока система отвечала, пользователь выключил напоминание: убираем его.
                if !environment.settings.isReminderEnabled {
                    StudyReminder.cancel()
                }
                return
            }
            environment.settings.isReminderEnabled = failure == nil
            if let failure {
                presentError(failure)
            }
            reloadReminderSection()
        }
    }

    /// Новый язык применяется сразу: `SceneDelegate` пересобирает экраны. Напоминание
    /// ставится заново, чтобы его текст был на выбранном языке.
    private func changeLanguage(to language: AppLanguage) {
        guard language != environment.settings.language else { return }
        environment.settings.language = language
        Localization.language = language
        environment.haptics.selectionChanged()
        let settings = environment.settings
        if settings.isReminderEnabled {
            Task {
                do {
                    try await StudyReminder.schedule(at: settings.reminderTime)
                } catch {
                    // Экран уже пересобран, показать алерт негде: напоминание выключаем,
                    // это видно по переключателю в настройках, а причина — в логе.
                    settings.isReminderEnabled = false
                    Self.logger.error(
                        "Не удалось заново поставить напоминание: \(error.localizedDescription)"
                    )
                }
            }
        }
        NotificationCenter.default.post(name: .languageDidChange, object: nil)
    }

    private func changeAppearance(to mode: AppearanceMode) {
        environment.settings.appearance = mode
        view.window?.overrideUserInterfaceStyle = mode.interfaceStyle
        environment.haptics.selectionChanged()
        // Подпись кнопки сменилась, а ширина аксессуара считается при создании строки.
        tableView.reloadData()
    }

    private func reloadReminderSection() {
        guard let index = sections.firstIndex(where: { $0.rows.contains(.reminder) }) else {
            return
        }
        tableView.reloadSections([index], with: .automatic)
    }

    // MARK: - Элементы строк

    private func makeSwitch(
        isOn: Bool,
        label: String,
        onChange: @escaping (Bool) -> Void
    ) -> UISwitch {
        let toggle = UISwitch()
        toggle.onTintColor = Palette.accent
        toggle.isOn = isOn
        toggle.accessibilityLabel = label
        toggle.addAction(
            UIAction { [weak toggle] _ in
                guard let toggle else { return }
                onChange(toggle.isOn)
            },
            for: .valueChanged
        )
        return toggle
    }

    private func makeReminderTimePicker() -> UIDatePicker {
        let picker = UIDatePicker()
        picker.datePickerMode = .time
        picker.preferredDatePickerStyle = .compact
        picker.accessibilityLabel = L("Время напоминания")
        if let date = Calendar.current.date(from: environment.settings.reminderTime) {
            picker.date = date
        }
        picker.sizeToFit()
        picker.addAction(
            UIAction { [weak self, weak picker] _ in
                guard let picker else { return }
                self?.changeReminderTime(to: picker.date)
            },
            for: .valueChanged
        )
        return picker
    }

    private func makeLanguageButton() -> UIButton {
        let current = environment.settings.language
        let actions = AppLanguage.allCases.map { language in
            UIAction(
                title: language.nativeName,
                state: language == current ? .on : .off
            ) { [weak self] _ in
                self?.changeLanguage(to: language)
            }
        }
        var configuration = UIButton.Configuration.plain()
        configuration.title = current.nativeName
        configuration.indicator = .popup
        let button = UIButton(configuration: configuration)
        button.menu = UIMenu(children: actions)
        button.showsMenuAsPrimaryAction = true
        button.changesSelectionAsPrimaryAction = true
        button.accessibilityLabel = L("Язык")
        button.sizeToFit()
        return button
    }

    /// Кнопка-меню с тремя вариантами оформления; выбранный отмечен галочкой.
    private func makeAppearanceButton() -> UIButton {
        let current = environment.settings.appearance
        let actions = AppearanceMode.allCases.map { mode in
            UIAction(title: mode.title, state: mode == current ? .on : .off) { [weak self] _ in
                self?.changeAppearance(to: mode)
            }
        }
        var configuration = UIButton.Configuration.plain()
        configuration.title = current.title
        configuration.indicator = .popup
        let button = UIButton(configuration: configuration)
        button.menu = UIMenu(children: actions)
        button.showsMenuAsPrimaryAction = true
        button.changesSelectionAsPrimaryAction = true
        button.accessibilityLabel = L("Оформление")
        button.sizeToFit()
        return button
    }

    private var appVersionText: String {
        let version = Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString")
        return version as? String ?? "—"
    }
}

// MARK: - Таблица

extension SettingsViewController: UITableViewDataSource, UITableViewDelegate {
    func numberOfSections(in tableView: UITableView) -> Int {
        sections.count
    }

    func tableView(_ tableView: UITableView, numberOfRowsInSection section: Int) -> Int {
        sections[section].rows.count
    }

    func tableView(_ tableView: UITableView, titleForHeaderInSection section: Int) -> String? {
        sections[section].title
    }

    func tableView(_ tableView: UITableView, titleForFooterInSection section: Int) -> String? {
        sections[section].footer
    }

    func tableView(
        _ tableView: UITableView,
        cellForRowAt indexPath: IndexPath
    ) -> UITableViewCell {
        let row = sections[indexPath.section].rows[indexPath.row]
        if row == .profile {
            let cell = tableView.dequeueReusableCell(
                withIdentifier: ProfileSummaryCell.reuseIdentifier,
                for: indexPath
            )
            (cell as? ProfileSummaryCell)?.configure(name: environment.settings.profileName)
            return cell
        }

        let cell = tableView.dequeueReusableCell(
            withIdentifier: Self.valueCellIdentifier,
            for: indexPath
        )
        cell.accessoryView = nil
        cell.accessoryType = .none
        cell.selectionStyle = .none
        var content = UIListContentConfiguration.valueCell()
        content.imageProperties.tintColor = Palette.accent
        configure(row, content: &content, cell: cell)
        cell.contentConfiguration = content
        return cell
    }

    private func configure(
        _ row: Row,
        content: inout UIListContentConfiguration,
        cell: UITableViewCell
    ) {
        switch row {
        case .profile:
            break
        case .newPath:
            content.text = L("Новый маршрут")
            content.image = .symbol(SymbolName.add)
            cell.accessoryType = .disclosureIndicator
            cell.selectionStyle = .default
        case .resetPath:
            content.text = L("Сбросить текущий маршрут")
            content.image = .symbol("arrow.counterclockwise")
            let hasPath = environment.settings.currentPathID != nil
            content.textProperties.color = hasPath ? .systemRed : .tertiaryLabel
            content.imageProperties.tintColor = hasPath ? .systemRed : .tertiaryLabel
            cell.selectionStyle = hasPath ? .default : .none
        case .reminder:
            content.text = L("Напоминать о занятиях")
            content.image = .symbol("bell")
            cell.accessoryView = makeSwitch(
                isOn: environment.settings.isReminderEnabled,
                label: L("Напоминать о занятиях")
            ) { [weak self] isOn in
                self?.setReminderEnabled(isOn)
            }
        case .reminderTime:
            content.text = L("Время")
            content.image = .symbol("clock")
            cell.accessoryView = makeReminderTimePicker()
        case .language:
            content.text = L("Язык")
            content.image = .symbol("globe")
            cell.accessoryView = makeLanguageButton()
        case .appearance:
            content.text = L("Оформление")
            content.image = .symbol("circle.lefthalf.filled")
            cell.accessoryView = makeAppearanceButton()
        case .haptics:
            content.text = L("Тактильный отклик")
            content.image = .symbol("hand.tap")
            cell.accessoryView = makeSwitch(
                isOn: environment.settings.isHapticsEnabled,
                label: L("Тактильный отклик")
            ) { [weak self] isOn in
                self?.environment.settings.isHapticsEnabled = isOn
                self?.environment.haptics.selectionChanged()
            }
        case .version:
            content.text = L("Версия")
            content.secondaryText = appVersionText
            content.image = .symbol(SymbolName.info)
        case .developer:
            content.text = L("Для разработчиков")
            content.image = .symbol("hammer")
            cell.accessoryType = .disclosureIndicator
            cell.selectionStyle = .default
        }
    }

    func tableView(_ tableView: UITableView, didSelectRowAt indexPath: IndexPath) {
        tableView.deselectRow(at: indexPath, animated: true)
        switch sections[indexPath.section].rows[indexPath.row] {
        case .profile:
            openProfile()
        case .newPath:
            openDirections()
        case .resetPath:
            if environment.settings.currentPathID != nil {
                confirmResetPath()
            }
        case .developer:
            openDeveloperSettings()
        case .reminder, .reminderTime, .language, .appearance, .haptics, .version:
            break
        }
    }
}

extension AppearanceMode {
    var title: String {
        switch self {
        case .system:
            return L("Как в системе")
        case .light:
            return L("Светлое")
        case .dark:
            return L("Тёмное")
        }
    }
}
