"""
╔══════════════════════════════════════════════════════════════╗
 ERP Pro Desktop  |  SQLite  |  v9.0
 Design minimalista azul/branco/preto | PyQt6
╚══════════════════════════════════════════════════════════════╝
"""

import sys, sqlite3, hashlib, re, csv, io
from datetime import datetime, date, timedelta
from pathlib import Path

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QLineEdit, QTextEdit, QComboBox, QSpinBox,
    QDoubleSpinBox, QDateEdit, QCheckBox, QScrollArea, QFrame,
    QGridLayout, QSizePolicy, QStackedWidget, QMessageBox,
    QTableWidget, QTableWidgetItem, QHeaderView, QDialog,
    QFormLayout, QTabWidget, QSplitter, QFileDialog, QGroupBox,
    QRadioButton, QButtonGroup, QProgressBar, QMenu, QToolButton
)
from PyQt6.QtCore import (
    Qt, QDate, QTimer, QThread, pyqtSignal, QSize, QPropertyAnimation,
    QEasingCurve
)
from PyQt6.QtGui import (
    QFont, QColor, QPalette, QIcon, QPixmap, QPainter, QBrush, QPen,
    QLinearGradient, QFontDatabase, QAction, QCursor
)

# ── DB Path ────────────────────────────────────────────────────
DB_PATH = Path.home() / ".erp_pro" / "erp.db"
DB_PATH.parent.mkdir(exist_ok=True)

# ══════════════════════════════════════
# DATABASE
# ══════════════════════════════════════
def get_conn():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn

def run_query(sql, params=(), fetch=False, returning=False):
    try:
        conn = get_conn()
        cur = conn.cursor()
        cur.execute(sql, params)
        if fetch:
            r = [tuple(row) for row in cur.fetchall()]
            conn.commit(); conn.close(); return r
        if returning:
            r = cur.lastrowid
            conn.commit(); conn.close(); return r
        conn.commit(); conn.close(); return True
    except sqlite3.IntegrityError:
        try: conn.close()
        except: pass
        return "duplicate"
    except Exception as e:
        try: conn.close()
        except: pass
        print(f"DB Error: {e}")
        return False

def qry(sql, params=(), fetch=False, returning=False):
    return run_query(sql, params, fetch=fetch, returning=returning)

def init_db():
    stmts = [
        """CREATE TABLE IF NOT EXISTS empresas(id INTEGER PRIMARY KEY AUTOINCREMENT,nome TEXT NOT NULL,plano TEXT DEFAULT 'basico',ativo INTEGER DEFAULT 1,moeda TEXT DEFAULT 'R$',criado_em TEXT DEFAULT (datetime('now')))""",
        """CREATE TABLE IF NOT EXISTS usuarios(id INTEGER PRIMARY KEY AUTOINCREMENT,empresa_id INTEGER NOT NULL REFERENCES empresas(id),nome TEXT NOT NULL,email TEXT UNIQUE NOT NULL,senha_hash TEXT NOT NULL,perfil TEXT DEFAULT 'operador',ativo INTEGER DEFAULT 1,criado_em TEXT DEFAULT (datetime('now')))""",
        """CREATE TABLE IF NOT EXISTS supervisores(id INTEGER PRIMARY KEY AUTOINCREMENT,empresa_id INTEGER NOT NULL REFERENCES empresas(id),nome TEXT NOT NULL,email TEXT,telefone TEXT,comissao_pct REAL DEFAULT 0,ativo INTEGER DEFAULT 1,UNIQUE(empresa_id,nome))""",
        """CREATE TABLE IF NOT EXISTS representantes(id INTEGER PRIMARY KEY AUTOINCREMENT,empresa_id INTEGER NOT NULL REFERENCES empresas(id),nome TEXT NOT NULL,email TEXT,telefone TEXT,supervisor_id INTEGER REFERENCES supervisores(id),comissao_pct REAL DEFAULT 0,regiao TEXT,ativo INTEGER DEFAULT 1,UNIQUE(empresa_id,nome))""",
        """CREATE TABLE IF NOT EXISTS categorias(id INTEGER PRIMARY KEY AUTOINCREMENT,empresa_id INTEGER NOT NULL REFERENCES empresas(id),nome TEXT NOT NULL,ativo INTEGER DEFAULT 1,UNIQUE(empresa_id,nome))""",
        """CREATE TABLE IF NOT EXISTS pagamentos(id INTEGER PRIMARY KEY AUTOINCREMENT,empresa_id INTEGER NOT NULL REFERENCES empresas(id),nome TEXT NOT NULL,ativo INTEGER DEFAULT 1,UNIQUE(empresa_id,nome))""",
        """CREATE TABLE IF NOT EXISTS grupos_clientes(id INTEGER PRIMARY KEY AUTOINCREMENT,empresa_id INTEGER NOT NULL REFERENCES empresas(id),nome TEXT NOT NULL,desconto_padrao REAL DEFAULT 0,ativo INTEGER DEFAULT 1,UNIQUE(empresa_id,nome))""",
        """CREATE TABLE IF NOT EXISTS clientes(id INTEGER PRIMARY KEY AUTOINCREMENT,empresa_id INTEGER NOT NULL REFERENCES empresas(id),nome TEXT NOT NULL,documento TEXT NOT NULL,telefone TEXT,email TEXT,rua TEXT,numero TEXT,complemento TEXT,bairro TEXT,cidade TEXT,estado TEXT,cep TEXT,grupo_id INTEGER REFERENCES grupos_clientes(id),ativo INTEGER DEFAULT 1,UNIQUE(empresa_id,documento))""",
        """CREATE TABLE IF NOT EXISTS fornecedores(id INTEGER PRIMARY KEY AUTOINCREMENT,empresa_id INTEGER NOT NULL REFERENCES empresas(id),nome TEXT NOT NULL,documento TEXT,telefone TEXT,email TEXT,contato TEXT,ativo INTEGER DEFAULT 1,UNIQUE(empresa_id,nome))""",
        """CREATE TABLE IF NOT EXISTS produtos(id INTEGER PRIMARY KEY AUTOINCREMENT,empresa_id INTEGER NOT NULL REFERENCES empresas(id),sku TEXT NOT NULL,nome TEXT NOT NULL,categoria TEXT NOT NULL,preco_custo REAL DEFAULT 0,preco_venda REAL DEFAULT 0,estoque_atual INTEGER DEFAULT 0,estoque_minimo INTEGER DEFAULT 2,codigo_barras TEXT,ativo INTEGER DEFAULT 1,UNIQUE(empresa_id,sku))""",
        """CREATE TABLE IF NOT EXISTS movimentacoes_estoque(id INTEGER PRIMARY KEY AUTOINCREMENT,empresa_id INTEGER NOT NULL REFERENCES empresas(id),produto_id INTEGER NOT NULL REFERENCES produtos(id),tipo TEXT NOT NULL,quantidade INTEGER NOT NULL,motivo TEXT,usuario_nome TEXT,criado_em TEXT DEFAULT (datetime('now')))""",
        """CREATE TABLE IF NOT EXISTS vendas(id INTEGER PRIMARY KEY AUTOINCREMENT,empresa_id INTEGER NOT NULL REFERENCES empresas(id),data TEXT NOT NULL DEFAULT (datetime('now')),cliente_name TEXT,valor_bruto REAL DEFAULT 0,desconto_pct REAL DEFAULT 0,desconto_val REAL DEFAULT 0,valor_total REAL,pagamento TEXT,status TEXT DEFAULT 'Pago',observacao TEXT DEFAULT '',supervisor_id INTEGER REFERENCES supervisores(id),representante_id INTEGER REFERENCES representantes(id),tipo TEXT DEFAULT 'Venda',vencimento TEXT,parcelas INTEGER DEFAULT 1,comissao_supervisor REAL DEFAULT 0,comissao_representante REAL DEFAULT 0,comissao_status TEXT DEFAULT 'Pendente')""",
        """CREATE TABLE IF NOT EXISTS itens_venda(id INTEGER PRIMARY KEY AUTOINCREMENT,empresa_id INTEGER NOT NULL REFERENCES empresas(id),venda_id INTEGER NOT NULL REFERENCES vendas(id),produto_nome TEXT,quantidade INTEGER,preco_unit REAL)""",
        """CREATE TABLE IF NOT EXISTS despesas(id INTEGER PRIMARY KEY AUTOINCREMENT,empresa_id INTEGER NOT NULL REFERENCES empresas(id),descricao TEXT NOT NULL,categoria TEXT,valor REAL NOT NULL,data TEXT NOT NULL DEFAULT (date('now')),status TEXT DEFAULT 'Pago',observacao TEXT)""",
        """CREATE TABLE IF NOT EXISTS contas_receber(id INTEGER PRIMARY KEY AUTOINCREMENT,empresa_id INTEGER NOT NULL REFERENCES empresas(id),venda_id INTEGER REFERENCES vendas(id),cliente_name TEXT,descricao TEXT,valor REAL NOT NULL,vencimento TEXT NOT NULL,status TEXT DEFAULT 'Pendente',data_pagamento TEXT,parcela INTEGER DEFAULT 1,total_parcelas INTEGER DEFAULT 1)""",
        """CREATE TABLE IF NOT EXISTS entradas_nf(id INTEGER PRIMARY KEY AUTOINCREMENT,empresa_id INTEGER NOT NULL REFERENCES empresas(id),numero_nf TEXT,fornecedor_nome TEXT,data TEXT NOT NULL DEFAULT (date('now')),valor_total REAL DEFAULT 0,observacao TEXT,criado_em TEXT DEFAULT (datetime('now')))""",
        """CREATE TABLE IF NOT EXISTS itens_entrada_nf(id INTEGER PRIMARY KEY AUTOINCREMENT,empresa_id INTEGER NOT NULL REFERENCES empresas(id),entrada_id INTEGER NOT NULL REFERENCES entradas_nf(id),produto_id INTEGER REFERENCES produtos(id),produto_nome TEXT,quantidade INTEGER,preco_custo REAL)""",
        """CREATE TABLE IF NOT EXISTS log_acoes(id INTEGER PRIMARY KEY AUTOINCREMENT,empresa_id INTEGER NOT NULL,usuario_nome TEXT,acao TEXT NOT NULL,detalhes TEXT,criado_em TEXT DEFAULT (datetime('now')))""",
        """CREATE TABLE IF NOT EXISTS notificacoes(id INTEGER PRIMARY KEY AUTOINCREMENT,empresa_id INTEGER NOT NULL,titulo TEXT NOT NULL,mensagem TEXT,tipo TEXT DEFAULT 'info',lida INTEGER DEFAULT 0,criado_em TEXT DEFAULT (datetime('now')))""",
    ]
    conn = get_conn()
    for s in stmts:
        conn.execute(s)
    conn.commit(); conn.close()

def hash_pw(s): return hashlib.sha256(s.encode()).hexdigest()
def validate_doc(d): return len(re.sub(r'\D','',d)) in (11,14)

