import os
import sqlite3
import tkinter as tk
from tkinter import messagebox, filedialog
import ttkbootstrap as ttk
from ttkbootstrap.constants import *

class Database:
    def __init__(self, db_path='documents.db'):
        self.conn = sqlite3.connect(db_path)
        self.cursor = self.conn.cursor()
        self._create_tables()

    def _create_tables(self):
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            subject TEXT,
            topic TEXT,
            file_path TEXT UNIQUE,
            content TEXT)''')
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS tags (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE)''')
        self.cursor.execute('''CREATE TABLE IF NOT EXISTS document_tags (
            doc_id INTEGER, tag_id INTEGER,
            FOREIGN KEY(doc_id) REFERENCES documents(id) ON DELETE CASCADE,
            FOREIGN KEY(tag_id) REFERENCES tags(id) ON DELETE CASCADE,
            PRIMARY KEY (doc_id, tag_id))''')
        self.conn.commit()

    def add_document(self, title, subject, topic, file_path, tags_str, content=''):
        try:
            self.cursor.execute('INSERT INTO documents (title, subject, topic, file_path, content) VALUES (?,?,?,?,?)',
                                (title, subject, topic, file_path, content))
            doc_id = self.cursor.lastrowid
            if tags_str.strip():
                for tag_name in [t.strip() for t in tags_str.split(',') if t.strip()]:
                    self.cursor.execute('INSERT OR IGNORE INTO tags (name) VALUES (?)', (tag_name,))
                    tag_id = self.cursor.execute('SELECT id FROM tags WHERE name = ?', (tag_name,)).fetchone()[0]
                    self.cursor.execute('INSERT INTO document_tags (doc_id, tag_id) VALUES (?, ?)', (doc_id, tag_id))
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            messagebox.showerror("Ошибка", "Документ с таким путём уже существует")
            return False

    def update_document(self, doc_id, title, subject, topic, file_path, tags_str, content=''):
        try:
            self.cursor.execute('UPDATE documents SET title=?, subject=?, topic=?, file_path=?, content=? WHERE id=?',
                                (title, subject, topic, file_path, content, doc_id))
            self.cursor.execute('DELETE FROM document_tags WHERE doc_id=?', (doc_id,))
            if tags_str.strip():
                for tag_name in [t.strip() for t in tags_str.split(',') if t.strip()]:
                    self.cursor.execute('INSERT OR IGNORE INTO tags (name) VALUES (?)', (tag_name,))
                    tag_id = self.cursor.execute('SELECT id FROM tags WHERE name = ?', (tag_name,)).fetchone()[0]
                    self.cursor.execute('INSERT INTO document_tags (doc_id, tag_id) VALUES (?, ?)', (doc_id, tag_id))
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            messagebox.showerror("Ошибка", "Документ с таким путём уже существует")
            return False

    def delete_document(self, doc_id):
        self.cursor.execute('DELETE FROM documents WHERE id=?', (doc_id,))
        self.conn.commit()

    def search_documents(self, search_text='', subject='', topic='', tag=''):
        query = '''SELECT DISTINCT d.id, d.title, d.subject, d.topic, d.file_path,
                          GROUP_CONCAT(t.name, ', ') as tags
                   FROM documents d
                   LEFT JOIN document_tags dt ON d.id = dt.doc_id
                   LEFT JOIN tags t ON dt.tag_id = t.id WHERE 1=1'''
        params = []
        if search_text:
            query += ' AND (LOWER(d.title) LIKE LOWER(?) OR LOWER(d.subject) LIKE LOWER(?) OR LOWER(d.topic) LIKE LOWER(?) OR LOWER(d.content) LIKE LOWER(?) OR LOWER(t.name) LIKE LOWER(?))'
            like = f'%{search_text}%'
            params.extend([like, like, like, like, like])
        if subject:
            query += ' AND d.subject = ?'
            params.append(subject)
        if topic:
            query += ' AND d.topic = ?'
            params.append(topic)
        if tag:
            query += ' AND t.name = ?'
            params.append(tag)
        query += ' GROUP BY d.id ORDER BY d.title'
        return self.cursor.execute(query, params).fetchall()

    def get_document(self, doc_id):
        doc = self.cursor.execute('SELECT id, title, subject, topic, file_path, content FROM documents WHERE id=?', (doc_id,)).fetchone()
        if doc:
            tags = self.cursor.execute('SELECT GROUP_CONCAT(name, ", ") FROM tags JOIN document_tags ON tags.id = document_tags.tag_id WHERE document_tags.doc_id = ?', (doc_id,)).fetchone()[0] or ''
            return doc + (tags,)
        return None

    def get_all_subjects(self):
        return [r[0] for r in self.cursor.execute('SELECT DISTINCT subject FROM documents WHERE subject IS NOT NULL AND subject != ""')]

    def get_all_topics(self):
        return [r[0] for r in self.cursor.execute('SELECT DISTINCT topic FROM documents WHERE topic IS NOT NULL AND topic != ""')]

    def get_all_tags(self):
        return [r[0] for r in self.cursor.execute('SELECT name FROM tags ORDER BY name')]

    def close(self):
        self.conn.close()

