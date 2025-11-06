import pygame
import sqlite3
from datetime import datetime
import math

# ---------- DatabaseManager ---------- #

class DatabaseManager:
    def __init__(self, db_name="business_app.db"):
        self.conn = sqlite3.connect(db_name)
        self.create_tables()

    def create_tables(self):
        c = self.conn.cursor()

        c.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS cashflow (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                entry_date TEXT NOT NULL,
                amount REAL NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(user_id)
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                entry_date TEXT NOT NULL,
                amount REAL NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(user_id)
            )
        """)
        c.execute("""
                    CREATE TABLE IF NOT EXISTS items (
                        id            INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id       INTEGER NOT NULL,
                        item_name     TEXT NOT NULL,
                        wholesale     REAL NOT NULL,
                        sales         REAL NOT NULL,
                        FOREIGN KEY(user_id) REFERENCES users(user_id)
                    )
                """)
        self.conn.commit()

    def add_user(self, username, password):
        c = self.conn.cursor()
        try:
            c.execute("INSERT INTO users(username, password) VALUES(?,?)", (username, password))
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False

    def update_entry(self, table, row_id, entry_date, amount):
        c = self.conn.cursor()
        c.execute(f"UPDATE {table} SET entry_date=?, amount=? WHERE id=?",
                  (entry_date, amount, row_id))
        self.conn.commit()

    def delete_entry(self, table, row_id):
        c = self.conn.cursor()
        c.execute(f"DELETE FROM {table} WHERE id=?", (row_id,))
        self.conn.commit()

    def add_item(self, user_id, name, wholesale, sales):
        c = self.conn.cursor()
        c.execute("INSERT INTO items(user_id,item_name,wholesale,sales) VALUES(?,?,?,?)",
                  (user_id, name, wholesale, sales))
        self.conn.commit()

    def get_items(self, user_id):
        c = self.conn.cursor()
        c.execute("SELECT item_name, wholesale, sales FROM items WHERE user_id=?", (user_id,))
        return c.fetchall()

    def authenticate_user(self, username, password):
        c = self.conn.cursor()
        c.execute("SELECT user_id FROM users WHERE username=? AND password=?", (username, password))
        row = c.fetchone()
        return row[0] if row else None

    def get_entries(self, table, user_id):
        c = self.conn.cursor()
        c.execute(f"SELECT id, entry_date, amount FROM {table} WHERE user_id=?", (user_id,))
        return c.fetchall()

    def set_entry(self, table, user_id, entry_date, amount):
        c = self.conn.cursor()
        c.execute(f"INSERT INTO {table}(user_id, entry_date, amount) VALUES(?,?,?)",
                  (user_id, entry_date, amount))
        self.conn.commit()

# ---------- AuthManager ---------- #

class AuthManager:
    MAX_LOGIN_ATTEMPTS = 3

    def __init__(self, db):
        self.db = db
        self.logged_in_user = None
        self.login_attempts = 0

    def login(self, username, password):
        if self.login_attempts >= self.MAX_LOGIN_ATTEMPTS:
            return "Too many login attempts."
        user_id = self.db.authenticate_user(username, password)
        if user_id:
            self.logged_in_user = {"username": username, "user_id": user_id}
            self.login_attempts = 0
            return True
        self.login_attempts += 1
        return False

    def logout(self):
        self.logged_in_user = None
        self.login_attempts = 0

# ---------- Dashboard ---------- #
class Dashboard:
    def __init__(self, db, auth):
        self.db = db
        self.auth = auth
        self.summary = {"Total CashFlow":0, "Total Expenses":0, "Profit":0}

    def update(self):
        uid = self.auth.logged_in_user['user_id']
        cf = self.db.get_entries("cashflow", uid)
        exp = self.db.get_entries("expenses", uid)
        total_cf = sum(amount for (_id, _date, amount) in cf)
        total_exp = sum(amount for (_id, _date, amount) in exp)
        self.summary["Total CashFlow"] = total_cf
        self.summary["Total Expenses"] = total_exp
        self.summary["Profit"] = total_cf - total_exp
        self.cashflow_entries = cf
        self.expenses_entries = exp

# - - - - Item Manager ------ #

class ItemManager:
    def __init__(self, db, auth):
        self.db   = db
        self.auth = auth
        self.items = []

    def refresh(self):
        uid = self.auth.logged_in_user["user_id"]
        self.items = self.db.get_items(uid)

    def add_item(self, name, wholesale_txt, sales_txt):
        if not name.strip():
            return "Item name required"
        try:
            wholesale = float(wholesale_txt)
            sales     = float(sales_txt)
        except ValueError:
            return "Prices must be numbers"
        if wholesale < 0 or sales < 0:
            return "Prices cannot be negative"
        uid = self.auth.logged_in_user["user_id"]
        self.db.add_item(uid, name.strip(), wholesale, sales)
        self.refresh()
        return "ok"

# ---------- EntryEditor ---------- #
class EntryEditor:
    def __init__(self, db, auth):
        self.db = db
        self.auth = auth
        self.mode = None
        self.selected_id = None
        self.date_buf = ""
        self.amount_buf = ""

    def select_row(self, mode, row_id, entry_date, amount):
        self.mode = mode
        self.selected_id = row_id
        self.date_buf = entry_date
        self.amount_buf = str(amount)

    def apply_changes(self):
        if self.selected_id is None:
            return "No row chosen"
        try:
            amt = float(self.amount_buf)
            dt = datetime.strptime(self.date_buf, "%d-%m-%Y").strftime("%Y-%m-%d")
        except ValueError:
            return "Invalid date or amount"
        except ValueError:
            return "Invalid date or amount"
        if amt < 0:
            return "Amount cannot be negative"
        self.db.update_entry(self.mode, self.selected_id, dt, amt)
        self.clear()
        return "OK"

    def delete_selected(self):
        if self.selected_id is None:
            return "Nothing selected"
        self.db.delete_entry(self.mode, self.selected_id)
        self.clear()
        return "OK"

    def clear(self):
        self.mode = None
        self.selected_id = None
        self.date_buf = ""
        self.amount_buf = ""

# ---------- MonthlySummaryManager ---------- #

class MonthlySummaryManager:
    def __init__(self, db, auth):
        self.db = db
        self.auth = auth

    def get_monthly_summary(self, year):
        result = [{"month": i, "cashflow": 0.0, "expenses": 0.0, "profit": 0.0} for i in range(1, 13)]
        uid = self.auth.logged_in_user["user_id"]
        cf_entries = self.db.get_entries("cashflow", uid)
        ex_entries = self.db.get_entries("expenses", uid)
        for _id, iso_date, amt in cf_entries:
            month = int(iso_date[5:7])
            result[month - 1]["cashflow"] += amt
        for _id, iso_date, amt in ex_entries:
            month = int(iso_date[5:7])
            result[month - 1]["expenses"] += amt
        for bucket in result:
            bucket["profit"] = bucket["cashflow"] - bucket["expenses"]
        return result


# ---------- GraphManager ---------- #

class GraphManager:
    def __init__(self, aggregator, chart_area):
        self.aggregator = aggregator
        self.chart_area = chart_area
        self.bar_width  = 20
        self.spacing    = 10
        self.axis_colour = (0,0,0)
        self.grid_colour = (200,200,200)
        self.colours     = {
            "cashflow": (0,128,255),
            "expenses": (255,80,80),
            "profit":   (80,200,80)
        }
        self.font = pygame.font.SysFont(None,16)

    def render_monthly_bars(self, surface, year, series_list):
        data = self.aggregator.get_monthly_summary(year)
        x0,y0,w,h = self.chart_area

        pygame.draw.line(surface, self.axis_colour, (x0,y0),      (x0,y0+h),2)
        pygame.draw.line(surface, self.axis_colour, (x0,y0+h),    (x0+w,y0+h),2)

        max_val = max(bucket[s] for bucket in data for s in series_list)
        tick = 2000
        top  = max(tick, math.ceil(max_val/tick)*tick)
        n_ticks = top//tick
        for i in range(n_ticks+1):
            yy = y0+h - (i*tick/top)*h
            pygame.draw.line(surface, self.grid_colour, (x0,yy),(x0+w,yy),1)
            lbl = self.font.render(f"£{i*tick}",True,self.axis_colour)
            surface.blit(lbl, (x0 - lbl.get_width()-5, yy - lbl.get_height()/2))

        slot_w = w/12

        for mi, bucket in enumerate(data):
            slot_x = x0 + mi*slot_w
            group_w = len(series_list)*self.bar_width + (len(series_list)-1)*self.spacing
            start_x = slot_x + (slot_w - group_w)/2

            for si, name in enumerate(series_list):
                val = bucket[name]
                bar_h = (val/top)*h
                bx = start_x + si*(self.bar_width+self.spacing)
                by = y0 + h - bar_h
                pygame.draw.rect(surface, self.colours[name], (bx, by, self.bar_width, bar_h))

            m_lbl = self.font.render(str(mi+1),True,self.axis_colour)
            mx = slot_x + (slot_w - m_lbl.get_width())/2
            surface.blit(m_lbl,(mx, y0+h+4))

# ---------- UIManager --------- #

class UIManager:
    def __init__(self, db, auth, dash):
        pygame.font.init()
        self.db = db
        self.auth = auth
        self.dash = dash
        self.screen = "login"
        self.font = pygame.font.SysFont(None, 32)
        self.logo = pygame.image.load("logo.png")
        self.logo = pygame.transform.scale(self.logo, (300, 100))
        self.item_mgr = ItemManager(db, auth)
        self.editor = EntryEditor(db, auth)
        self.monthly = MonthlySummaryManager(db, auth)
        self.graph_mgr = GraphManager(self.monthly, pygame.Rect(50, 400, 600, 150))
        self.item_name_inp = ""
        self.wholesale_inp = ""
        self.sales_inp = ""
        self.active_item_field = "name"

        self.username = ""; self.password = ""; self.active_login = "username"; self.error_msg = ""
        self.amount_input = ""; self.date_input = datetime.today().strftime("%Y-%m-%d")
        self.active_field = "amount"

        self.btn_login = pygame.Rect(520,450,160,40)
        self.btn_cashflow = pygame.Rect(100,550,140,40)
        self.btn_expenses = pygame.Rect(260,550,140,40)
        self.btn_reports = pygame.Rect(420,550,140,40)
        self.btn_items = pygame.Rect(580, 550, 140, 40)
        self.name_rect = pygame.Rect(50, 110, 200, 30)
        self.wholesale_rect = pygame.Rect(300, 110, 200, 30)
        self.sales_rect = pygame.Rect(550, 110, 200, 30)
        self.btn_logout = pygame.Rect(740,550,140,40)
        self.btn_back = pygame.Rect(50,50,100,30)
        self.btn_save_edit = pygame.Rect(400, 120, 80, 30)

    def draw_text(self,surf,text,pos,colour=(0,0,0)):
        surf.blit(self.font.render(text,True,colour),pos)

    def render_login(self,surf):
        surf.fill((240, 240, 240))
        logo_x = (surf.get_width() - self.logo.get_width()) // 2
        surf.blit(self.logo, (logo_x, 50))
        cx = surf.get_width()//2

        self.draw_text(surf,"Username:",(cx-200,300)); uname_rect=pygame.Rect(cx-80,300,200,30)
        self.draw_text(surf,"Password:",(cx-200,350)); pwd_rect=pygame.Rect(cx-80,350,200,30)

        pygame.draw.rect(surf,(255,255,255),uname_rect);
        pygame.draw.rect(surf,(0,0,0),uname_rect,2 if self.active_login=="username" else 1)
        pygame.draw.rect(surf,(255,255,255),pwd_rect);
        pygame.draw.rect(surf,(0,0,0),pwd_rect,2 if self.active_login=="password" else 1)

        self.draw_text(surf,self.username,(uname_rect.x+5,uname_rect.y+5))
        self.draw_text(surf,"*"*len(self.password),(pwd_rect.x+5,pwd_rect.y+5))

        pygame.draw.rect(surf,(0,128,255),self.btn_login); self.draw_text(surf,"Login",
                                                                          (self.btn_login.x+45,self.btn_login.y+8),(255,255,255))
        if self.error_msg: self.draw_text(surf,self.error_msg,(cx-150,500),(255,0,0))

    def render_dashboard(self,surf):
        surf.fill((240, 240, 240))
        self.dash.update()
        self.graph_mgr.chart_area.y = 350
        year = datetime.today().year
        self.graph_mgr.render_monthly_bars(surf, year, ["cashflow", "expenses", "profit"])

        y=100
        for k,v in self.dash.summary.items():
            self.draw_text(surf,f"{k}: £{v}",(50,y)); y+=50
        for btn,txt in [(self.btn_cashflow,"Cashflow"),(self.btn_expenses,"Expenses"),
                        (self.btn_reports,"Reports"),(self.btn_items,   "Items"),(self.btn_logout,"Logout")]:
            pygame.draw.rect(surf,(200,200,255),btn); self.draw_text(surf,txt,(btn.x+10,btn.y+8))

    def render_entry(self,surf,mode):
        surf.fill((240,240,240))
        title="Enter Cashflow" if mode=="cashflow" else "Enter Expenses"
        self.draw_text(surf,title,(50,100))
        date_rect=pygame.Rect(50,150,200,30); amt_rect=pygame.Rect(300,150,200,30)
        self.draw_text(surf,"Date (DD-MM-YYYY):",(50,120)); pygame.draw.rect(surf,(255,255,255),date_rect);
        pygame.draw.rect(surf,(0,0,0),date_rect,2 if self.active_field=="date" else 1)

        self.draw_text(surf,self.date_input,(date_rect.x+5,date_rect.y+5))
        self.draw_text(surf,"Amount:",(300,120)); pygame.draw.rect(surf,(255,255,255),amt_rect);
        pygame.draw.rect(surf,(0,0,0),amt_rect,2 if self.active_field=="amount" else 1)

        self.draw_text(surf,self.amount_input,(amt_rect.x+5,amt_rect.y+5))

        year = datetime.today().year
        self.graph_mgr.render_monthly_bars(surf, year,[mode])
        pygame.draw.rect(surf, (180, 180, 180), self.btn_back)
        self.draw_text(surf, "Back", (self.btn_back.x + 10, self.btn_back.y + 5))

    def render_reports(self,surf):
        surf.fill((240, 240, 240))
        self.dash.update()
        y = 100

        self.draw_text(surf, "Cashflow Entries:", (50, y))
        y += 30
        for row_id, date_txt, amt in self.dash.cashflow_entries:
            self.draw_text(surf, f"{date_txt}: £{amt}", (50, y))
            edit_btn = pygame.Rect(400, y, 50, 20)
            pygame.draw.rect(surf, (0, 128, 0), edit_btn)
            self.draw_text(surf, "Edit", (edit_btn.x + 5, edit_btn.y))
            del_btn = pygame.Rect(460, y, 50, 20)
            pygame.draw.rect(surf, (128, 0, 0), del_btn)
            self.draw_text(surf, "Del", (del_btn.x + 5, del_btn.y))
            y += 30

        y += 10
        self.draw_text(surf, "Expenses Entries:", (50, y))
        y += 30
        for row_id, date_txt, amt in self.dash.expenses_entries:
            self.draw_text(surf, f"{date_txt}: £{amt}", (50, y))
            edit_btn = pygame.Rect(400, y, 50, 20)
            pygame.draw.rect(surf, (0, 128, 0), edit_btn)
            self.draw_text(surf, "Edit", (edit_btn.x + 5, edit_btn.y))
            del_btn = pygame.Rect(460, y, 50, 20)
            pygame.draw.rect(surf, (128, 0, 0), del_btn)
            self.draw_text(surf, "Del", (del_btn.x + 5, del_btn.y))
            y += 30

        pygame.draw.rect(surf, (180, 180, 180), self.btn_back)
        self.draw_text(surf, "Back", (self.btn_back.x + 10, self.btn_back.y + 5))

    def handle_click(self,pos):
        if self.screen == "items":
            if self.name_rect.collidepoint(pos):
                self.active_item_field = "name"
            elif self.wholesale_rect.collidepoint(pos):
                self.active_item_field = "wholesale"
            elif self.sales_rect.collidepoint(pos):
                self.active_item_field = "sales"
            elif self.btn_back.collidepoint(pos):
                self.screen = "dashboard"
            return
        if self.screen == "reports":
            if self.btn_back.collidepoint(pos):
                self.screen = "dashboard"
                return
            self.handle_reports_click(pos)
            return

        if self.screen == "entry_edit":
            date_r = pygame.Rect(50, 120, 200, 30)
            amt_r = pygame.Rect(300, 120, 200, 30)
            if self.btn_save_edit.collidepoint(pos):
                result = self.editor.apply_changes()
                if result == "OK":
                    self.screen = "reports"
                    self.error_msg = ""
                else:
                    self.error_msg = result
                return

            if self.btn_back.collidepoint(pos):
                self.screen = "reports"
                return

            if date_r.collidepoint(pos):
                self.active_field = "date_edit"
            elif amt_r.collidepoint(pos):
                self.active_field = "amount_edit"
            return

        if self.screen=="login":
            cx=pygame.display.get_surface().get_width()//2
            if pygame.Rect(cx-80,300,200,30).collidepoint(pos): self.active_login="username"
            elif pygame.Rect(cx-80,350,200,30).collidepoint(pos): self.active_login="password"
            elif self.btn_login.collidepoint(pos): self.try_login()
            elif self.screen == "dashboard":
                if self.btn_cashflow.collidepoint(pos):
                    self.reset_entry("cashflow")
                elif self.btn_expenses.collidepoint(pos):
                    self.reset_entry("expenses")
        elif self.screen=="dashboard":
            if self.btn_cashflow.collidepoint(pos):
                self.reset_entry("cashflow")
            elif self.btn_expenses.collidepoint(pos):
                self.reset_entry("expenses")
            elif self.btn_reports.collidepoint(pos):
                self.screen = "reports"
            elif self.btn_items.collidepoint(pos):
                self.item_mgr.refresh()
                self.screen = "items"
                self.item_name_inp = ""
                self.wholesale_inp = ""
                self.sales_inp = ""
                self.active_item_field = "name"
            elif self.btn_logout.collidepoint(pos):
                self.auth.logout()
                self.username = ""
                self.password = ""
                self.active_login = "username"
                self.error_msg = ""
                self.screen = "login"
        elif self.screen in ["cashflow","expenses","reports"]:
            if self.btn_back.collidepoint(pos): self.screen="dashboard"
            elif self.screen in ["cashflow","expenses"]:
                if pygame.Rect(50,150,200,30).collidepoint(pos): self.active_field="date"
                elif pygame.Rect(300,150,200,30).collidepoint(pos): self.active_field="amount"

    def handle_key(self,key):
        if self.screen == "items":
            self.handle_items_key(key)
            return
        if self.screen == "entry_edit":
            if key == pygame.K_BACKSPACE:
                if self.active_field == "date_edit":
                    self.editor.date_buf = self.editor.date_buf[:-1]
                elif self.active_field == "amount_edit":
                    self.editor.amount_buf = self.editor.amount_buf[:-1]
                return
            if key <= 127:
                ch = chr(key)
                if self.active_field == "date_edit" and (ch.isdigit() or ch == "-"):
                    self.editor.date_buf += ch
                elif self.active_field == "amount_edit" and (ch.isdigit() or ch == "."):
                    self.editor.amount_buf += ch
                return
        if self.screen=="login":
            if key==pygame.K_BACKSPACE:
                if self.active_login=="username": self.username=self.username[:-1]
                else: self.password=self.password[:-1]
            elif key<=127:
                ch=chr(key)
                if self.active_login=="username": self.username+=ch
                else: self.password+=ch
        if self.screen in ["cashflow","expenses"]:
            if key==pygame.K_BACKSPACE:
                if self.active_field == "amount":
                    self.amount_input = self.amount_input[:-1]
                else:
                    self.date_input = self.date_input[:-1]
            elif key==pygame.K_RETURN:
                try:
                    amt=float(self.amount_input)
                    dt = datetime.strptime(self.date_input, "%d-%m-%Y").strftime("%Y-%m-%d")
                    tbl = "cashflow" if self.screen == "cashflow" else "expenses"
                    uid = self.auth.logged_in_user["user_id"]
                    self.db.set_entry(tbl, uid, dt, amt)
                    self.screen = "dashboard"
                except Exception:
                    pass
                    tbl="cashflow" if self.screen=="cashflow" else "expenses"
                    uid=self.auth.logged_in_user["user_id"]
                    self.db.set_entry(tbl,uid,dt,amt)
                    self.screen="dashboard"
                except Exception as e:
                    pass
            elif key<=127:
                ch = chr(key)
                if self.active_field == "amount" and (ch.isdigit() or ch == "."):
                    self.amount_input += ch
                elif self.active_field == "date" and (ch.isdigit() or ch == "-"):
                    self.date_input += ch

    def try_login(self):
        res=self.auth.login(self.username,self.password)
        if res==True: self.screen="dashboard"; self.error_msg=""
        elif res==False: self.error_msg="Invalid login"
        else: self.error_msg=res

    def reset_entry(self, mode):
        self.screen = mode
        self.amount_input = ""
        self.date_input = datetime.today().strftime("%d-%m-%Y")
        self.active_field = "date"

    def render_items_screen(self, surf):
        surf.fill((240, 240, 240))
        self.draw_text(surf, "Products", (50, 60))
        name_r = pygame.Rect(50, 110, 220, 30)
        w_r = pygame.Rect(300, 110, 120, 30)
        s_r = pygame.Rect(550, 110, 120, 30)
        pygame.draw.rect(surf, (255, 255, 255), name_r)
        pygame.draw.rect(surf, (0, 0, 0), name_r, 2 if self.active_item_field == "name" else 1)
        pygame.draw.rect(surf, (255, 255, 255), w_r)
        pygame.draw.rect(surf, (0, 0, 0), w_r, 2 if self.active_item_field == "wholesale" else 1)
        pygame.draw.rect(surf, (255, 255, 255), s_r)
        pygame.draw.rect(surf, (0, 0, 0), s_r, 2 if self.active_item_field == "sales" else 1)
        self.draw_text(surf, "Item name", (name_r.x, name_r.y - 25))
        self.draw_text(surf, "Wholesale price", (w_r.x, w_r.y - 25))
        self.draw_text(surf, "Sale price", (s_r.x, s_r.y - 25))
        pygame.draw.rect(surf, (255, 255, 255), name_r)
        pygame.draw.rect(surf, (0, 0, 0), name_r, 2 if self.active_item_field == "name" else 1)
        pygame.draw.rect(surf, (255, 255, 255), w_r)
        pygame.draw.rect(surf, (0, 0, 0), w_r, 2 if self.active_item_field == "wholesale" else 1)
        pygame.draw.rect(surf, (255, 255, 255), s_r)
        pygame.draw.rect(surf, (0, 0, 0), s_r, 2 if self.active_item_field == "sales" else 1)
        self.draw_text(surf, self.item_name_inp, (name_r.x + 5, name_r.y + 5))
        self.draw_text(surf, self.wholesale_inp, (w_r.x + 5, w_r.y + 5))
        self.draw_text(surf, self.sales_inp, (s_r.x + 5, s_r.y + 5))

        y = 210

        for n, w, s in self.item_mgr.items:
            self.draw_text(surf, n, (50, y))
            self.draw_text(surf, f"£{w}", (290, y))
            self.draw_text(surf, f"£{s}", (430, y))
            y += 30
        pygame.draw.rect(surf, (180, 180, 180), self.btn_back)
        pygame.draw.rect(surf,(180,180,180),self.btn_back); self.draw_text(surf,"Back",
                                                                           (self.btn_back.x+10,self.btn_back.y+5))

    def handle_items_key(self, key):
        if key == pygame.K_BACKSPACE:
            if   self.active_item_field == "name":
                self.item_name_inp = self.item_name_inp[:-1]
            elif self.active_item_field == "wholesale":
                self.wholesale_inp = self.wholesale_inp[:-1]
            else:
                self.sales_inp     = self.sales_inp[:-1]

        elif key == pygame.K_RETURN:
            result = self.item_mgr.add_item(
                self.item_name_inp,
                self.wholesale_inp,
                self.sales_inp
            )
            if result == "ok":
                self.item_name_inp    = ""
                self.wholesale_inp    = ""
                self.sales_inp        = ""
                self.active_item_field = "name"
            else:
                self.error_msg = result

        elif key <= 127:
            ch = chr(key)
            if self.active_item_field == "name":
                self.item_name_inp += ch
            elif self.active_item_field == "wholesale" and (ch.isdigit() or ch == "."):
                self.wholesale_inp += ch
            elif self.active_item_field == "sales" and (ch.isdigit() or ch == "."):
                self.sales_inp     += ch

    def navigate_to_items_screen(self, pos):
        if self.btn_items.collidepoint(pos):
            self.item_mgr.refresh()
            self.screen = "items"
            self.item_name_inp = ""
            self.wholesale_inp = ""
            self.sales_inp = ""
            self.active_item_field = "name"

    def render_entry_edit(self, surf):
        surf.fill((240, 240, 240))
        self.draw_text(surf, f"Edit {self.editor.mode.title()} Entry", (50, 60))
        date_rect = pygame.Rect(50, 120, 200, 30)
        pygame.draw.rect(surf, (255, 255, 255), date_rect)
        pygame.draw.rect(surf, (0, 0, 0), date_rect, 2)
        self.draw_text(surf, self.editor.date_buf, (date_rect.x + 5, date_rect.y + 5))

        amt_rect = pygame.Rect(300, 120, 200, 30)
        pygame.draw.rect(surf, (255, 255, 255), amt_rect)
        pygame.draw.rect(surf, (0, 0, 0), amt_rect, 2)
        self.draw_text(surf, self.editor.amount_buf, (amt_rect.x + 5, amt_rect.y + 5))

        pygame.draw.rect(surf, (0, 128, 0), self.btn_save_edit)
        self.draw_text(surf, "Save", (self.btn_save_edit.x + 5, self.btn_save_edit.y + 5), (255, 255, 255))
        pygame.draw.rect(surf, (180, 180, 180), self.btn_back)
        self.draw_text(surf, "Cancel", (self.btn_back.x + 10, self.btn_back.y + 5))


    def handle_reports_click(self, pos):
        y = 130
        for row_id, date_txt, amt in self.dash.cashflow_entries:
            edit_btn = pygame.Rect(400, y, 50, 20)
            del_btn = pygame.Rect(460, y, 50, 20)
            if edit_btn.collidepoint(pos):
                self.editor.select_row("cashflow", row_id, date_txt, amt)
                self.screen = "entry_edit"
                return
            if del_btn.collidepoint(pos):
                self.editor.select_row("cashflow", row_id, date_txt, amt)
                self.editor.delete_selected()
                return
            y += 30

        y = 100 + 30 + 30 * len(self.dash.cashflow_entries) + 10 + 30
        for row_id, date_txt, amt in self.dash.expenses_entries:
            edit_btn = pygame.Rect(400, y, 50, 20)
            del_btn = pygame.Rect(460, y, 50, 20)
            if edit_btn.collidepoint(pos):
                self.editor.select_row("expenses", row_id, date_txt, amt)
                self.screen = "entry_edit"
                return
            if del_btn.collidepoint(pos):
                self.editor.select_row("expenses", row_id, date_txt, amt)
                self.editor.delete_selected()
                return
            y += 30
# ---------- Main Program ---------- #
pygame.init()
screen=pygame.display.set_mode((1200,800))
pygame.display.set_caption("Business Organiser App")
clock=pygame.time.Clock()
db=DatabaseManager()
auth=AuthManager(db)

for u,p in [("thouhid","tkm658"),("Ayub","Ayub3456"),("Nadhir","Man0923"),("Jigar","Ji478")]:
    db.add_user(u,p)
dash=Dashboard(db,auth)
ui=UIManager(db,auth,dash)

running=True
while running:
    clock.tick(30)
    for ev in pygame.event.get():
        if ev.type==pygame.QUIT: running=False
        elif ev.type==pygame.MOUSEBUTTONDOWN: ui.handle_click(ev.pos)
        elif ev.type==pygame.KEYDOWN: ui.handle_key(ev.key)

    if ui.screen=="login": ui.render_login(screen)
    elif ui.screen=="dashboard": ui.render_dashboard(screen)
    elif ui.screen=="cashflow": ui.render_entry(screen,"cashflow")
    elif ui.screen=="expenses": ui.render_entry(screen,"expenses")
    elif ui.screen=="reports": ui.render_reports(screen)
    elif ui.screen == "items": ui.render_items_screen(screen)
    elif ui.screen == "entry_edit": ui.render_entry_edit(screen)
    pygame.display.flip()
pygame.quit()
