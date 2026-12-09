# Как выложить TENTALE OS на GitHub без консоли

## 1. Открой готовый репозиторий

1. В Проводнике щёлкни правой кнопкой по `tentale-os.zip` и выбери **Извлечь всё**.
2. Запусти GitHub Desktop и войди в аккаунт GitHub. [Скачать GitHub Desktop](https://github.com/apps/desktop)
3. Нажми **File → Add local repository… → Choose…**. Выбери распакованную папку `tentale-os`, в которой лежат `README.md` и `tentale_os.py`, затем нажми **Add repository**. Git уже инициализирован. Выбирай саму папку проекта, на один уровень глубже папки, если Проводник создал внешнюю папку с таким же названием. [Инструкция GitHub по добавлению локального репозитория](https://docs.github.com/en/desktop/adding-and-cloning-repositories/adding-a-repository-from-your-local-computer-to-github-desktop?platform=windows)

## 2. Сделай первый коммит

1. Открой вкладку **Changes**. В ней должны быть `tentale_os.py`, `README.md`, `requirements.txt`, `.gitignore` и `GITHUB-DESKTOP.md`. Личные задачи, настройки и папку `.venv` исключает `.gitignore`.
2. В поле **Summary** напиши `Initial TENTALE OS project`.
3. Нажми **Commit to main**. На вкладке **History** появится первый коммит с твоим авторством из настроек GitHub Desktop.

## 3. Опубликуй на GitHub

1. Нажми **Publish repository** в верхней панели. В поле **Name** оставь `tentale-os` или впиши свободное имя в своём аккаунте.
2. В поле **Description** можно написать `Терминальный ежедневник для Windows на PyQt6`. Для публикации в личном аккаунте оставь **Organization → None**, если поле отображается.
3. Оставь галочку **Keep this code private**, если хочешь репозиторий только для себя и приглашённых. Для публичного проекта сними галочку после выбора лицензии с учётом условий PyQt6, указанных в README.
4. Нажми **Publish repository**. Затем открой **Repository → View on GitHub** и проверь, что в ветке `main` видны файлы проекта, а на главной странице отображается README. [Инструкция GitHub по первой публикации](https://docs.github.com/en/desktop/overview/creating-your-first-repository-using-github-desktop#part-4-publishing-your-repository-to-github)

## Как отправлять следующие изменения

Редактируй файлы в той же папке. В GitHub Desktop открой **Changes**, дай коммиту короткое название, нажми **Commit to main**, затем **Push origin**. Гайд по установке зависимостей и запуску приложения лежит в `README.md`.
