# Лабораторна робота №10
## Автоматизація перевірок безпеки програмного забезпечення

### Використані інструменти
- Git та GitHub — контроль версій.
- Semgrep — статичний аналіз коду (SAST).
- pip-audit — перевірка залежностей Python.
- Gitleaks — пошук конфіденційних даних та секретів.
- Docker — контейнеризація.
- OWASP ZAP — динамічний аналіз безпеки (DAST).
- GitHub Actions — автоматизація перевірок CI/CD.

### Автоматизовані перевірки

GitHub Actions виконує чотири перевірки:
1. Semgrep SAST.
2. Dependency Audit.
3. Gitleaks Secret Detection.
4. OWASP ZAP DAST.

### Умови запуску

Workflow запускається автоматично при:
- Push до гілки main.
- Pull Request до гілки main.
- Ручному запуску через GitHub Actions.

### Локальні команди

Перевірка залежностей:
pip-audit -r requirements.txt

Статичний аналіз:
semgrep scan --config auto .

Пошук секретів:
gitleaks detect --source . --redact

### Результати

Автоматизовані перевірки GitHub Actions успішно завершені.
Звіт OWASP ZAP містить результати динамічного сканування
навчального вебзастосунку Juice Shop.