# ══════════════════════════════════════
# STYLESHEET
# ══════════════════════════════════════
STYLE = """
QMainWindow, QDialog {
    background: #f8fafc;
}
QWidget {
    font-family: 'Segoe UI', 'Inter', Arial, sans-serif;
    font-size: 13px;
    color: #0f172a;
}
/* ── Sidebar ── */
#sidebar {
    background: #0f172a;
    min-width: 210px;
    max-width: 210px;
}
#sidebar QLabel#brand {
    font-size: 16px;
    font-weight: 700;
    color: #ffffff;
    padding: 16px 12px 4px 12px;
}
#sidebar QLabel#tenant {
    font-size: 11px;
    color: #475569;
    padding: 0 12px 12px 12px;
}
#sidebar QLabel#nav_group {
    font-size: 10px;
    font-weight: 700;
    color: #334155;
    padding: 10px 12px 2px 12px;
    letter-spacing: 1px;
    text-transform: uppercase;
    background: transparent;
}
#sidebar QPushButton.nav_item {
    text-align: left;
    padding: 7px 12px 7px 20px;
    border: none;
    background: transparent;
    color: #94a3b8;
    font-size: 13px;
    border-radius: 6px;
    margin: 1px 6px;
}
#sidebar QPushButton.nav_item:hover {
    background: #1e293b;
    color: #e2e8f0;
}
#sidebar QPushButton.nav_item_active {
    text-align: left;
    padding: 7px 12px 7px 20px;
    border: none;
    background: #1d4ed8;
    color: #ffffff;
    font-size: 13px;
    font-weight: 600;
    border-radius: 6px;
    margin: 1px 6px;
}
#sidebar QPushButton#logout_btn {
    text-align: left;
    padding: 7px 12px;
    border: none;
    background: transparent;
    color: #f87171;
    font-size: 13px;
    border-radius: 6px;
    margin: 1px 6px;
}
#sidebar QPushButton#logout_btn:hover { background: #1e293b; }
#sidebar QLabel#user_info {
    font-size: 11px;
    color: #64748b;
    padding: 8px 12px 0 12px;
}
#sidebar QLabel#version_lbl {
    font-size: 10px;
    color: #334155;
    padding: 4px 12px;
}
/* ── Content ── */
#content_area {
    background: #f8fafc;
}
/* ── Page Header ── */
QLabel#page_title {
    font-size: 18px;
    font-weight: 700;
    color: #0f172a;
}
QLabel#page_sub {
    font-size: 12px;
    color: #64748b;
}
/* ── Cards ── */
QFrame.card {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 10px;
    padding: 12px;
}
QFrame.card:hover {
    border: 1px solid #93c5fd;
}
/* ── Buttons ── */
QPushButton#primary_btn {
    background: #1d4ed8;
    color: #ffffff;
    border: none;
    border-radius: 7px;
    padding: 8px 16px;
    font-weight: 600;
    font-size: 13px;
}
QPushButton#primary_btn:hover { background: #1e40af; }
QPushButton#primary_btn:pressed { background: #1e3a8a; }
QPushButton#secondary_btn {
    background: #f1f5f9;
    color: #475569;
    border: 1px solid #e2e8f0;
    border-radius: 7px;
    padding: 8px 16px;
    font-size: 13px;
}
QPushButton#secondary_btn:hover { background: #e2e8f0; }
QPushButton#danger_btn {
    background: #fee2e2;
    color: #991b1b;
    border: none;
    border-radius: 7px;
    padding: 8px 16px;
    font-size: 13px;
}
QPushButton#danger_btn:hover { background: #fecaca; }
QPushButton#success_btn {
    background: #dcfce7;
    color: #166534;
    border: none;
    border-radius: 7px;
    padding: 8px 14px;
    font-size: 12px;
}
QPushButton#success_btn:hover { background: #bbf7d0; }
QPushButton#icon_btn {
    background: #f1f5f9;
    border: 1px solid #e2e8f0;
    border-radius: 6px;
    padding: 4px 10px;
    font-size: 12px;
    color: #475569;
}
QPushButton#icon_btn:hover { background: #e2e8f0; }
/* ── Inputs ── */
QLineEdit, QTextEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit {
    border: 1px solid #e2e8f0;
    border-radius: 7px;
    padding: 6px 10px;
    background: #ffffff;
    color: #0f172a;
    font-size: 13px;
}
QLineEdit:focus, QTextEdit:focus, QComboBox:focus,
QSpinBox:focus, QDoubleSpinBox:focus, QDateEdit:focus {
    border: 1px solid #3b82f6;
    background: #ffffff;
}
QComboBox::drop-down { border: none; width: 20px; }
QComboBox::down-arrow { image: none; }
/* ── Tables ── */
QTableWidget {
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    background: #ffffff;
    gridline-color: #f1f5f9;
}
QTableWidget::item { padding: 6px 10px; border: none; }
QTableWidget::item:selected { background: #dbeafe; color: #1e40af; }
QHeaderView::section {
    background: #f8fafc;
    border: none;
    border-bottom: 1px solid #e2e8f0;
    padding: 8px 10px;
    font-weight: 600;
    color: #475569;
    font-size: 12px;
}
/* ── Metrics ── */
QFrame#metric_card {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 10px;
    padding: 16px;
}
QLabel#metric_value {
    font-size: 22px;
    font-weight: 700;
    color: #0f172a;
}
QLabel#metric_label {
    font-size: 12px;
    color: #64748b;
}
/* ── Toasts ── */
QFrame#toast_ok   { background:#f0fdf4; border-left:3px solid #22c55e; border-radius:8px; padding:10px; }
QFrame#toast_err  { background:#fef2f2; border-left:3px solid #ef4444; border-radius:8px; padding:10px; }
QFrame#toast_wrn  { background:#fefce8; border-left:3px solid #eab308; border-radius:8px; padding:10px; }
QFrame#toast_inf  { background:#eff6ff; border-left:3px solid #3b82f6; border-radius:8px; padding:10px; }
/* ── Group box ── */
QGroupBox {
    border: 1px solid #e2e8f0;
    border-radius: 10px;
    margin-top: 8px;
    font-weight: 600;
    color: #475569;
    background: #ffffff;
    padding: 8px;
}
QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 4px; }
/* ── Tabs ── */
QTabWidget::pane { border: 1px solid #e2e8f0; border-radius: 8px; background: #ffffff; }
QTabBar::tab {
    background: #f1f5f9; border-radius: 6px; padding: 7px 16px;
    margin: 2px; color: #475569; font-size: 13px;
}
QTabBar::tab:selected { background: #1d4ed8; color: #ffffff; font-weight: 600; }
/* ── Scrollbar ── */
QScrollBar:vertical { width: 6px; background: #f1f5f9; border-radius: 3px; }
QScrollBar::handle:vertical { background: #cbd5e1; border-radius: 3px; min-height: 20px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
/* ── Login ── */
QFrame#login_box {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 14px;
    padding: 24px;
}
QLabel#login_title { font-size: 22px; font-weight: 700; color: #0f172a; }
/* ── Separator ── */
QFrame[frameShape="4"] { color: #e2e8f0; }
/* ── CheckBox ── */
QCheckBox { spacing: 6px; }
QCheckBox::indicator { width: 16px; height: 16px; border-radius: 4px; border: 1px solid #cbd5e1; }
QCheckBox::indicator:checked { background: #1d4ed8; border: 1px solid #1d4ed8; }
"""

# ══════════════════════════════════════
# HELPERS / WIDGETS
# ══════════════════════════════════════
class Toast(QFrame):
    def __init__(self, msg, kind="inf", parent=None):
        super().__init__(parent)
        kinds = {"ok":"toast_ok","err":"toast_err","wrn":"toast_wrn","inf":"toast_inf"}
        self.setObjectName(kinds.get(kind,"toast_inf"))
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10,8,10,8)
        icons = {"ok":"✓","err":"✗","wrn":"⚠","inf":"ℹ"}
        lbl = QLabel(f"<b>{icons.get(kind,'ℹ')}</b>  {msg}")
        lbl.setWordWrap(True)
        lay.addWidget(lbl)

class MetricCard(QFrame):
    def __init__(self, label, value, parent=None):
        super().__init__(parent)
        self.setObjectName("metric_card")
        lay = QVBoxLayout(self)
        lay.setSpacing(4)
        lbl = QLabel(label); lbl.setObjectName("metric_label")
        val = QLabel(str(value)); val.setObjectName("metric_value")
        lay.addWidget(lbl)
        lay.addWidget(val)

class SectionHeader(QWidget):
    def __init__(self, title, subtitle="", parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0,0,0,12)
        lay.setSpacing(2)
        t = QLabel(title); t.setObjectName("page_title")
        lay.addWidget(t)
        if subtitle:
            s = QLabel(subtitle); s.setObjectName("page_sub")
            lay.addWidget(s)
        sep = QFrame(); sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("color:#e2e8f0; margin-top:8px;")
        lay.addWidget(sep)

def make_btn(text, style="primary", parent=None):
    btn = QPushButton(text, parent)
    names = {"primary":"primary_btn","secondary":"secondary_btn",
             "danger":"danger_btn","success":"success_btn","icon":"icon_btn"}
    btn.setObjectName(names.get(style,"primary_btn"))
    return btn

