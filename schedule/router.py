from robyn import SubRouter

# единственный роутер расписания; creat.py и handlers.py регистрируют на нём маршруты
schedule = SubRouter(prefix="/schedule")