class DocumentaryDominator(ttk.Window):
    def __init__(self):
        super().__init__(themename="litera")
        self.title("Documentary Dominator")
        self.geometry("1200x700")
        self.minsize(1000, 600)
        self.option_add("*Font", "Montserrat 10")
        self.db = Database()
        self.search_var = tk.StringVar()
        self.subject_var = tk.StringVar()
        self.topic_var = tk.StringVar()
        self.tag_var = tk.StringVar()
        self.create_widgets()
        self.load_documents()
        self.update_filter_lists()
        self.protocol("WM_DELETE_WINDOW", self.on_closing)

    def create_widgets(self):
        top = ttk.Frame(self, padding="10")
        top.pack(fill=X)
        ttk.Label(top, text="🔍 Поиск:", font=("Montserrat", 10, "bold")).grid(row=0, column=0, padx=5, pady=5, sticky=W)
        self.search_entry = ttk.Entry(top, textvariable=self.search_var, width=60)
        self.search_entry.grid(row=0, column=1, padx=5, pady=5, sticky=W+E)
        self.search_entry.bind('<Return>', lambda _: self.load_documents())
        self.search_entry.bind('<Control-a>', lambda _: self.search_entry.select_range(0, 'end'))
        self.search_entry.bind('<Control-A>', lambda _: self.search_entry.select_range(0, 'end'))
        ttk.Button(top, text="Найти", command=self.load_documents, bootstyle="primary").grid(row=0, column=2, padx=5, pady=5)

        filt = ttk.LabelFrame(self, text="Фильтры")
        filt.pack(fill=X, padx=10, pady=5)
        ttk.Label(filt, text="Предмет:").grid(row=0, column=0, padx=5, pady=5, sticky=W)
        self.subject_combo = ttk.Combobox(filt, textvariable=self.subject_var, state="readonly", width=30)
        self.subject_combo.grid(row=0, column=1, padx=5, pady=5, sticky=W)
        ttk.Label(filt, text="Тема:").grid(row=1, column=0, padx=5, pady=5, sticky=W)
        self.topic_combo = ttk.Combobox(filt, textvariable=self.topic_var, state="readonly", width=30)
        self.topic_combo.grid(row=1, column=1, padx=5, pady=5, sticky=W)
        ttk.Label(filt, text="Тег:").grid(row=2, column=0, padx=5, pady=5, sticky=W)
        self.tag_combo = ttk.Combobox(filt, textvariable=self.tag_var, state="readonly", width=30)
        self.tag_combo.grid(row=2, column=1, padx=5, pady=5, sticky=W)
        ttk.Button(filt, text="Сбросить", command=self.clear_filters, bootstyle="secondary").grid(row=3, column=1, padx=5, pady=10, sticky=W)
        for cb in (self.subject_combo, self.topic_combo, self.tag_combo):
            cb.bind('<<ComboboxSelected>>', lambda _: self.load_documents())

        btn = ttk.Frame(self, padding="10")
        btn.pack(fill=X)
        for (txt, cmd, style) in [("➕ Добавить", self.add_document_dialog, "success-outline"),
                                   ("✏️ Редактировать", self.edit_document_dialog, "info-outline"),
                                   ("🗑️ Удалить", self.delete_document, "danger-outline"),
                                   ("📂 Открыть", self.open_file, "warning-outline"),
                                   ("📥 Импорт из папки", self.import_folder, "primary-outline")]:
            ttk.Button(btn, text=txt, command=cmd, bootstyle=style).pack(side=LEFT, padx=5)

        main = ttk.Frame(self)
        main.pack(fill=BOTH, expand=True, padx=10, pady=10)
        left = ttk.Frame(main)
        left.pack(side=LEFT, fill=BOTH, expand=True)

        cols = ('num', 'title', 'subject', 'topic', 'tags', 'file_path')
        self.tree = ttk.Treeview(left, columns=cols, show='headings', bootstyle="primary", height=15)
        self.tree.heading('num', text='№')
        self.tree.heading('title', text='Название')
        self.tree.heading('subject', text='Предмет')
        self.tree.heading('topic', text='Тема')
        self.tree.heading('tags', text='Теги')
        self.tree.heading('file_path', text='Путь к файлу')
        self.tree.column('num', width=50, anchor=CENTER)
        self.tree.column('title', width=200)
        self.tree.column('subject', width=120)
        self.tree.column('topic', width=120)
        self.tree.column('tags', width=150)
        self.tree.column('file_path', width=300)
        self.tree.tag_configure('oddrow', background='#f2f2f2')
        self.tree.tag_configure('evenrow', background='#ffffff')

        sb = ttk.Scrollbar(left, orient=VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.grid(row=0, column=0, sticky='nsew')
        sb.grid(row=0, column=1, sticky='ns')
        left.grid_rowconfigure(0, weight=1)
        left.grid_columnconfigure(0, weight=1)

        right = ttk.Frame(main, width=300)
        right.pack(side=RIGHT, fill=Y, padx=(10,0))
        right.pack_propagate(False)
        ttk.Label(right, text="Предпросмотр", font=("Montserrat",12,"bold")).pack(pady=5)
        self.preview = tk.Text(right, wrap=WORD, bg="#f9f9f9", fg="#333333", insertbackground="#333333", relief=FLAT, font=("Montserrat",9))
        self.preview.pack(fill=BOTH, expand=True)
        self.tree.bind('<<TreeviewSelect>>', self.on_select)

        self.status = ttk.Label(self, text="Готово", relief=SUNKEN, anchor=W)
        self.status.pack(side=BOTTOM, fill=X)

        def tooltip(w, t):
            def enter(e):
                x, y, _, _ = w.bbox("insert")
                x += w.winfo_rootx() + 25
                y += w.winfo_rooty() + 25
                self.tip = tk.Toplevel(w)
                self.tip.wm_overrideredirect(True)
                self.tip.wm_geometry(f"+{x}+{y}")
                ttk.Label(self.tip, text=t, background="#ffffe0", foreground="black", relief="solid", borderwidth=1).pack()
            def leave(e):
                if hasattr(self, 'tip'): self.tip.destroy()
            w.bind('<Enter>', enter)
            w.bind('<Leave>', leave)
        tooltip(self.search_entry, "Введите текст для поиска по всем полям (регистр не важен)")
        tooltip(self.subject_combo, "Фильтр по предмету")
        tooltip(self.topic_combo, "Фильтр по теме")
        tooltip(self.tag_combo, "Фильтр по тегу")

    def on_select(self, _):
        sel = self.tree.selection()
        if not sel: return
        item = self.tree.item(sel[0])
        doc_id = item['values'][-1] if len(item['values']) > 6 else None  # последний скрытый столбец с реальным id
        if doc_id:
            doc = self.db.get_document(doc_id)
            if doc and doc[4] and doc[4].lower().endswith('.txt'):
                try:
                    with open(doc[4], 'r', encoding='utf-8') as f:
                        self.preview.delete(1.0, END)
                        self.preview.insert(1.0, f.read(2000))
                except Exception as e:
                    self.preview.delete(1.0, END)
                    self.preview.insert(1.0, f"Ошибка чтения файла:\n{e}")
            else:
                self.preview.delete(1.0, END)
                self.preview.insert(1.0, "Предпросмотр доступен только для текстовых файлов (.txt)")

    def load_documents(self):
        s = self.search_var.get().strip()
        subj = self.subject_var.get() if self.subject_var.get() != "Все" else ''
        top = self.topic_var.get() if self.topic_var.get() != "Все" else ''
        tag = self.tag_var.get() if self.tag_var.get() != "Все" else ''
        docs = self.db.search_documents(s, subj, top, tag)
        for r in self.tree.get_children():
            self.tree.delete(r)
        for i, d in enumerate(docs, start=1):
            # d = (id, title, subject, topic, file_path, tags)
            values = (i, d[1], d[2], d[3], d[5], d[4], d[0])  # последний элемент - реальный id (скрыт)
            self.tree.insert('', END, values=values, tags=('evenrow' if i%2==0 else 'oddrow'))
        self.status.config(text=f"Найдено документов: {len(docs)}")

    def update_filter_lists(self):
        self.subject_combo['values'] = ['Все'] + self.db.get_all_subjects()
        self.topic_combo['values'] = ['Все'] + self.db.get_all_topics()
        self.tag_combo['values'] = ['Все'] + self.db.get_all_tags()
        self.subject_var.set('Все'); self.topic_var.set('Все'); self.tag_var.set('Все')

    def clear_filters(self):
        self.search_var.set('')
        self.subject_var.set('Все'); self.topic_var.set('Все'); self.tag_var.set('Все')
        self.load_documents()

    def get_selected_doc_id(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Внимание", "Выберите документ из списка")
            return None
        item = self.tree.item(sel[0])
        # реальный id хранится в последнем столбце (индекс 6, но в values 7 элементов)
        return item['values'][-1] if len(item['values']) > 6 else None

    def add_document_dialog(self):
        Dialog(self, "Добавить документ", self.db, on_save_callback=self.load_documents)

    def edit_document_dialog(self):
        doc_id = self.get_selected_doc_id()
        if doc_id:
            data = self.db.get_document(doc_id)
            if data:
                Dialog(self, "Редактировать документ", self.db, data, self.load_documents)

    def delete_document(self):
        doc_id = self.get_selected_doc_id()
        if doc_id and messagebox.askyesno("Подтверждение", "Удалить документ?"):
            self.db.delete_document(doc_id)
            self.load_documents()
            self.update_filter_lists()

    def open_file(self):
        doc_id = self.get_selected_doc_id()
        if doc_id:
            doc = self.db.get_document(doc_id)
            if doc and doc[4]:
                if os.path.exists(doc[4]):
                    os.startfile(doc[4])
                else:
                    messagebox.showerror("Ошибка", "Файл не найден")
            else:
                messagebox.showwarning("Внимание", "Путь к файлу не указан")

    def import_folder(self):
        folder = filedialog.askdirectory(title="Выберите папку для импорта")
        if not folder: return
        added = skipped = 0
        for root, _, files in os.walk(folder):
            for f in files:
                if f.lower().endswith(('.txt','.pdf','.docx')):
                    path = os.path.join(root, f)
                    if self.db.add_document(os.path.splitext(f)[0], "", "", path, "", ""):
                        added += 1
                    else:
                        skipped += 1
        messagebox.showinfo("Импорт завершён", f"Добавлено: {added}\nПропущено (дубликаты): {skipped}")
        self.load_documents()
        self.update_filter_lists()

    def on_closing(self):
        self.db.close()
        self.destroy()

class Dialog(ttk.Toplevel):
    def __init__(self, parent, title, db, doc_data=None, on_save_callback=None):
        super().__init__(parent)
        self.parent = parent
        self.db = db
        self.doc_data = doc_data
        self.callback = on_save_callback
        self.title(title)
        self.geometry("550x380")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        self.create_widgets()
        if doc_data:
            self.load_doc_data()

    def create_widgets(self):
        m = ttk.Frame(self, padding="20")
        m.pack(fill=BOTH, expand=True)
        ttk.Label(m, text="Название *").grid(row=0, column=0, padx=5, pady=5, sticky=W)
        self.title_e = ttk.Entry(m, width=60)
        self.title_e.grid(row=0, column=1, padx=5, pady=5, columnspan=2, sticky=W+E)
        ttk.Label(m, text="Предмет").grid(row=1, column=0, padx=5, pady=5, sticky=W)
        self.subject_e = ttk.Entry(m, width=60)
        self.subject_e.grid(row=1, column=1, padx=5, pady=5, columnspan=2, sticky=W+E)
        ttk.Label(m, text="Тема").grid(row=2, column=0, padx=5, pady=5, sticky=W)
        self.topic_e = ttk.Entry(m, width=60)
        self.topic_e.grid(row=2, column=1, padx=5, pady=5, columnspan=2, sticky=W+E)
        ttk.Label(m, text="Путь к файлу *").grid(row=3, column=0, padx=5, pady=5, sticky=W)
        self.path_e = ttk.Entry(m, width=50)
        self.path_e.grid(row=3, column=1, padx=5, pady=5, sticky=W+E)
        ttk.Button(m, text="Обзор", command=self.browse, bootstyle="secondary").grid(row=3, column=2, padx=5, pady=5)
        ttk.Label(m, text="Теги (через запятую)").grid(row=4, column=0, padx=5, pady=5, sticky=W)
        self.tags_e = ttk.Entry(m, width=60)
        self.tags_e.grid(row=4, column=1, padx=5, pady=5, columnspan=2, sticky=W+E)
        bf = ttk.Frame(m)
        bf.grid(row=5, column=1, pady=20)
        ttk.Button(bf, text="Сохранить", command=self.save, bootstyle="success").pack(side=LEFT, padx=5)
        ttk.Button(bf, text="Отмена", command=self.destroy, bootstyle="danger").pack(side=LEFT, padx=5)
        m.columnconfigure(1, weight=1)

    def browse(self):
        f = filedialog.askopenfilename(title="Выберите файл документа",
                                       filetypes=[("Все файлы","*.*"),("Текстовые","*.txt"),("PDF","*.pdf"),("Word","*.docx")])
        if f:
            self.path_e.delete(0, END)
            self.path_e.insert(0, f)

    def load_doc_data(self):
        self.title_e.insert(0, self.doc_data[1] or '')
        self.subject_e.insert(0, self.doc_data[2] or '')
        self.topic_e.insert(0, self.doc_data[3] or '')
        self.path_e.insert(0, self.doc_data[4] or '')
        self.tags_e.insert(0, self.doc_data[6] or '')

    def save(self):
        title = self.title_e.get().strip()
        path = self.path_e.get().strip()
        if not title or not path:
            messagebox.showerror("Ошибка", "Название и путь к файлу обязательны")
            return
        subj = self.subject_e.get().strip()
        topic = self.topic_e.get().strip()
        tags = self.tags_e.get().strip()
        content = ''
        if path.lower().endswith('.txt'):
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    content = f.read()
            except Exception as e:
                messagebox.showerror("Ошибка", f"Не удалось прочитать файл: {e}")
                return
        if self.doc_data:
            ok = self.db.update_document(self.doc_data[0], title, subj, topic, path, tags, content)
        else:
            ok = self.db.add_document(title, subj, topic, path, tags, content)
        if ok:
            if self.callback:
                self.callback()
            self.parent.update_filter_lists()
            self.destroy()

if __name__ == "__main__":
    DocumentaryDominator().mainloop()