def make_table(headers):
    t = QTableWidget()
    t.setColumnCount(len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    t.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    t.verticalHeader().setVisible(False)
    t.horizontalHeader().setStretchLastSection(True)
    t.setAlternatingRowColors(True)
    t.setStyleSheet("alternate-background-color: #f8fafc;")
    return t

def scroll_wrap(widget):
    sc = QScrollArea()
    sc.setWidgetResizable(True)
    sc.setWidget(widget)
    sc.setFrameShape(QFrame.Shape.NoFrame)
    return sc

def confirm_dialog(parent, msg):
    return QMessageBox.question(parent, "Confirmar", msg,
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes

# ══════════════════════════════════════
# LOGIN DIALOG
# ══════════════════════════════════════
class LoginDialog(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ERP Pro — Login")
        self.setFixedSize(440, 520)
        self.setStyleSheet(STYLE)
        self.result_data = None

        main = QVBoxLayout(self)
        main.setAlignment(Qt.AlignmentFlag.AlignCenter)

        box = QFrame(); box.setObjectName("login_box")
        box_lay = QVBoxLayout(box)

        title = QLabel("ERP <span style='color:#1d4ed8'>Pro</span>")
        title.setObjectName("login_title")
        title.setTextFormat(Qt.TextFormat.RichText)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        box_lay.addWidget(title)

        sub = QLabel("Acesse sua conta")
        sub.setStyleSheet("color:#64748b; font-size:12px;")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        box_lay.addWidget(sub)
        box_lay.addSpacing(16)

        tabs = QTabWidget()
        tabs.addTab(self._login_tab(), "Entrar")
        tabs.addTab(self._register_tab(), "Novo cliente")
        box_lay.addWidget(tabs)

        self.msg_lbl = QLabel("")
        self.msg_lbl.setWordWrap(True)
        self.msg_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        box_lay.addWidget(self.msg_lbl)

        main.addWidget(box)

    def _login_tab(self):
        w = QWidget()
        lay = QFormLayout(w)
        lay.setSpacing(10)
        self.le_email = QLineEdit(); self.le_email.setPlaceholderText("seu@email.com")
        self.le_senha = QLineEdit(); self.le_senha.setEchoMode(QLineEdit.EchoMode.Password)
        self.le_senha.setPlaceholderText("••••••••")
        lay.addRow("E-mail:", self.le_email)
        lay.addRow("Senha:", self.le_senha)
        btn = make_btn("Entrar")
        btn.clicked.connect(self.do_login)
        self.le_senha.returnPressed.connect(self.do_login)
        lay.addRow(btn)
        return w

    def _register_tab(self):
        w = QWidget()
        lay = QFormLayout(w)
        lay.setSpacing(10)
        self.le_emp_nome = QLineEdit(); self.le_emp_nome.setPlaceholderText("Nome da empresa")
        self.le_adm_nome = QLineEdit(); self.le_adm_nome.setPlaceholderText("Seu nome")
        self.le_adm_email = QLineEdit(); self.le_adm_email.setPlaceholderText("admin@empresa.com")
        self.le_adm_senha = QLineEdit(); self.le_adm_senha.setEchoMode(QLineEdit.EchoMode.Password)
        lay.addRow("Empresa *:", self.le_emp_nome)
        lay.addRow("Seu nome *:", self.le_adm_nome)
        lay.addRow("E-mail *:", self.le_adm_email)
        lay.addRow("Senha *:", self.le_adm_senha)
        btn = make_btn("Criar conta")
        btn.clicked.connect(self.do_register)
        lay.addRow(btn)
        return w

    def show_msg(self, msg, ok=True):
        color = "#166534" if ok else "#b91c1c"
        self.msg_lbl.setText(f'<span style="color:{color}">{msg}</span>')

    def do_login(self):
        email = self.le_email.text().strip().lower()
        senha = self.le_senha.text()
        if not email or not senha:
            self.show_msg("Preencha e-mail e senha.", ok=False); return
        row = qry(
            "SELECT u.id,u.nome,u.perfil,u.ativo,e.id,e.nome,e.ativo,COALESCE(e.moeda,'R$') "
            "FROM usuarios u JOIN empresas e ON e.id=u.empresa_id "
            "WHERE u.email=? AND u.senha_hash=?",
            (email, hash_pw(senha)), fetch=True)
        if not row:
            self.show_msg("E-mail ou senha incorretos.", ok=False); return
        uid,unome,uperfil,uativo,empid,empnome,empativo,moeda = row[0]
        if not uativo:
            self.show_msg("Usuário inativo.", ok=False); return
        if not empativo:
            self.show_msg("Empresa inativa.", ok=False); return
        self.result_data = dict(usuario_id=uid,usuario_nome=unome,usuario_perfil=uperfil,
                                 empresa_id=empid,empresa_nome=empnome,empresa_moeda=moeda)
        self.accept()

    def do_register(self):
        emp = self.le_emp_nome.text().strip()
        adm = self.le_adm_nome.text().strip()
        email = self.le_adm_email.text().strip().lower()
        senha = self.le_adm_senha.text()
        if not all([emp, adm, email, senha]):
            self.show_msg("Preencha todos os campos.", ok=False); return
        emp_id = qry("INSERT INTO empresas(nome) VALUES(?)", (emp,), returning=True)
        if emp_id:
            res = qry("INSERT INTO usuarios(empresa_id,nome,email,senha_hash,perfil) VALUES(?,?,?,?,'admin')",
                      (emp_id,adm,email,hash_pw(senha)))
            if res is True:
                self.show_msg("Conta criada! Faça login.")
            elif res == "duplicate":
                self.show_msg("E-mail já cadastrado.", ok=False)
        else:
            self.show_msg("Erro ao criar empresa.", ok=False)

# ══════════════════════════════════════
# PAGES BASE
# ══════════════════════════════════════
class BasePage(QWidget):
    def __init__(self, session, parent=None):
        super().__init__(parent)
        self.session = session
        self.eid = session["empresa_id"]
        self.cur = session["empresa_moeda"]
        self.main_lay = QVBoxLayout(self)
        self.main_lay.setContentsMargins(24,20,24,20)
        self.main_lay.setSpacing(12)

    def add_header(self, title, sub=""):
        self.main_lay.addWidget(SectionHeader(title, sub))

    def add_toast(self, msg, kind="inf"):
        t = Toast(msg, kind)
        self.main_lay.addWidget(t)
        QTimer.singleShot(4000, t.deleteLater)

    def add_metric_row(self, metrics):
        row = QWidget()
        lay = QHBoxLayout(row)
        lay.setContentsMargins(0,0,0,0)
        lay.setSpacing(12)
        for label, value in metrics:
            lay.addWidget(MetricCard(label, value))
        self.main_lay.addWidget(row)
        return row

# ══════════════════════════════════════
# DASHBOARD PAGE
# ══════════════════════════════════════
class DashboardPage(BasePage):
    def __init__(self, session, parent=None):
        super().__init__(session, parent)
        self.add_header("Dashboard", f"Bem-vindo, {session['usuario_nome']}")
        self._build()

    def _build(self):
        kpi = qry("SELECT COALESCE(SUM(CASE WHEN status='Pago' AND tipo='Venda' THEN valor_total ELSE 0 END),0),COUNT(CASE WHEN status='Pago' AND tipo='Venda' THEN 1 END) FROM vendas WHERE empresa_id=?", (self.eid,), fetch=True)
        tf = float(kpi[0][0]) if kpi else 0.0
        qp = int(kpi[0][1]) if kpi else 0
        at = tf/qp if qp else 0.0
        desp = qry("SELECT COALESCE(SUM(valor),0) FROM despesas WHERE empresa_id=? AND status='Pago'", (self.eid,), fetch=True)
        td = float(desp[0][0]) if desp else 0.0

        self.add_metric_row([
            ("Faturamento Total", f"{self.cur} {tf:,.2f}"),
            ("Pedidos", str(qp)),
            ("Ticket Médio", f"{self.cur} {at:,.2f}"),
            ("Lucro Líq. Est.", f"{self.cur} {(tf-td):,.2f}"),
        ])

        sep = QFrame(); sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("color:#e2e8f0;")
        self.main_lay.addWidget(sep)

        cols = QWidget()
        cols_lay = QHBoxLayout(cols)
        cols_lay.setSpacing(16)

        # Últimas vendas
        left = QGroupBox("Últimas Vendas")
        left_lay = QVBoxLayout(left)
        ul = qry("""SELECT v.id,v.cliente_name,v.valor_total,
                    GROUP_CONCAT(i.produto_nome||' x'||i.quantidade,', '),
                    strftime('%d/%m %H:%M',v.data)
                    FROM vendas v
                    LEFT JOIN itens_venda i ON i.venda_id=v.id AND i.empresa_id=v.empresa_id
                    WHERE v.empresa_id=? AND v.status='Pago' AND v.tipo='Venda'
                    GROUP BY v.id ORDER BY v.data DESC LIMIT 5""", (self.eid,), fetch=True)
        if ul:
            for vid,cli,val,ps,dfmt in ul:
                f = QFrame(); f.setStyleSheet("background:#fff;border:1px solid #e2e8f0;border-radius:8px;padding:8px;margin:2px 0;")
                fl = QHBoxLayout(f)
                info = QLabel(f"<b>#{vid}</b> {cli}<br><span style='color:#64748b;font-size:11px'>{ps or '—'}</span>")
                info.setTextFormat(Qt.TextFormat.RichText)
                v_lbl = QLabel(f"<b style='color:#1d4ed8'>{self.cur} {float(val):,.2f}</b>")
                v_lbl.setTextFormat(Qt.TextFormat.RichText)
                fl.addWidget(info); fl.addStretch(); fl.addWidget(v_lbl)
                left_lay.addWidget(f)
        else:
            left_lay.addWidget(QLabel("Nenhuma venda registrada ainda."))
        cols_lay.addWidget(left)

        # Contas a receber
        right = QGroupBox("Contas a Receber Próximas")
        right_lay = QVBoxLayout(right)
        cr = qry("SELECT cliente_name,valor,vencimento FROM contas_receber WHERE empresa_id=? AND status='Pendente' ORDER BY vencimento LIMIT 5", (self.eid,), fetch=True)
        if cr:
            for cli,val,venc_s in cr:
                try:
                    venc_d = date.fromisoformat(venc_s) if venc_s else None
                    dias = (venc_d - date.today()).days if venc_d else 0
                    cor = "#ef4444" if dias<0 else ("#eab308" if dias<=3 else "#22c55e")
                    lbl2 = "Vencido" if dias<0 else f"{dias}d"
                except: cor="#94a3b8"; lbl2="—"; venc_d=None
                f = QFrame(); f.setStyleSheet(f"background:#fff;border:1px solid #e2e8f0;border-radius:8px;padding:8px;margin:2px 0;")
                fl = QHBoxLayout(f)
                info = QLabel(f"<b>{cli}</b><br><span style='color:{cor};font-size:11px'>Vence {venc_d.strftime('%d/%m/%Y') if venc_d else '—'} [{lbl2}]</span>")
                info.setTextFormat(Qt.TextFormat.RichText)
                v_lbl = QLabel(f"<b style='color:#1d4ed8'>{self.cur} {float(val):,.2f}</b>")
                v_lbl.setTextFormat(Qt.TextFormat.RichText)
                fl.addWidget(info); fl.addStretch(); fl.addWidget(v_lbl)
                right_lay.addWidget(f)
        else:
            right_lay.addWidget(QLabel("Nenhuma pendência."))
        cols_lay.addWidget(right)

        self.main_lay.addWidget(cols)

        low = qry("SELECT nome FROM produtos WHERE empresa_id=? AND ativo=1 AND estoque_atual<=estoque_minimo", (self.eid,), fetch=True)
        if low:
            self.add_toast(f"⚠ {len(low)} produto(s) com estoque baixo.", "wrn")

        self.main_lay.addStretch()

# ══════════════════════════════════════
# PEDIDOS PAGE
# ══════════════════════════════════════
class PedidosPage(BasePage):
    def __init__(self, session, parent=None):
        super().__init__(session, parent)
        self.cart = []
        self.add_header("Pedidos", "Monte e finalize pedidos")
        self._build()

    def _build(self):
        prods = qry("SELECT id,sku,nome,preco_venda,estoque_atual FROM produtos WHERE empresa_id=? AND ativo=1 AND estoque_atual>0 ORDER BY nome", (self.eid,), fetch=True)
        clis  = qry("SELECT nome FROM clientes WHERE empresa_id=? AND ativo=1 ORDER BY nome", (self.eid,), fetch=True)
        pags  = qry("SELECT nome FROM pagamentos WHERE empresa_id=? AND ativo=1 ORDER BY nome", (self.eid,), fetch=True)
        sups  = qry("SELECT id,nome,comissao_pct FROM supervisores WHERE empresa_id=? AND ativo=1 ORDER BY nome", (self.eid,), fetch=True)
        reps  = qry("SELECT id,nome,comissao_pct FROM representantes WHERE empresa_id=? AND ativo=1 ORDER BY nome", (self.eid,), fetch=True)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(1)
        splitter.setStyleSheet("QSplitter::handle { background:#e2e8f0; }")

        # LEFT: Adicionar produto
        left = QWidget()
        left_lay = QVBoxLayout(left)
        left_lay.setContentsMargins(0,0,8,0)

        grp_add = QGroupBox("Adicionar Produto")
        gadd_lay = QFormLayout(grp_add)
        self.cb_prod = QComboBox()
        if prods:
            for p in prods: self.cb_prod.addItem(f"{p[2]} (Estoque: {p[4]})", userData=p)
        gadd_lay.addRow("Produto:", self.cb_prod)
        self.sp_qtd = QSpinBox(); self.sp_qtd.setMinimum(1); self.sp_qtd.setMaximum(9999)
        gadd_lay.addRow("Quantidade:", self.sp_qtd)
        btn_add = make_btn("Adicionar ao Carrinho")
        btn_add.clicked.connect(self._add_to_cart)
        gadd_lay.addRow(btn_add)
        left_lay.addWidget(grp_add)

        # Finalizar
        grp_fin = QGroupBox("Finalizar Pedido")
        gfin_lay = QFormLayout(grp_fin)
        self.cb_cli = QComboBox()
        for c in (clis or []): self.cb_cli.addItem(c[0])
        self.cb_pag = QComboBox()
        for p in (pags or []): self.cb_pag.addItem(p[0])
        self.cb_tipo = QComboBox()
        self.cb_tipo.addItems(["Venda","Orçamento"])
        self.cb_sup = QComboBox(); self.cb_sup.addItem("(nenhum)")
        for s in (sups or []): self.cb_sup.addItem(s[1], userData=s)
        self.cb_rep = QComboBox(); self.cb_rep.addItem("(nenhum)")
        for r in (reps or []): self.cb_rep.addItem(r[1], userData=r)
        self.chk_prazo = QCheckBox("Pagamento a prazo")
        self.de_venc = QDateEdit(QDate.currentDate().addDays(30)); self.de_venc.setEnabled(False)
        self.sp_parcelas = QSpinBox(); self.sp_parcelas.setMinimum(1); self.sp_parcelas.setMaximum(12); self.sp_parcelas.setEnabled(False)
        self.chk_prazo.toggled.connect(lambda v: (self.de_venc.setEnabled(v), self.sp_parcelas.setEnabled(v)))
        self.le_desc_pct = QDoubleSpinBox(); self.le_desc_pct.setMinimum(0); self.le_desc_pct.setMaximum(100); self.le_desc_pct.setSuffix(" %")
        self.te_obs = QTextEdit(); self.te_obs.setMaximumHeight(60)
        gfin_lay.addRow("Cliente:", self.cb_cli)
        gfin_lay.addRow("Pagamento:", self.cb_pag)
        gfin_lay.addRow("Tipo:", self.cb_tipo)
        gfin_lay.addRow("Supervisor:", self.cb_sup)
        gfin_lay.addRow("Representante:", self.cb_rep)
        gfin_lay.addRow("Desconto %:", self.le_desc_pct)
        gfin_lay.addRow(self.chk_prazo)
        gfin_lay.addRow("1º Vencimento:", self.de_venc)
        gfin_lay.addRow("Parcelas:", self.sp_parcelas)
        gfin_lay.addRow("Observação:", self.te_obs)
        btn_fin = make_btn("Finalizar Pedido")
        btn_fin.clicked.connect(self._finalizar)
        gfin_lay.addRow(btn_fin)
        left_lay.addWidget(grp_fin)
        left_lay.addStretch()
        splitter.addWidget(left)

        # RIGHT: Carrinho
        right = QWidget()
        right_lay = QVBoxLayout(right)
        right_lay.setContentsMargins(8,0,0,0)
        grp_cart = QGroupBox("Carrinho")
        self.cart_lay = QVBoxLayout(grp_cart)
        self.cart_empty_lbl = QLabel("Carrinho vazio.")
        self.cart_empty_lbl.setStyleSheet("color:#94a3b8; padding:8px;")
        self.cart_lay.addWidget(self.cart_empty_lbl)
        self.total_lbl = QLabel("")
        self.total_lbl.setStyleSheet("font-weight:700;font-size:15px;color:#1d4ed8;padding:8px 0;")
        self.cart_lay.addWidget(self.total_lbl)
        right_lay.addWidget(grp_cart)
        right_lay.addStretch()
        splitter.addWidget(right)
        splitter.setSizes([600, 400])

        self.main_lay.addWidget(splitter)
        self._refresh_cart()

    def _add_to_cart(self):
        if self.cb_prod.count() == 0: return
        prod = self.cb_prod.currentData()
        if not prod: return
        pid,sku,nome,preco,estoque = prod
        qtd = self.sp_qtd.value()
        in_cart = sum(x["qtd"] for x in self.cart if x["id"]==pid)
        if in_cart + qtd > estoque:
            QMessageBox.warning(self, "Estoque", f"Estoque insuficiente para '{nome}'.\nDisponível: {estoque - in_cart}")
            return
        ex = next((x for x in self.cart if x["id"]==pid), None)
        if ex: ex["qtd"] += qtd
        else: self.cart.append({"id":pid,"nome":nome,"preco":float(preco),"qtd":qtd})
        self._refresh_cart()

    def _refresh_cart(self):
        # Clear items except last 2 (empty label + total)
        while self.cart_lay.count() > 2:
            item = self.cart_lay.takeAt(0)
            if item.widget(): item.widget().deleteLater()

        if not self.cart:
            self.cart_empty_lbl.setVisible(True)
            self.total_lbl.setText("")
            return

        self.cart_empty_lbl.setVisible(False)
        for i, item in enumerate(self.cart):
            row = QFrame()
            row.setStyleSheet("background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;padding:6px;margin:2px 0;")
            rl = QHBoxLayout(row)
            rl.setContentsMargins(8,4,8,4)
            info = QLabel(f"<b>{item['nome']}</b><br><span style='color:#64748b;font-size:11px'>{item['qtd']} × {self.cur} {item['preco']:.2f}</span>")
            info.setTextFormat(Qt.TextFormat.RichText)
            sub = QLabel(f"<b style='color:#1d4ed8'>{self.cur} {item['preco']*item['qtd']:.2f}</b>")
            sub.setTextFormat(Qt.TextFormat.RichText)
            rem = make_btn("✕", "icon")
            rem.setFixedSize(28, 28)
            idx = i
            rem.clicked.connect(lambda _, ix=idx: self._remove_item(ix))
            rl.addWidget(info); rl.addStretch(); rl.addWidget(sub); rl.addWidget(rem)
            self.cart_lay.insertWidget(self.cart_lay.count()-2, row)

        subtotal = sum(x["preco"]*x["qtd"] for x in self.cart)
        desc = self.le_desc_pct.value() if hasattr(self, "le_desc_pct") else 0
        total = subtotal * (1 - desc/100)
        self.total_lbl.setText(f"Total: {self.cur} {total:,.2f}" + (f" (Desc: {desc:.1f}%)" if desc else ""))

    def _remove_item(self, idx):
        if 0 <= idx < len(self.cart):
            self.cart.pop(idx)
            self._refresh_cart()

    def _finalizar(self):
        if not self.cart:
            QMessageBox.warning(self, "Carrinho", "Carrinho vazio."); return
        if self.cb_cli.count() == 0:
            QMessageBox.warning(self, "Cliente", "Nenhum cliente disponível."); return

        cli = self.cb_cli.currentText()
        pag = self.cb_pag.currentText()
        tipo = self.cb_tipo.currentText()
        obs  = self.te_obs.toPlainText().strip()
        desc_pct = self.le_desc_pct.value()

        sup_data = self.cb_sup.currentData()
        rep_data = self.cb_rep.currentData()
        sup_id = sup_data[0] if sup_data else None
        rep_id = rep_data[0] if rep_data else None
        sup_pct = float(sup_data[2]) if sup_data else 0
        rep_pct = float(rep_data[2]) if rep_data else 0

        sb = sum(x["preco"]*x["qtd"] for x in self.cart)
        dr = sb * desc_pct / 100
        tv = sb - dr
        com_sup = tv * sup_pct / 100
        com_rep = tv * rep_pct / 100
        status_v = "Orçamento" if tipo=="Orçamento" else "Pago"

        a_prazo = self.chk_prazo.isChecked()
        venc_str = self.de_venc.date().toString("yyyy-MM-dd") if a_prazo else None
        parcelas = self.sp_parcelas.value() if a_prazo else 1

        # Check stock
        if tipo == "Venda":
            for item in self.cart:
                r = qry("SELECT estoque_atual FROM produtos WHERE id=? AND empresa_id=?", (item["id"],self.eid), fetch=True)
                est = r[0][0] if r else 0
                if est < item["qtd"]:
                    QMessageBox.warning(self, "Estoque", f"Estoque insuficiente: '{item['nome']}' (disponível: {est})"); return

        vid = qry("""INSERT INTO vendas(empresa_id,data,cliente_name,valor_bruto,desconto_pct,
            desconto_val,valor_total,pagamento,status,observacao,supervisor_id,representante_id,
            tipo,vencimento,parcelas,comissao_supervisor,comissao_representante)
            VALUES(?,datetime('now'),?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (self.eid,cli,sb,desc_pct,dr,tv,pag,status_v,obs,sup_id,rep_id,tipo,venc_str,parcelas,com_sup,com_rep),
            returning=True)

        if vid:
            for item in self.cart:
                qry("INSERT INTO itens_venda(empresa_id,venda_id,produto_nome,quantidade,preco_unit) VALUES(?,?,?,?,?)",
                    (self.eid,vid,item["nome"],item["qtd"],item["preco"]))
                if tipo == "Venda":
                    qry("UPDATE produtos SET estoque_atual=estoque_atual-? WHERE id=? AND empresa_id=?", (item["qtd"],item["id"],self.eid))
                    qry("INSERT INTO movimentacoes_estoque(empresa_id,produto_id,tipo,quantidade,motivo,usuario_nome) VALUES(?,?,'Saída',?,?,?)",
                        (self.eid,item["id"],item["qtd"],f"Venda #{vid}",self.session["usuario_nome"]))

            if a_prazo and venc_str and tipo=="Venda":
                val_p = tv / parcelas
                vd = date.fromisoformat(venc_str)
                for pn in range(parcelas):
                    vp = (vd + timedelta(days=30*pn)).isoformat()
                    qry("INSERT INTO contas_receber(empresa_id,venda_id,cliente_name,descricao,valor,vencimento,parcela,total_parcelas) VALUES(?,?,?,?,?,?,?,?)",
                        (self.eid,vid,cli,f"Venda #{vid}",round(val_p,2),vp,pn+1,parcelas))

            qry("INSERT INTO log_acoes(empresa_id,usuario_nome,acao,detalhes) VALUES(?,?,?,?)",
                (self.eid,self.session["usuario_nome"],f"{tipo} #{vid}",f"Cliente: {cli} · {self.cur} {tv:.2f}"))

            self.cart = []
            self._refresh_cart()
            QMessageBox.information(self, "Sucesso", f"{tipo} #{vid} finalizada!\n{self.cur} {tv:,.2f}")
        else:
            QMessageBox.critical(self, "Erro", "Não foi possível salvar o pedido.")

# ══════════════════════════════════════
# HISTÓRICO PAGE
# ══════════════════════════════════════
class HistoricoPage(BasePage):
    def __init__(self, session, parent=None):
        super().__init__(session, parent)
        self.add_header("Histórico de Pedidos", "Consulte e gerencie transações")
        self._build()

    def _build(self):
        filt = QGroupBox("Filtros")
        fl = QGridLayout(filt)
        self.cb_status = QComboBox(); self.cb_status.addItems(["Todos","Pago","Cancelado","Orçamento"])
        self.de_ini = QDateEdit(QDate.currentDate().addDays(-30)); self.de_ini.setCalendarPopup(True)
        self.de_fim = QDateEdit(QDate.currentDate()); self.de_fim.setCalendarPopup(True)
        self.le_cli_f = QLineEdit(); self.le_cli_f.setPlaceholderText("Nome do cliente...")
        fl.addWidget(QLabel("Status:"),0,0); fl.addWidget(self.cb_status,0,1)
        fl.addWidget(QLabel("De:"),0,2); fl.addWidget(self.de_ini,0,3)
        fl.addWidget(QLabel("Até:"),0,4); fl.addWidget(self.de_fim,0,5)
        fl.addWidget(QLabel("Cliente:"),1,0); fl.addWidget(self.le_cli_f,1,1,1,3)
        btn_f = make_btn("Buscar", "secondary"); btn_f.clicked.connect(self._load)
        fl.addWidget(btn_f,1,4,1,2)
        self.main_lay.addWidget(filt)

        self.tbl = make_table(["#","Data","Cliente","Total","Pagamento","Status","Itens"])
        self.tbl.setColumnWidth(0,50); self.tbl.setColumnWidth(1,130)
        self.tbl.setColumnWidth(3,100); self.tbl.setColumnWidth(4,100); self.tbl.setColumnWidth(5,90)
        self.main_lay.addWidget(self.tbl)

        btn_row = QWidget()
        br_lay = QHBoxLayout(btn_row)
        br_lay.setContentsMargins(0,0,0,0)
        btn_cancel = make_btn("Cancelar Selecionado", "danger"); btn_cancel.clicked.connect(self._cancel)
        btn_reativar = make_btn("Reativar Selecionado", "success"); btn_reativar.clicked.connect(self._reativar)
        br_lay.addWidget(btn_cancel); br_lay.addWidget(btn_reativar); br_lay.addStretch()
        self.main_lay.addWidget(btn_row)

        self._load()

    def _load(self):
        st = self.cb_status.currentText()
        di = self.de_ini.date().toString("yyyy-MM-dd")
        df = self.de_fim.date().addDays(1).toString("yyyy-MM-dd")
        cli_f = self.le_cli_f.text().strip()

        sql = """SELECT v.id,strftime('%d/%m/%Y %H:%M',v.data),v.cliente_name,
                 v.valor_total,v.pagamento,v.status,
                 GROUP_CONCAT(i.produto_nome||' x'||i.quantidade,', ')
                 FROM vendas v
                 LEFT JOIN itens_venda i ON i.venda_id=v.id AND i.empresa_id=v.empresa_id
                 WHERE v.empresa_id=? AND v.data>=? AND v.data<?"""
        params = [self.eid, di, df]
        if st != "Todos": sql += " AND v.status=?"; params.append(st)
        if cli_f: sql += " AND v.cliente_name LIKE ?"; params.append(f"%{cli_f}%")
        sql += " GROUP BY v.id ORDER BY v.data DESC"

        rows = qry(sql, tuple(params), fetch=True) or []
        self.tbl.setRowCount(len(rows))
        self._rows_data = rows

        total_pago = sum(float(r[3]) for r in rows if r[5]=="Pago")
        for i, r in enumerate(rows):
            vid,dfmt,cli,val,pag,status,itens = r
            vals = [str(vid),dfmt,cli or "—",f"{self.cur} {float(val):,.2f}",pag or "—",status,itens or "—"]
            for j,v in enumerate(vals):
                item = QTableWidgetItem(v)
                if status == "Cancelado": item.setForeground(QColor("#ef4444"))
                elif status == "Orçamento": item.setForeground(QColor("#eab308"))
                elif status == "Pago": item.setForeground(QColor("#166534") if j==5 else QColor("#0f172a"))
                self.tbl.setItem(i, j, item)

    def _cancel(self):
        row = self.tbl.currentRow()
        if row < 0: QMessageBox.information(self,"Selecionar","Selecione um pedido."); return
        data = self._rows_data[row]
        vid, status = data[0], data[5]
        if status != "Pago": QMessageBox.warning(self,"Status","Só é possível cancelar pedidos com status 'Pago'."); return
        if not confirm_dialog(self, f"Cancelar pedido #{vid}?"): return
        itens = qry("SELECT produto_nome,quantidade FROM itens_venda WHERE venda_id=? AND empresa_id=?", (vid,self.eid), fetch=True)
        for pn,pq in (itens or []):
            qry("UPDATE produtos SET estoque_atual=estoque_atual+? WHERE nome=? AND empresa_id=?", (pq,pn,self.eid))
        qry("UPDATE vendas SET status='Cancelado' WHERE id=? AND empresa_id=?", (vid,self.eid))
        self._load()

    def _reativar(self):
        row = self.tbl.currentRow()
        if row < 0: QMessageBox.information(self,"Selecionar","Selecione um pedido."); return
        data = self._rows_data[row]
        vid, status = data[0], data[5]
        if status != "Cancelado": QMessageBox.warning(self,"Status","Só é possível reativar pedidos cancelados."); return
        itens = qry("SELECT produto_nome,quantidade FROM itens_venda WHERE venda_id=? AND empresa_id=?", (vid,self.eid), fetch=True)
        for pn,pq in (itens or []):
            r = qry("SELECT estoque_atual FROM produtos WHERE nome=? AND empresa_id=?", (pn,self.eid), fetch=True)
            if r and r[0][0] < pq:
                QMessageBox.warning(self,"Estoque",f"Estoque insuficiente para '{pn}'."); return
        for pn,pq in (itens or []):
            qry("UPDATE produtos SET estoque_atual=estoque_atual-? WHERE nome=? AND empresa_id=?", (pq,pn,self.eid))
        qry("UPDATE vendas SET status='Pago' WHERE id=? AND empresa_id=?", (vid,self.eid))
        self._load()

# ══════════════════════════════════════
# CONTAS A RECEBER PAGE
# ══════════════════════════════════════
class ContasReceberPage(BasePage):
    def __init__(self, session, parent=None):
        super().__init__(session, parent)
        self.add_header("Contas a Receber", "Controle de cobranças")
        self._build()

    def _build(self):
        grp = QGroupBox("Lançar Conta Manual")
        fl = QFormLayout(grp)
        self.le_cli = QLineEdit()
        self.le_desc = QLineEdit()
        self.sp_val  = QDoubleSpinBox(); self.sp_val.setMaximum(9999999); self.sp_val.setPrefix(f"{self.cur} ")
        self.de_venc = QDateEdit(QDate.currentDate().addDays(30)); self.de_venc.setCalendarPopup(True)
        fl.addRow("Cliente *:", self.le_cli)
        fl.addRow("Descrição *:", self.le_desc)
        fl.addRow("Valor:", self.sp_val)
        fl.addRow("Vencimento:", self.de_venc)
        btn = make_btn("Salvar"); btn.clicked.connect(self._salvar)
        fl.addRow(btn)
        self.main_lay.addWidget(grp)

        filt_row = QWidget(); fl2 = QHBoxLayout(filt_row); fl2.setContentsMargins(0,0,0,0)
        self.cb_fil = QComboBox(); self.cb_fil.addItems(["Todos","Pendente","Recebido"])
        fl2.addWidget(QLabel("Status:")); fl2.addWidget(self.cb_fil)
        btn_f = make_btn("Atualizar","secondary"); btn_f.clicked.connect(self._load); fl2.addWidget(btn_f); fl2.addStretch()
        self.main_lay.addWidget(filt_row)

        self.tbl = make_table(["Cliente","Descrição","Valor","Vencimento","Status","Parcela"])
        self.main_lay.addWidget(self.tbl)

        btn_rec = make_btn("Marcar como Recebido","success"); btn_rec.clicked.connect(self._receber)
        self.main_lay.addWidget(btn_rec)
        self._load()

    def _salvar(self):
        cli = self.le_cli.text().strip()
        desc = self.le_desc.text().strip()
        if not cli or not desc: QMessageBox.warning(self,"Campos","Preencha cliente e descrição."); return
        qry("INSERT INTO contas_receber(empresa_id,cliente_name,descricao,valor,vencimento) VALUES(?,?,?,?,?)",
            (self.eid,cli,desc,self.sp_val.value(),self.de_venc.date().toString("yyyy-MM-dd")))
        self.le_cli.clear(); self.le_desc.clear()
        self._load()

    def _load(self):
        st = self.cb_fil.currentText()
        sql = "SELECT id,cliente_name,descricao,valor,vencimento,status,data_pagamento,parcela,total_parcelas FROM contas_receber WHERE empresa_id=?"
        params = [self.eid]
        if st != "Todos": sql += " AND status=?"; params.append(st)
        sql += " ORDER BY vencimento"
        rows = qry(sql,tuple(params),fetch=True) or []
        self._rows = rows
        self.tbl.setRowCount(len(rows))
        for i,r in enumerate(rows):
            cid,cli,desc,val,venc,status,dpag,parc,tparc = r
            try:
                vd = date.fromisoformat(venc) if venc else None
                dias = (vd - date.today()).days if vd else 0
                cor = QColor("#ef4444") if dias<0 and status=="Pendente" else (QColor("#eab308") if dias<=3 and status=="Pendente" else QColor("#0f172a"))
            except: cor=QColor("#0f172a"); vd=None
            parc_str = f"{parc}/{tparc}" if tparc and int(tparc)>1 else "—"
            vals = [cli,desc,f"{self.cur} {float(val):,.2f}",vd.strftime("%d/%m/%Y") if vd else "—",status,parc_str]
            for j,v in enumerate(vals):
                it = QTableWidgetItem(v)
                if status == "Pendente": it.setForeground(cor)
                elif status == "Recebido": it.setForeground(QColor("#166534"))
                self.tbl.setItem(i,j,it)

    def _receber(self):
        row = self.tbl.currentRow()
        if row < 0: return
        cid = self._rows[row][0]
        qry("UPDATE contas_receber SET status='Recebido',data_pagamento=date('now') WHERE id=? AND empresa_id=?", (cid,self.eid))
        self._load()

# ══════════════════════════════════════
# DESPESAS PAGE
# ══════════════════════════════════════
class DespesasPage(BasePage):
    def __init__(self, session, parent=None):
        super().__init__(session, parent)
        self.add_header("Despesas", "Registre e controle custos operacionais")
        self._build()

    def _build(self):
        grp = QGroupBox("Nova Despesa")
        fl = QFormLayout(grp)
        self.le_desc = QLineEdit()
        self.le_cat  = QLineEdit(); self.le_cat.setPlaceholderText("Aluguel, Luz...")
        self.sp_val  = QDoubleSpinBox(); self.sp_val.setMaximum(9999999); self.sp_val.setPrefix(f"{self.cur} ")
        self.de_data = QDateEdit(QDate.currentDate()); self.de_data.setCalendarPopup(True)
        self.cb_st   = QComboBox(); self.cb_st.addItems(["Pago","Pendente"])
        self.te_obs  = QTextEdit(); self.te_obs.setMaximumHeight(50)
        fl.addRow("Descrição *:", self.le_desc)
        fl.addRow("Categoria:", self.le_cat)
        fl.addRow("Valor:", self.sp_val)
        fl.addRow("Data:", self.de_data)
        fl.addRow("Status:", self.cb_st)
        fl.addRow("Observação:", self.te_obs)
        btn = make_btn("Salvar"); btn.clicked.connect(self._salvar)
        fl.addRow(btn)
        self.main_lay.addWidget(grp)

        filt = QWidget(); fl2 = QHBoxLayout(filt); fl2.setContentsMargins(0,0,0,0)
        self.cb_fil = QComboBox(); self.cb_fil.addItems(["Todos","Pago","Pendente"])
        fl2.addWidget(QLabel("Status:")); fl2.addWidget(self.cb_fil)
        self.de_mes = QDateEdit(QDate(QDate.currentDate().year(),QDate.currentDate().month(),1))
        self.de_mes.setCalendarPopup(True)
        fl2.addWidget(QLabel("A partir de:")); fl2.addWidget(self.de_mes)
        btn_f = make_btn("Atualizar","secondary"); btn_f.clicked.connect(self._load)
        fl2.addWidget(btn_f); fl2.addStretch()
        self.main_lay.addWidget(filt)

        self.tbl = make_table(["Descrição","Categoria","Valor","Data","Status"])
        self.main_lay.addWidget(self.tbl)

        btn_row = QWidget(); brl = QHBoxLayout(btn_row); brl.setContentsMargins(0,0,0,0)
        btn_pag = make_btn("Marcar como Pago","success"); btn_pag.clicked.connect(self._pagar)
        btn_del = make_btn("Excluir","danger"); btn_del.clicked.connect(self._excluir)
        brl.addWidget(btn_pag); brl.addWidget(btn_del); brl.addStretch()
        self.main_lay.addWidget(btn_row)
        self._load()

    def _salvar(self):
        desc = self.le_desc.text().strip()
        if not desc: QMessageBox.warning(self,"Campo","Descrição obrigatória."); return
        qry("INSERT INTO despesas(empresa_id,descricao,categoria,valor,data,status,observacao) VALUES(?,?,?,?,?,?,?)",
            (self.eid,desc,self.le_cat.text(),self.sp_val.value(),
             self.de_data.date().toString("yyyy-MM-dd"),self.cb_st.currentText(),self.te_obs.toPlainText()))
        self.le_desc.clear(); self._load()

    def _load(self):
        st = self.cb_fil.currentText()
        mes = self.de_mes.date().toString("yyyy-MM-dd")
        sql = "SELECT id,descricao,categoria,valor,data,status FROM despesas WHERE empresa_id=? AND data>=?"
        params = [self.eid,mes]
        if st != "Todos": sql += " AND status=?"; params.append(st)
        sql += " ORDER BY data DESC"
        rows = qry(sql,tuple(params),fetch=True) or []
        self._rows = rows
        self.tbl.setRowCount(len(rows))
        for i,r in enumerate(rows):
            did,desc,cat,val,data,status = r
            try: dfmt = date.fromisoformat(data).strftime("%d/%m/%Y") if data else "—"
            except: dfmt = data or "—"
            vals=[desc,cat or "—",f"{self.cur} {float(val):,.2f}",dfmt,status]
            for j,v in enumerate(vals):
                it = QTableWidgetItem(v)
                if status=="Pendente" and j==4: it.setForeground(QColor("#eab308"))
                self.tbl.setItem(i,j,it)

    def _pagar(self):
        row = self.tbl.currentRow()
        if row < 0: return
        did = self._rows[row][0]
        qry("UPDATE despesas SET status='Pago' WHERE id=? AND empresa_id=?",(did,self.eid)); self._load()

    def _excluir(self):
        row = self.tbl.currentRow()
        if row < 0: return
        if not confirm_dialog(self,"Excluir esta despesa?"): return
        did = self._rows[row][0]
        qry("DELETE FROM despesas WHERE id=? AND empresa_id=?",(did,self.eid)); self._load()

# ══════════════════════════════════════
# ESTOQUE PAGE
# ══════════════════════════════════════
class EstoquePage(BasePage):
    def __init__(self, session, parent=None):
        super().__init__(session, parent)
        self.add_header("Estoque", "Gerencie seu catálogo de produtos")
        self._build()

    def _build(self):
        tabs = QTabWidget()
        tabs.addTab(self._lista_tab(), "Produtos")
        tabs.addTab(self._mov_tab(), "Movimentações")
        self.main_lay.addWidget(tabs)

    def _lista_tab(self):
        w = QWidget(); lay = QVBoxLayout(w)

        grp = QGroupBox("Adicionar Produto")
        fl  = QFormLayout(grp)
        self.le_sku  = QLineEdit()
        self.le_nome = QLineEdit()
        cats = qry("SELECT nome FROM categorias WHERE empresa_id=? AND ativo=1 ORDER BY nome",(self.eid,),fetch=True) or []
        self.cb_cat  = QComboBox()
        for c in cats: self.cb_cat.addItem(c[0])
        self.sp_custo = QDoubleSpinBox(); self.sp_custo.setMaximum(9999999); self.sp_custo.setPrefix(f"{self.cur} ")
        self.sp_venda = QDoubleSpinBox(); self.sp_venda.setMaximum(9999999); self.sp_venda.setPrefix(f"{self.cur} ")
        self.sp_est   = QSpinBox(); self.sp_est.setMaximum(999999)
        self.sp_emin  = QSpinBox(); self.sp_emin.setMaximum(999999); self.sp_emin.setValue(2)
        self.le_barras = QLineEdit()
        fl.addRow("SKU *:", self.le_sku)
        fl.addRow("Nome *:", self.le_nome)
        fl.addRow("Categoria:", self.cb_cat)
        fl.addRow(f"Custo ({self.cur}):", self.sp_custo)
        fl.addRow(f"Venda ({self.cur}) *:", self.sp_venda)
        fl.addRow("Estoque:", self.sp_est)
        fl.addRow("Est. Mínimo:", self.sp_emin)
        fl.addRow("Cód. Barras:", self.le_barras)
        btn = make_btn("Salvar Produto"); btn.clicked.connect(self._salvar_prod)
        fl.addRow(btn)
        lay.addWidget(grp)

        filt = QWidget(); fl2 = QHBoxLayout(filt); fl2.setContentsMargins(0,0,0,0)
        self.le_busca_p = QLineEdit(); self.le_busca_p.setPlaceholderText("Buscar nome ou SKU...")
        self.cb_fil_p = QComboBox(); self.cb_fil_p.addItems(["Ativos","Inativos","Todos"])
        btn_f = make_btn("Buscar","secondary"); btn_f.clicked.connect(self._load_prods)
        fl2.addWidget(self.le_busca_p); fl2.addWidget(self.cb_fil_p); fl2.addWidget(btn_f)
        lay.addWidget(filt)

        self.tbl_p = make_table(["SKU","Nome","Categoria","Custo","Venda","Estoque","Est.Mín","Status"])
        self.tbl_p.setColumnWidth(0,80); self.tbl_p.setColumnWidth(1,200)
        lay.addWidget(self.tbl_p)

        btn_row = QWidget(); brl = QHBoxLayout(btn_row); brl.setContentsMargins(0,0,0,0)
        btn_ed  = make_btn("Editar Selecionado","secondary"); btn_ed.clicked.connect(self._editar)
        btn_adj = make_btn("Ajustar Estoque","success"); btn_adj.clicked.connect(self._ajustar)
        btn_tog = make_btn("Ativar/Inativar","icon"); btn_tog.clicked.connect(self._toggle)
        brl.addWidget(btn_ed); brl.addWidget(btn_adj); brl.addWidget(btn_tog); brl.addStretch()
        lay.addWidget(btn_row)
        self._prods_data = []
        self._load_prods()
        return w

    def _load_prods(self):
        st = self.cb_fil_p.currentText()
        b  = self.le_busca_p.text().strip()
        sql = "SELECT id,sku,nome,categoria,preco_custo,preco_venda,estoque_atual,estoque_minimo,ativo FROM produtos WHERE empresa_id=?"
        params = [self.eid]
        if st=="Ativos": sql+=" AND ativo=1"
        elif st=="Inativos": sql+=" AND ativo=0"
        if b: sql+=" AND (nome LIKE ? OR sku LIKE ?)"; params+=[f"%{b}%",f"%{b}%"]
        sql+=" ORDER BY nome"
        rows = qry(sql,tuple(params),fetch=True) or []
        self._prods_data = rows
        self.tbl_p.setRowCount(len(rows))
        for i,r in enumerate(rows):
            pid,sku,nome,cat,pc,pv,est,emin,ativo = r
            margem = ((float(pv)-float(pc))/float(pv)*100) if float(pv)>0 else 0
            est_ok = est > emin
            vals=[sku,nome,cat,f"{self.cur} {float(pc):.2f}",f"{self.cur} {float(pv):.2f}",str(est),str(emin),"Ativo" if ativo else "Inativo"]
            for j,v in enumerate(vals):
                it = QTableWidgetItem(v)
                if not ativo: it.setForeground(QColor("#94a3b8"))
                elif j==5 and not est_ok: it.setForeground(QColor("#ef4444"))
                self.tbl_p.setItem(i,j,it)

    def _salvar_prod(self):
        sku = self.le_sku.text().strip()
        nome= self.le_nome.text().strip()
        if not sku or not nome: QMessageBox.warning(self,"Campos","SKU e Nome obrigatórios."); return
        if self.sp_venda.value()==0: QMessageBox.warning(self,"Preço","Preço de venda não pode ser zero."); return
        cat = self.cb_cat.currentText() or "Geral"
        res = qry("INSERT INTO produtos(empresa_id,sku,nome,categoria,preco_custo,preco_venda,estoque_atual,estoque_minimo,codigo_barras) VALUES(?,?,?,?,?,?,?,?,?)",
                  (self.eid,sku,nome,cat,self.sp_custo.value(),self.sp_venda.value(),self.sp_est.value(),self.sp_emin.value(),self.le_barras.text() or None))
        if res is True:
            if self.sp_est.value()>0:
                pid = qry("SELECT id FROM produtos WHERE empresa_id=? AND sku=?",(self.eid,sku),fetch=True)
                if pid:
                    qry("INSERT INTO movimentacoes_estoque(empresa_id,produto_id,tipo,quantidade,motivo,usuario_nome) VALUES(?,?,'Entrada',?,'Estoque inicial',?)",
                        (self.eid,pid[0][0],self.sp_est.value(),self.session["usuario_nome"]))
            self.le_sku.clear(); self.le_nome.clear(); self._load_prods()
        elif res=="duplicate": QMessageBox.warning(self,"Duplicado",f"SKU '{sku}' já existe.")
        else: QMessageBox.critical(self,"Erro","Erro ao salvar produto.")

    def _editar(self):
        row = self.tbl_p.currentRow()
        if row < 0: return
        prod = self._prods_data[row]
        pid,sku,nome,cat,pc,pv,est,emin,ativo = prod
        d = QDialog(self); d.setWindowTitle("Editar Produto"); d.setMinimumWidth(400)
        lay = QFormLayout(d)
        le_sku2  = QLineEdit(sku); le_nome2 = QLineEdit(nome)
        cats = qry("SELECT nome FROM categorias WHERE empresa_id=? AND ativo=1 ORDER BY nome",(self.eid,),fetch=True) or []
        cb_cat2 = QComboBox()
        for c in cats: cb_cat2.addItem(c[0])
        idx = cb_cat2.findText(cat)
        if idx>=0: cb_cat2.setCurrentIndex(idx)
        sp_pc2 = QDoubleSpinBox(); sp_pc2.setMaximum(9999999); sp_pc2.setValue(float(pc))
        sp_pv2 = QDoubleSpinBox(); sp_pv2.setMaximum(9999999); sp_pv2.setValue(float(pv))
        sp_est2= QSpinBox(); sp_est2.setMaximum(999999); sp_est2.setValue(int(est))
        sp_em2 = QSpinBox(); sp_em2.setMaximum(999999); sp_em2.setValue(int(emin))
        lay.addRow("SKU:",le_sku2); lay.addRow("Nome:",le_nome2); lay.addRow("Cat:",cb_cat2)
        lay.addRow("Custo:",sp_pc2); lay.addRow("Venda:",sp_pv2)
        lay.addRow("Estoque:",sp_est2); lay.addRow("Est.Mín:",sp_em2)
        btn_sv = make_btn("Salvar"); lay.addRow(btn_sv)
        def save():
            res = qry("UPDATE produtos SET sku=?,nome=?,categoria=?,preco_custo=?,preco_venda=?,estoque_atual=?,estoque_minimo=? WHERE id=? AND empresa_id=?",
                      (le_sku2.text().strip(),le_nome2.text().strip(),cb_cat2.currentText(),sp_pc2.value(),sp_pv2.value(),sp_est2.value(),sp_em2.value(),pid,self.eid))
            if res is True: d.accept(); self._load_prods()
            elif res=="duplicate": QMessageBox.warning(d,"Duplicado","SKU já existe.")
        btn_sv.clicked.connect(save)
        d.exec()

    def _ajustar(self):
        row = self.tbl_p.currentRow()
        if row < 0: return
        prod = self._prods_data[row]
        pid,sku,nome,cat,pc,pv,est,emin,ativo = prod
        d = QDialog(self); d.setWindowTitle(f"Ajustar: {nome}"); d.setMinimumWidth(320)
        lay = QFormLayout(d)
        lay.addRow(QLabel(f"Estoque atual: <b>{est}</b>"))
        cb_op = QComboBox(); cb_op.addItems(["Adicionar","Remover","Definir exato"])
        sp_q  = QSpinBox(); sp_q.setMinimum(1); sp_q.setMaximum(999999)
        le_mot= QLineEdit(); le_mot.setPlaceholderText("Motivo (opcional)")
        lay.addRow("Operação:",cb_op); lay.addRow("Quantidade:",sp_q); lay.addRow("Motivo:",le_mot)
        btn_ap = make_btn("Aplicar"); lay.addRow(btn_ap)
        def apply():
            op = cb_op.currentText(); qa = sp_q.value(); mot=le_mot.text() or op
            if op=="Adicionar":
                qry("UPDATE produtos SET estoque_atual=estoque_atual+? WHERE id=? AND empresa_id=?",(qa,pid,self.eid))
                qry("INSERT INTO movimentacoes_estoque(empresa_id,produto_id,tipo,quantidade,motivo,usuario_nome) VALUES(?,?,'Entrada',?,?,?)",(self.eid,pid,qa,mot,self.session["usuario_nome"]))
            elif op=="Remover":
                if qa>int(est): QMessageBox.warning(d,"Estoque",f"Máximo: {est}"); return
                qry("UPDATE produtos SET estoque_atual=estoque_atual-? WHERE id=? AND empresa_id=?",(qa,pid,self.eid))
                qry("INSERT INTO movimentacoes_estoque(empresa_id,produto_id,tipo,quantidade,motivo,usuario_nome) VALUES(?,?,'Saída',?,?,?)",(self.eid,pid,qa,mot,self.session["usuario_nome"]))
            else:
                qry("UPDATE produtos SET estoque_atual=? WHERE id=? AND empresa_id=?",(qa,pid,self.eid))
                qry("INSERT INTO movimentacoes_estoque(empresa_id,produto_id,tipo,quantidade,motivo,usuario_nome) VALUES(?,?,'Ajuste',?,?,?)",(self.eid,pid,qa,mot,self.session["usuario_nome"]))
            d.accept(); self._load_prods()
        btn_ap.clicked.connect(apply)
        d.exec()

    def _toggle(self):
        row = self.tbl_p.currentRow()
        if row < 0: return
        prod = self._prods_data[row]
        pid,*_, ativo = prod
        qry("UPDATE produtos SET ativo=? WHERE id=? AND empresa_id=?",(0 if ativo else 1,pid,self.eid))
        self._load_prods()

    def _mov_tab(self):
        w = QWidget(); lay = QVBoxLayout(w)
        self.tbl_mov = make_table(["Data","Produto","Tipo","Quantidade","Motivo","Usuário"])
        lay.addWidget(self.tbl_mov)
        btn = make_btn("Atualizar","secondary"); btn.clicked.connect(self._load_movs)
        lay.addWidget(btn)
        self._load_movs()
        return w

    def _load_movs(self):
        rows = qry("""SELECT strftime('%d/%m/%Y %H:%M',m.criado_em),p.nome,m.tipo,m.quantidade,m.motivo,m.usuario_nome
                      FROM movimentacoes_estoque m JOIN produtos p ON p.id=m.produto_id
                      WHERE m.empresa_id=? ORDER BY m.criado_em DESC LIMIT 200""",(self.eid,),fetch=True) or []
        self.tbl_mov.setRowCount(len(rows))
        for i,r in enumerate(rows):
            for j,v in enumerate(r):
                it = QTableWidgetItem(str(v or "—"))
                if j==2:
                    if v=="Entrada": it.setForeground(QColor("#166534"))
                    elif v=="Saída": it.setForeground(QColor("#991b1b"))
                self.tbl_mov.setItem(i,j,it)

# ══════════════════════════════════════
# CLIENTES PAGE
# ══════════════════════════════════════
class ClientesPage(BasePage):
    def __init__(self, session, parent=None):
        super().__init__(session, parent)
        self.add_header("Clientes", "Gerencie sua base de clientes")
        self._build()

    def _build(self):
        grp = QGroupBox("Novo Cliente")
        fl = QFormLayout(grp)
        self.le_nome = QLineEdit()
        self.le_doc  = QLineEdit(); self.le_doc.setPlaceholderText("CPF ou CNPJ")
        self.le_tel  = QLineEdit()
        self.le_email= QLineEdit()
        self.le_cid  = QLineEdit()
        self.le_uf   = QLineEdit(); self.le_uf.setMaxLength(2)
        grupos = qry("SELECT id,nome FROM grupos_clientes WHERE empresa_id=? AND ativo=1 ORDER BY nome",(self.eid,),fetch=True) or []
        self.cb_grp  = QComboBox(); self.cb_grp.addItem("(sem grupo)")
        for g in grupos: self.cb_grp.addItem(g[1], userData=g[0])
        fl.addRow("Nome *:", self.le_nome)
        fl.addRow("CPF/CNPJ *:", self.le_doc)
        fl.addRow("Telefone:", self.le_tel)
        fl.addRow("E-mail:", self.le_email)
        fl.addRow("Cidade:", self.le_cid)
        fl.addRow("UF:", self.le_uf)
        fl.addRow("Grupo:", self.cb_grp)
        btn = make_btn("Salvar"); btn.clicked.connect(self._salvar)
        fl.addRow(btn)
        self.main_lay.addWidget(grp)

        filt = QWidget(); fl2 = QHBoxLayout(filt); fl2.setContentsMargins(0,0,0,0)
        self.le_busca = QLineEdit(); self.le_busca.setPlaceholderText("Nome, CPF ou cidade...")
        self.cb_fil   = QComboBox(); self.cb_fil.addItems(["Ativos","Inativos","Todos"])
        btn_f = make_btn("Buscar","secondary"); btn_f.clicked.connect(self._load)
        fl2.addWidget(self.le_busca); fl2.addWidget(self.cb_fil); fl2.addWidget(btn_f); fl2.addStretch()
        self.main_lay.addWidget(filt)

        self.tbl = make_table(["Nome","CPF/CNPJ","Telefone","E-mail","Cidade","UF","Grupo","Status"])
        self.main_lay.addWidget(self.tbl)

        btn_row = QWidget(); brl = QHBoxLayout(btn_row); brl.setContentsMargins(0,0,0,0)
        btn_ed  = make_btn("Editar","secondary"); btn_ed.clicked.connect(self._editar)
        btn_tog = make_btn("Ativar/Inativar","icon"); btn_tog.clicked.connect(self._toggle)
        brl.addWidget(btn_ed); brl.addWidget(btn_tog); brl.addStretch()
        self.main_lay.addWidget(btn_row)
        self._rows = []
        self._load()

    def _salvar(self):
        nome = self.le_nome.text().strip()
        doc  = re.sub(r'\D','',self.le_doc.text())
        if not nome or not doc: QMessageBox.warning(self,"Campos","Nome e CPF/CNPJ obrigatórios."); return
        if len(doc) not in (11,14): QMessageBox.warning(self,"Doc","CPF/CNPJ inválido."); return
        grp_id = self.cb_grp.currentData()
        res = qry("INSERT INTO clientes(empresa_id,nome,documento,telefone,email,cidade,estado,grupo_id) VALUES(?,?,?,?,?,?,?,?)",
                  (self.eid,nome,doc,self.le_tel.text(),self.le_email.text(),self.le_cid.text(),self.le_uf.text().upper(),grp_id))
        if res is True:
            self.le_nome.clear(); self.le_doc.clear(); self._load()
        elif res=="duplicate": QMessageBox.warning(self,"Duplicado","CPF/CNPJ já cadastrado.")
        else: QMessageBox.critical(self,"Erro","Erro ao salvar.")

    def _load(self):
        st = self.cb_fil.currentText()
        b  = self.le_busca.text().strip()
        sql = """SELECT c.id,c.nome,c.documento,c.telefone,c.email,c.cidade,c.estado,
                        COALESCE(g.nome,'—'),c.ativo
                 FROM clientes c LEFT JOIN grupos_clientes g ON g.id=c.grupo_id
                 WHERE c.empresa_id=?"""
        params=[self.eid]
        if st=="Ativos": sql+=" AND c.ativo=1"
        elif st=="Inativos": sql+=" AND c.ativo=0"
        if b: sql+=" AND (c.nome LIKE ? OR c.documento LIKE ? OR c.cidade LIKE ?)"; params+=[f"%{b}%"]*3
        sql+=" ORDER BY c.nome"
        self._rows = qry(sql,tuple(params),fetch=True) or []
        self.tbl.setRowCount(len(self._rows))
        for i,r in enumerate(self._rows):
            cid,nome,doc,tel,email,cid2,uf,grp,ativo = r
            vals=[nome,doc,tel or "—",email or "—",cid2 or "—",uf or "—",grp,"Ativo" if ativo else "Inativo"]
            for j,v in enumerate(vals):
                it = QTableWidgetItem(v)
                if not ativo: it.setForeground(QColor("#94a3b8"))
                self.tbl.setItem(i,j,it)

    def _editar(self):
        row = self.tbl.currentRow()
        if row < 0: return
        r = self._rows[row]
        cid,nome,doc,tel,email,cid2,uf,grp,ativo = r
        d = QDialog(self); d.setWindowTitle("Editar Cliente"); d.setMinimumWidth(400)
        fl = QFormLayout(d)
        le_nome=QLineEdit(nome or ""); le_doc=QLineEdit(doc or "")
        le_tel=QLineEdit(tel or ""); le_email=QLineEdit(email or "")
        le_cid2=QLineEdit(cid2 or ""); le_uf=QLineEdit(uf or ""); le_uf.setMaxLength(2)
        fl.addRow("Nome:",le_nome); fl.addRow("CPF/CNPJ:",le_doc)
        fl.addRow("Telefone:",le_tel); fl.addRow("E-mail:",le_email)
        fl.addRow("Cidade:",le_cid2); fl.addRow("UF:",le_uf)
        btn_sv=make_btn("Salvar"); fl.addRow(btn_sv)
        def save():
            res=qry("UPDATE clientes SET nome=?,documento=?,telefone=?,email=?,cidade=?,estado=? WHERE id=? AND empresa_id=?",
                    (le_nome.text().strip(),re.sub(r'\D','',le_doc.text()),le_tel.text(),le_email.text(),le_cid2.text(),le_uf.text().upper(),cid,self.eid))
            if res is True: d.accept(); self._load()
            elif res=="duplicate": QMessageBox.warning(d,"Duplicado","CPF/CNPJ já existe.")
        btn_sv.clicked.connect(save); d.exec()

    def _toggle(self):
        row = self.tbl.currentRow()
        if row < 0: return
        r = self._rows[row]; cid,*_,ativo = r
        qry("UPDATE clientes SET ativo=? WHERE id=? AND empresa_id=?",(0 if ativo else 1,cid,self.eid))
        self._load()

# ══════════════════════════════════════
# CADASTROS SIMPLES (Categorias, Pagamentos, Fornecedores)
# ══════════════════════════════════════
class CadastroSimplePage(BasePage):
    """Generic page for simple CRUD: categorias, pagamentos, fornecedores, grupos, supervisores, representantes"""
    def __init__(self, session, title, table, unique_field="nome", extra_fields=None, parent=None):
        super().__init__(session, parent)
        self.table_name = table
        self.unique_field = unique_field
        self.extra_fields = extra_fields or []  # list of (label, col_name)
        self.add_header(title)
        self._build()

    def _build(self):
        grp = QGroupBox("Novo Cadastro")
        fl = QFormLayout(grp)
        self.field_inputs = {}
        self.le_main = QLineEdit()
        fl.addRow(f"{self.unique_field.title()} *:", self.le_main)
        for label, col in self.extra_fields:
            if col.endswith("_pct"):
                inp = QDoubleSpinBox(); inp.setMaximum(100); inp.setSuffix(" %")
            else:
                inp = QLineEdit()
            self.field_inputs[col] = inp
            fl.addRow(f"{label}:", inp)
        btn = make_btn("Adicionar"); btn.clicked.connect(self._add)
        fl.addRow(btn)
        self.main_lay.addWidget(grp)

        self.le_busca = QLineEdit(); self.le_busca.setPlaceholderText("Buscar...")
        self.main_lay.addWidget(self.le_busca)

        headers = ["Nome"] + [l for l,c in self.extra_fields] + ["Status"]
        self.tbl = make_table(headers)
        self.main_lay.addWidget(self.tbl)

        btn_row = QWidget(); brl = QHBoxLayout(btn_row); brl.setContentsMargins(0,0,0,0)
        btn_tog = make_btn("Ativar/Inativar","icon"); btn_tog.clicked.connect(self._toggle)
        brl.addWidget(btn_tog); brl.addStretch()
        self.main_lay.addWidget(btn_row)
        self._rows = []
        self.le_busca.textChanged.connect(self._load)
        self._load()

    def _add(self):
        nome = self.le_main.text().strip()
        if not nome: QMessageBox.warning(self,"Campo","Nome obrigatório."); return
        cols = [self.unique_field, "empresa_id"] + [c for _,c in self.extra_fields]
        vals = [nome, self.eid] + [
            (inp.value() if isinstance(inp,QDoubleSpinBox) else inp.text())
            for c,inp in [(c,self.field_inputs[c]) for _,c in self.extra_fields]
        ]
        placeholders = ",".join(["?"]*len(cols))
        res = qry(f"INSERT INTO {self.table_name}({','.join(cols)}) VALUES({placeholders})", tuple(vals))
        if res is True: self.le_main.clear(); self._load()
        elif res=="duplicate": QMessageBox.warning(self,"Duplicado","Já existe.")
        else: QMessageBox.critical(self,"Erro","Erro ao salvar.")

    def _load(self):
        b = self.le_busca.text().strip()
        extra_cols = ",".join(c for _,c in self.extra_fields)
        cols_select = f"id,{self.unique_field}{','+extra_cols if extra_cols else ''},ativo"
        sql = f"SELECT {cols_select} FROM {self.table_name} WHERE empresa_id=?"
        params = [self.eid]
        if b: sql += f" AND {self.unique_field} LIKE ?"; params.append(f"%{b}%")
        sql += f" ORDER BY {self.unique_field}"
        self._rows = qry(sql,tuple(params),fetch=True) or []
        self.tbl.setRowCount(len(self._rows))
        for i,r in enumerate(self._rows):
            row_vals = list(r)[1:]  # skip id
            ativo = row_vals[-1]; row_vals = row_vals[:-1] + ["Ativo" if ativo else "Inativo"]
            for j,v in enumerate(row_vals):
                it = QTableWidgetItem(str(v) if v is not None else "—")
                if not ativo: it.setForeground(QColor("#94a3b8"))
                self.tbl.setItem(i,j,it)

    def _toggle(self):
        row = self.tbl.currentRow()
        if row < 0: return
        r = self._rows[row]; rid = r[0]; ativo = r[-1]
        qry(f"UPDATE {self.table_name} SET ativo=? WHERE id=? AND empresa_id=?",(0 if ativo else 1,rid,self.eid))
        self._load()

# ══════════════════════════════════════
# COMISSÕES PAGE
# ══════════════════════════════════════
class ComissoesPage(BasePage):
    def __init__(self, session, parent=None):
        super().__init__(session, parent)
        self.add_header("Comissões", "Gerencie e acompanhe comissões")
        self._build()

    def _build(self):
        filt = QWidget(); fl = QHBoxLayout(filt); fl.setContentsMargins(0,0,0,0)
        self.de_ini = QDateEdit(QDate(QDate.currentDate().year(),QDate.currentDate().month(),1)); self.de_ini.setCalendarPopup(True)
        self.de_fim = QDateEdit(QDate.currentDate()); self.de_fim.setCalendarPopup(True)
        fl.addWidget(QLabel("De:")); fl.addWidget(self.de_ini)
        fl.addWidget(QLabel("Até:")); fl.addWidget(self.de_fim)
        btn_f = make_btn("Atualizar","secondary"); btn_f.clicked.connect(self._load)
        fl.addWidget(btn_f); fl.addStretch()
        self.main_lay.addWidget(filt)

        tabs = QTabWidget()
        tabs.addTab(self._tab_sup(), "Supervisores")
        tabs.addTab(self._tab_rep(), "Representantes")
        self.main_lay.addWidget(tabs)

    def _tab_sup(self):
        w = QWidget(); lay = QVBoxLayout(w)
        self.tbl_sup = make_table(["Supervisor","Comissão%","Pedidos","Faturamento","Comissão R$"])
        lay.addWidget(self.tbl_sup)
        return w

    def _tab_rep(self):
        w = QWidget(); lay = QVBoxLayout(w)
        self.tbl_rep = make_table(["Representante","Região","Comissão%","Pedidos","Faturamento","Comissão R$"])
        lay.addWidget(self.tbl_rep)
        return w

    def _load(self):
        di = self.de_ini.date().toString("yyyy-MM-dd")
        df = self.de_fim.date().toString("yyyy-MM-dd")
        sups = qry("""SELECT s.nome,s.comissao_pct,COUNT(v.id),COALESCE(SUM(v.valor_total),0),COALESCE(SUM(v.comissao_supervisor),0)
                      FROM supervisores s LEFT JOIN vendas v ON v.supervisor_id=s.id AND v.status='Pago' AND v.data>=? AND v.data<=?
                      WHERE s.empresa_id=? GROUP BY s.id ORDER BY s.nome""",(di,df,self.eid),fetch=True) or []
        self.tbl_sup.setRowCount(len(sups))
        for i,r in enumerate(sups):
            nome,pct,nped,fat,com = r
            vals=[nome,f"{float(pct):.1f}%",str(nped),f"{self.cur} {float(fat):,.2f}",f"{self.cur} {float(com):,.2f}"]
            for j,v in enumerate(vals): self.tbl_sup.setItem(i,j,QTableWidgetItem(v))

        reps = qry("""SELECT r.nome,r.regiao,r.comissao_pct,COUNT(v.id),COALESCE(SUM(v.valor_total),0),COALESCE(SUM(v.comissao_representante),0)
                      FROM representantes r LEFT JOIN vendas v ON v.representante_id=r.id AND v.status='Pago' AND v.data>=? AND v.data<=?
                      WHERE r.empresa_id=? GROUP BY r.id ORDER BY r.nome""",(di,df,self.eid),fetch=True) or []
        self.tbl_rep.setRowCount(len(reps))
        for i,r in enumerate(reps):
            nome,reg,pct,nped,fat,com = r
            vals=[nome,reg or "—",f"{float(pct):.1f}%",str(nped),f"{self.cur} {float(fat):,.2f}",f"{self.cur} {float(com):,.2f}"]
            for j,v in enumerate(vals): self.tbl_rep.setItem(i,j,QTableWidgetItem(v))

# ══════════════════════════════════════
# ENTRADA NF PAGE
# ══════════════════════════════════════
class EntradaNFPage(BasePage):
    def __init__(self, session, parent=None):
        super().__init__(session, parent)
        self.nf_cart = []
        self.add_header("Entrada de Nota Fiscal", "Registre entradas de mercadoria")
        self._build()

    def _build(self):
        prods = qry("SELECT id,nome,preco_custo FROM produtos WHERE empresa_id=? AND ativo=1 ORDER BY nome",(self.eid,),fetch=True) or []
        forns = qry("SELECT nome FROM fornecedores WHERE empresa_id=? AND ativo=1 ORDER BY nome",(self.eid,),fetch=True) or []

        grp_item = QGroupBox("Adicionar Item")
        fl = QFormLayout(grp_item)
        self.cb_prod = QComboBox()
        for p in prods: self.cb_prod.addItem(p[1], userData=p)
        self.sp_qtd  = QSpinBox(); self.sp_qtd.setMinimum(1); self.sp_qtd.setMaximum(99999)
        self.sp_custo= QDoubleSpinBox(); self.sp_custo.setMaximum(9999999); self.sp_custo.setPrefix(f"{self.cur} ")
        fl.addRow("Produto:", self.cb_prod)
        fl.addRow("Quantidade:", self.sp_qtd)
        fl.addRow("Custo Unit.:", self.sp_custo)
        btn_add = make_btn("Adicionar Item"); btn_add.clicked.connect(self._add_item)
        fl.addRow(btn_add)
        self.main_lay.addWidget(grp_item)

        self.tbl_cart = make_table(["Produto","Qtd","Custo Unit.","Subtotal"])
        self.tbl_cart.setMaximumHeight(180)
        self.main_lay.addWidget(self.tbl_cart)
        self.total_lbl = QLabel("Total: —")
        self.total_lbl.setStyleSheet("font-weight:700;color:#1d4ed8;")
        self.main_lay.addWidget(self.total_lbl)

        grp_fin = QGroupBox("Finalizar Entrada")
        fl2 = QFormLayout(grp_fin)
        self.le_num_nf = QLineEdit(); self.le_num_nf.setPlaceholderText("Número da NF")
        self.cb_forn   = QComboBox(); self.cb_forn.addItem("(sem fornecedor)")
        for f in forns: self.cb_forn.addItem(f[0])
        self.te_obs_nf = QTextEdit(); self.te_obs_nf.setMaximumHeight(50)
        fl2.addRow("Nº NF:", self.le_num_nf)
        fl2.addRow("Fornecedor:", self.cb_forn)
        fl2.addRow("Observação:", self.te_obs_nf)
        btn_fin = make_btn("Registrar Entrada"); btn_fin.clicked.connect(self._registrar)
        fl2.addRow(btn_fin)
        self.main_lay.addWidget(grp_fin)

    def _add_item(self):
        if self.cb_prod.count()==0: return
        prod = self.cb_prod.currentData()
        if not prod: return
        pid,nome,_ = prod
        self.nf_cart.append({"id":pid,"nome":nome,"qtd":self.sp_qtd.value(),"custo":self.sp_custo.value()})
        self._refresh_cart()

    def _refresh_cart(self):
        self.tbl_cart.setRowCount(len(self.nf_cart))
        total=0
        for i,it in enumerate(self.nf_cart):
            sub=it["custo"]*it["qtd"]; total+=sub
            vals=[it["nome"],str(it["qtd"]),f"{self.cur} {it['custo']:.2f}",f"{self.cur} {sub:.2f}"]
            for j,v in enumerate(vals): self.tbl_cart.setItem(i,j,QTableWidgetItem(v))
        self.total_lbl.setText(f"Total NF: {self.cur} {total:,.2f}")

    def _registrar(self):
        if not self.nf_cart: QMessageBox.warning(self,"Items","Adicione pelo menos um item."); return
        total=sum(it["custo"]*it["qtd"] for it in self.nf_cart)
        forn=self.cb_forn.currentText(); forn=None if "(sem fornecedor)" in forn else forn
        eid_nf=qry("INSERT INTO entradas_nf(empresa_id,numero_nf,fornecedor_nome,valor_total,observacao) VALUES(?,?,?,?,?)",
                   (self.eid,self.le_num_nf.text() or None,forn,total,self.te_obs_nf.toPlainText()),returning=True)
        if eid_nf:
            for it in self.nf_cart:
                qry("INSERT INTO itens_entrada_nf(empresa_id,entrada_id,produto_id,produto_nome,quantidade,preco_custo) VALUES(?,?,?,?,?,?)",
                    (self.eid,eid_nf,it["id"],it["nome"],it["qtd"],it["custo"]))
                qry("UPDATE produtos SET estoque_atual=estoque_atual+?,preco_custo=? WHERE id=? AND empresa_id=?",
                    (it["qtd"],it["custo"],it["id"],self.eid))
                qry("INSERT INTO movimentacoes_estoque(empresa_id,produto_id,tipo,quantidade,motivo,usuario_nome) VALUES(?,?,'Entrada',?,?,?)",
                    (self.eid,it["id"],it["qtd"],f"NF {self.le_num_nf.text() or eid_nf}",self.session["usuario_nome"]))
            self.nf_cart=[]; self._refresh_cart()
            QMessageBox.information(self,"Sucesso",f"Entrada NF #{eid_nf} registrada!")
        else:
            QMessageBox.critical(self,"Erro","Erro ao registrar.")

# ══════════════════════════════════════
# NOTIFICAÇÕES PAGE
# ══════════════════════════════════════
class NotifPage(BasePage):
    def __init__(self, session, parent=None):
        super().__init__(session, parent)
        self.add_header("Notificações")
        self._build()

    def _build(self):
        btn_all = make_btn("Marcar todas como lidas","secondary"); btn_all.clicked.connect(self._marcar_todas)
        self.main_lay.addWidget(btn_all)
        self.tbl = make_table(["Título","Mensagem","Tipo","Data","Lida"])
        self.main_lay.addWidget(self.tbl)
        btn_lida = make_btn("Marcar Selecionada como Lida","success"); btn_lida.clicked.connect(self._marcar)
        self.main_lay.addWidget(btn_lida)
        self._rows=[]
        self._load()

    def _load(self):
        self._rows = qry("SELECT id,titulo,mensagem,tipo,lida,strftime('%d/%m/%Y %H:%M',criado_em) FROM notificacoes WHERE empresa_id=? ORDER BY criado_em DESC LIMIT 50",(self.eid,),fetch=True) or []
        self.tbl.setRowCount(len(self._rows))
        for i,r in enumerate(self._rows):
            nid,titulo,msg,tipo,lida,criado = r
            vals=[titulo,msg or "—",tipo,criado,"Sim" if lida else "Não"]
            for j,v in enumerate(vals):
                it=QTableWidgetItem(v)
                if not lida: it.setForeground(QColor("#1d4ed8"))
                self.tbl.setItem(i,j,it)

    def _marcar_todas(self):
        qry("UPDATE notificacoes SET lida=1 WHERE empresa_id=?",(self.eid,)); self._load()

    def _marcar(self):
        row=self.tbl.currentRow()
        if row<0: return
        nid=self._rows[row][0]
        qry("UPDATE notificacoes SET lida=1 WHERE id=? AND empresa_id=?",(nid,self.eid)); self._load()

# ══════════════════════════════════════
# LOG PAGE
# ══════════════════════════════════════
class LogPage(BasePage):
    def __init__(self, session, parent=None):
        super().__init__(session, parent)
        self.add_header("Log de Ações", "Auditoria de operações")
        self._build()

    def _build(self):
        filt=QWidget(); fl=QHBoxLayout(filt); fl.setContentsMargins(0,0,0,0)
        self.de_ini=QDateEdit(QDate.currentDate().addDays(-7)); self.de_ini.setCalendarPopup(True)
        self.le_usr=QLineEdit(); self.le_usr.setPlaceholderText("Usuário...")
        btn_f=make_btn("Buscar","secondary"); btn_f.clicked.connect(self._load)
        fl.addWidget(QLabel("De:")); fl.addWidget(self.de_ini)
        fl.addWidget(QLabel("Usuário:")); fl.addWidget(self.le_usr); fl.addWidget(btn_f); fl.addStretch()
        self.main_lay.addWidget(filt)
        self.tbl=make_table(["Usuário","Ação","Detalhes","Data"])
        self.main_lay.addWidget(self.tbl)
        self._load()

    def _load(self):
        di=self.de_ini.date().toString("yyyy-MM-dd")
        usr=self.le_usr.text().strip()
        sql="SELECT usuario_nome,acao,detalhes,strftime('%d/%m/%Y %H:%M',criado_em) FROM log_acoes WHERE empresa_id=? AND criado_em>=?"
        params=[self.eid,di]
        if usr: sql+=" AND usuario_nome LIKE ?"; params.append(f"%{usr}%")
        sql+=" ORDER BY criado_em DESC LIMIT 200"
        rows=qry(sql,tuple(params),fetch=True) or []
        self.tbl.setRowCount(len(rows))
        for i,r in enumerate(rows):
            for j,v in enumerate(r): self.tbl.setItem(i,j,QTableWidgetItem(str(v or "—")))

# ══════════════════════════════════════
# CONFIGURAÇÕES PAGE
# ══════════════════════════════════════
class ConfigPage(BasePage):
    def __init__(self, session, parent=None):
        super().__init__(session, parent)
        self.add_header("Configurações", "Empresa, usuários e senha")
        self._build()

    def _build(self):
        tabs=QTabWidget()
        tabs.addTab(self._empresa_tab(),"Empresa")
        tabs.addTab(self._senha_tab(),"Minha Senha")
        if self.session["usuario_perfil"]=="admin":
            tabs.addTab(self._usuarios_tab(),"Usuários")
        self.main_lay.addWidget(tabs)

    def _empresa_tab(self):
        w=QWidget(); fl=QFormLayout(w)
        er=qry("SELECT nome,moeda FROM empresas WHERE id=?",(self.eid,),fetch=True)
        nome_v=er[0][0] if er else ""; moeda_v=er[0][1] if er else "R$"
        self.le_emp_nome=QLineEdit(nome_v)
        self.cb_moeda=QComboBox(); self.cb_moeda.addItems(["R$","$","€","£"])
        idx=self.cb_moeda.findText(moeda_v)
        if idx>=0: self.cb_moeda.setCurrentIndex(idx)
        fl.addRow("Nome *:",self.le_emp_nome)
        fl.addRow("Moeda:",self.cb_moeda)
        btn=make_btn("Salvar"); btn.clicked.connect(self._salvar_empresa)
        fl.addRow(btn)
        return w

    def _salvar_empresa(self):
        nome=self.le_emp_nome.text().strip()
        if not nome: QMessageBox.warning(self,"Campo","Nome obrigatório."); return
        qry("UPDATE empresas SET nome=?,moeda=? WHERE id=?",(nome,self.cb_moeda.currentText(),self.eid))
        self.session["empresa_nome"]=nome; self.session["empresa_moeda"]=self.cb_moeda.currentText()
        QMessageBox.information(self,"Salvo","Configurações salvas!")

    def _senha_tab(self):
        w=QWidget(); fl=QFormLayout(w)
        self.le_atual=QLineEdit(); self.le_atual.setEchoMode(QLineEdit.EchoMode.Password)
        self.le_nova =QLineEdit(); self.le_nova.setEchoMode(QLineEdit.EchoMode.Password)
        self.le_conf =QLineEdit(); self.le_conf.setEchoMode(QLineEdit.EchoMode.Password)
        fl.addRow("Senha atual:",self.le_atual)
        fl.addRow("Nova senha:",self.le_nova)
        fl.addRow("Confirmar:",self.le_conf)
        btn=make_btn("Alterar Senha"); btn.clicked.connect(self._alterar_senha)
        fl.addRow(btn)
        return w

    def _alterar_senha(self):
        atual=self.le_atual.text(); nova=self.le_nova.text(); conf=self.le_conf.text()
        if not all([atual,nova,conf]): QMessageBox.warning(self,"Campos","Preencha todos os campos."); return
        if nova!=conf: QMessageBox.warning(self,"Senha","As senhas não conferem."); return
        r=qry("SELECT id FROM usuarios WHERE id=? AND senha_hash=?",(self.session["usuario_id"],hash_pw(atual)),fetch=True)
        if not r: QMessageBox.warning(self,"Senha","Senha atual incorreta."); return
        qry("UPDATE usuarios SET senha_hash=? WHERE id=?",(hash_pw(nova),self.session["usuario_id"]))
        QMessageBox.information(self,"Sucesso","Senha alterada!")
        self.le_atual.clear(); self.le_nova.clear(); self.le_conf.clear()

    def _usuarios_tab(self):
        w=QWidget(); lay=QVBoxLayout(w)
        grp=QGroupBox("Novo Usuário")
        fl=QFormLayout(grp)
        self.le_un=QLineEdit(); self.le_ue=QLineEdit()
        self.le_us=QLineEdit(); self.le_us.setEchoMode(QLineEdit.EchoMode.Password)
        self.cb_up=QComboBox(); self.cb_up.addItems(["operador","admin"])
        fl.addRow("Nome *:",self.le_un)
        fl.addRow("E-mail *:",self.le_ue)
        fl.addRow("Senha *:",self.le_us)
        fl.addRow("Perfil:",self.cb_up)
        btn=make_btn("Criar Usuário"); btn.clicked.connect(self._criar_usuario)
        fl.addRow(btn)
        lay.addWidget(grp)
        self.tbl_u=make_table(["Nome","E-mail","Perfil","Status"])
        lay.addWidget(self.tbl_u)
        btn_tog=make_btn("Ativar/Inativar","icon"); btn_tog.clicked.connect(self._tog_user)
        lay.addWidget(btn_tog)
        self._usuarios=[]
        self._load_usuarios()
        return w

    def _criar_usuario(self):
        un=self.le_un.text().strip(); ue=self.le_ue.text().strip().lower(); us=self.le_us.text()
        if not all([un,ue,us]): QMessageBox.warning(self,"Campos","Preencha todos os campos."); return
        res=qry("INSERT INTO usuarios(empresa_id,nome,email,senha_hash,perfil) VALUES(?,?,?,?,?)",
                (self.eid,un,ue,hash_pw(us),self.cb_up.currentText()))
        if res is True: self.le_un.clear(); self.le_ue.clear(); self.le_us.clear(); self._load_usuarios()
        elif res=="duplicate": QMessageBox.warning(self,"Duplicado","E-mail já existe.")

    def _load_usuarios(self):
        self._usuarios=qry("SELECT id,nome,email,perfil,ativo FROM usuarios WHERE empresa_id=? ORDER BY nome",(self.eid,),fetch=True) or []
        self.tbl_u.setRowCount(len(self._usuarios))
        for i,r in enumerate(self._usuarios):
            uid,nome,email,perfil,ativo=r
            vals=[nome,email,perfil,"Ativo" if ativo else "Inativo"]
            for j,v in enumerate(vals):
                it=QTableWidgetItem(v)
                if not ativo: it.setForeground(QColor("#94a3b8"))
                self.tbl_u.setItem(i,j,it)

    def _tog_user(self):
        row=self.tbl_u.currentRow()
        if row<0: return
        r=self._usuarios[row]; uid,_,_,_,ativo=r
        if uid==self.session["usuario_id"]: QMessageBox.warning(self,"Ops","Você não pode inativar a si mesmo."); return
        qry("UPDATE usuarios SET ativo=? WHERE id=? AND empresa_id=?",(0 if ativo else 1,uid,self.eid))
        self._load_usuarios()

# ══════════════════════════════════════
# MAIN WINDOW
# ══════════════════════════════════════
MENU_STRUCTURE = [
    ("Vendas", [
        ("Dashboard",            "dashboard"),
        ("Pedidos",              "pedidos"),
        ("Histórico de Pedidos", "historico"),
    ]),
    ("Financeiro", [
        ("Contas a Receber",     "contas_receber"),
        ("Despesas",             "despesas"),
        ("Comissões",            "comissoes"),
    ]),
    ("Cadastros", [
        ("Categorias",           "categorias"),
        ("Formas de Pagamento",  "pagamentos"),
        ("Grupos de Clientes",   "grupos"),
        ("Representantes",       "representantes"),
        ("Supervisores",         "supervisores"),
        ("Fornecedores",         "fornecedores"),
        ("Clientes",             "clientes"),
    ]),
    ("Movimentação", [
        ("Estoque",              "estoque"),
        ("Entrada NF",           "entrada_nf"),
    ]),
    ("Sistema", [
        ("Notificações",         "notificacoes"),
        ("Log de Ações",         "log"),
        ("Configurações",        "config"),
    ]),
]

class MainWindow(QMainWindow):
    def __init__(self, session):
        super().__init__()
        self.session = session
        self.setWindowTitle(f"ERP Pro — {session['empresa_nome']}")
        self.setMinimumSize(1100, 700)
        self.resize(1280, 800)
        self.setStyleSheet(STYLE)

        central = QWidget()
        self.setCentralWidget(central)
        root_lay = QHBoxLayout(central)
        root_lay.setContentsMargins(0,0,0,0)
        root_lay.setSpacing(0)

        # Sidebar
        self.sidebar = QWidget(); self.sidebar.setObjectName("sidebar")
        sidebar_lay = QVBoxLayout(self.sidebar)
        sidebar_lay.setContentsMargins(0,0,0,0)
        sidebar_lay.setSpacing(0)

        brand = QLabel("ERP <span style='color:#3b82f6'>Pro</span>")
        brand.setObjectName("brand"); brand.setTextFormat(Qt.TextFormat.RichText)
        sidebar_lay.addWidget(brand)

        tenant_lbl = QLabel(session["empresa_nome"])
        tenant_lbl.setObjectName("tenant")
        tenant_lbl.setWordWrap(True)
        sidebar_lay.addWidget(tenant_lbl)

        # Nav scroll
        nav_scroll = QScrollArea(); nav_scroll.setWidgetResizable(True)
        nav_scroll.setFrameShape(QFrame.Shape.NoFrame)
        nav_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        nav_scroll.setStyleSheet("background:transparent;border:none;")
        nav_inner = QWidget(); nav_inner.setStyleSheet("background:transparent;")
        self.nav_lay = QVBoxLayout(nav_inner)
        self.nav_lay.setContentsMargins(0,0,0,0)
        self.nav_lay.setSpacing(0)

        self.nav_buttons = {}
        for group_label, items in MENU_STRUCTURE:
            grp_lbl = QLabel(group_label.upper())
            grp_lbl.setObjectName("nav_group")
            self.nav_lay.addWidget(grp_lbl)
            for label, key in items:
                btn = QPushButton(f"  {label}")
                btn.setProperty("class","nav_item")
                btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
                btn.clicked.connect(lambda _, k=key: self.navigate(k))
                self.nav_buttons[key] = btn
                self.nav_lay.addWidget(btn)

        self.nav_lay.addStretch()
        nav_scroll.setWidget(nav_inner)
        sidebar_lay.addWidget(nav_scroll)

        # User / logout
        sep2 = QFrame(); sep2.setFrameShape(QFrame.Shape.HLine)
        sep2.setStyleSheet("color:#1e293b;")
        sidebar_lay.addWidget(sep2)

        user_lbl = QLabel(f"{session['usuario_nome']} · {session['usuario_perfil']}")
        user_lbl.setObjectName("user_info")
        sidebar_lay.addWidget(user_lbl)

        logout_btn = QPushButton("  Sair"); logout_btn.setObjectName("logout_btn")
        logout_btn.clicked.connect(self.logout)
        sidebar_lay.addWidget(logout_btn)

        ver_lbl = QLabel("v9.0"); ver_lbl.setObjectName("version_lbl")
        sidebar_lay.addWidget(ver_lbl)

        root_lay.addWidget(self.sidebar)

        # Content
        self.content_scroll = QScrollArea()
        self.content_scroll.setWidgetResizable(True)
        self.content_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.content_scroll.setObjectName("content_area")
        root_lay.addWidget(self.content_scroll)

        self._current_page = None
        self.navigate("dashboard")

        # Notif timer
        self._notif_timer = QTimer(self)
        self._notif_timer.timeout.connect(self._check_alerts)
        self._notif_timer.start(60000)
        self._check_alerts()

    def navigate(self, key):
        # Update nav styles
        for k, btn in self.nav_buttons.items():
            if k == key:
                btn.setProperty("class","nav_item_active")
            else:
                btn.setProperty("class","nav_item")
            btn.style().unpolish(btn); btn.style().polish(btn)

        eid = self.session["empresa_id"]

        pages = {
            "dashboard":      lambda: DashboardPage(self.session),
            "pedidos":        lambda: PedidosPage(self.session),
            "historico":      lambda: HistoricoPage(self.session),
            "contas_receber": lambda: ContasReceberPage(self.session),
            "despesas":       lambda: DespesasPage(self.session),
            "comissoes":      lambda: ComissoesPage(self.session),
            "estoque":        lambda: EstoquePage(self.session),
            "entrada_nf":     lambda: EntradaNFPage(self.session),
            "clientes":       lambda: ClientesPage(self.session),
            "notificacoes":   lambda: NotifPage(self.session),
            "log":            lambda: LogPage(self.session),
            "config":         lambda: ConfigPage(self.session),
            "categorias":     lambda: CadastroSimplePage(self.session,"Categorias","categorias"),
            "pagamentos":     lambda: CadastroSimplePage(self.session,"Formas de Pagamento","pagamentos"),
            "grupos":         lambda: CadastroSimplePage(self.session,"Grupos de Clientes","grupos_clientes",
                                                         extra_fields=[("Desconto Padrão","desconto_padrao")]),
            "supervisores":   lambda: CadastroSimplePage(self.session,"Supervisores","supervisores",
                                                         extra_fields=[("E-mail","email"),("Telefone","telefone"),("Comissão %","comissao_pct")]),
            "representantes": lambda: CadastroSimplePage(self.session,"Representantes","representantes",
                                                         extra_fields=[("E-mail","email"),("Telefone","telefone"),("Região","regiao"),("Comissão %","comissao_pct")]),
            "fornecedores":   lambda: CadastroSimplePage(self.session,"Fornecedores","fornecedores",
                                                         extra_fields=[("CNPJ","documento"),("Telefone","telefone"),("E-mail","email"),("Contato","contato")]),
        }

        if self._current_page:
            self._current_page.deleteLater()

        page_fn = pages.get(key)
        if page_fn:
            page = page_fn()
            wrapper = QWidget()
            wl = QVBoxLayout(wrapper); wl.setContentsMargins(0,0,0,0)
            wl.addWidget(page)
            wl.addStretch()
            self.content_scroll.setWidget(wrapper)
            self._current_page = page

    def _check_alerts(self):
        eid = self.session["empresa_id"]
        low = qry("SELECT nome FROM produtos WHERE empresa_id=? AND ativo=1 AND estoque_atual<=estoque_minimo",(eid,),fetch=True)
        if low:
            ex = qry("SELECT COUNT(*) FROM notificacoes WHERE empresa_id=? AND tipo='estoque' AND lida=0",(eid,),fetch=True)
            if ex and ex[0][0]==0:
                qry("INSERT INTO notificacoes(empresa_id,titulo,mensagem,tipo) VALUES(?,?,?,'estoque')",
                    (eid,f"{len(low)} produto(s) com estoque baixo",", ".join(p[0] for p in low[:5])))
        venc=qry("SELECT COUNT(*) FROM contas_receber WHERE empresa_id=? AND status='Pendente' AND vencimento<=date('now')",(eid,),fetch=True)
        if venc and venc[0][0]>0:
            ex2=qry("SELECT COUNT(*) FROM notificacoes WHERE empresa_id=? AND tipo='receber' AND lida=0",(eid,),fetch=True)
            if ex2 and ex2[0][0]==0:
                qry("INSERT INTO notificacoes(empresa_id,titulo,mensagem,tipo) VALUES(?,?,?,'receber')",
                    (eid,f"{venc[0][0]} conta(s) a receber vencida(s)","Verifique Contas a Receber."))

    def logout(self):
        self.session.clear()
        self.close()
        show_login()

def show_login():
    dlg = LoginDialog()
    if dlg.exec() == QDialog.DialogCode.Accepted and dlg.result_data:
        win = MainWindow(dlg.result_data)
        win.show()
        app._main_win = win

# ══════════════════════════════════════
# ENTRY POINT
# ══════════════════════════════════════
if __name__ == "__main__":
    init_db()
    app = QApplication(sys.argv)
    app.setApplicationName("ERP Pro")

    # Font
    font = QFont("Segoe UI", 10)
    app.setFont(font)

    show_login()
    sys.exit(app.exec())