import numpy as np
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog
from matplotlib.figure import Figure
from matplotlib.widgets import RectangleSelector
from matplotlib.patches import Rectangle
from PIL import Image

# Настройка шрифта для корректного отображения кириллицы
plt.rcParams['font.family'] = 'DejaVu Sans'
plt.rcParams['axes.unicode_minus'] = False


class ImageProcessorApp:

    def __init__(self, root):
        self.root = root
        self.root.title("Обработка изображений - Компьютерная графика")
        self.root.geometry("1200x750")

        # Основные данные
        self.original_image = None  # Исходное изображение (RGB)
        self.current_image = None  # Текущее изображение (RGB)
        self.image_path = None

        # Выделение фрагмента
        self.roi_coords = None  # (x1, y1, x2, y2)
        self.roi_selector = None
        self.roi_patch = None

        # История изменений (для Ctrl+Z)
        self.history = []
        self.max_history = 20

        self.create_menu()
        self.create_interface()

    # =========================================================================
    # МЕНЮ
    # =========================================================================
    def create_menu(self):
        menubar = tk.Menu(self.root)

        # Файл
        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="Открыть изображение...", command=self.load_image,
                              accelerator="Ctrl+O")
        file_menu.add_command(label="Сохранить результат...", command=self.save_image,
                              accelerator="Ctrl+S")
        file_menu.add_separator()
        file_menu.add_command(label="Выход", command=self.root.quit)
        menubar.add_cascade(label="Файл", menu=file_menu)

        # Яркость/Контраст
        bc_menu = tk.Menu(menubar, tearoff=0)
        bc_menu.add_command(label="Изменить яркость...", command=self.change_brightness)
        bc_menu.add_command(label="Изменить контрастность...", command=self.change_contrast)
        menubar.add_cascade(label="Яркость/Контраст", menu=bc_menu)

        # Цветность
        color_menu = tk.Menu(menubar, tearoff=0)
        color_menu.add_command(label="Оттенки серого", command=self.to_grayscale)
        color_menu.add_command(label="Негатив", command=self.get_negative)
        color_menu.add_separator()
        color_menu.add_command(label="Бинаризация (простой порог)...",
                               command=lambda: self.binarize('simple'))
        color_menu.add_command(label="Бинаризация (метод Оцу)",
                               command=lambda: self.binarize('otsu'))
        color_menu.add_command(label="Бинаризация (адаптивная)",
                               command=lambda: self.binarize('adaptive'))
        menubar.add_cascade(label="Цветность", menu=color_menu)

        # Гистограмма
        hist_menu = tk.Menu(menubar, tearoff=0)
        hist_menu.add_command(label="Показать гистограмму яркости",
                              command=self.show_histogram)
        hist_menu.add_command(label="Гистограмма выделенного фрагмента",
                              command=self.show_roi_histogram)
        hist_menu.add_separator()
        hist_menu.add_command(label="Эквализация гистограммы",
                              command=self.equalize_histogram)
        hist_menu.add_separator()
        hist_menu.add_command(label="Вернуться к изображению",
                              command=self.show_current_image)
        menubar.add_cascade(label="Гистограмма", menu=hist_menu)

        # Фрагмент
        roi_menu = tk.Menu(menubar, tearoff=0)
        roi_menu.add_command(label="Выделить фрагмент мышью",
                             command=self.start_roi_selection)
        roi_menu.add_command(label="Обработать выделенный фрагмент",
                             command=self.process_roi)
        roi_menu.add_command(label="Снять выделение",
                             command=self.clear_roi_selection)
        menubar.add_cascade(label="Фрагмент", menu=roi_menu)

        # Правка
        reset_menu = tk.Menu(menubar, tearoff=0)
        reset_menu.add_command(label="Отменить последнее действие",
                               command=self.undo, accelerator="Ctrl+Z")
        reset_menu.add_separator()
        reset_menu.add_command(label="Восстановить исходное",
                               command=self.reset_image)
        menubar.add_cascade(label="Правка", menu=reset_menu)

        self.root.config(menu=menubar)
        self.root.bind('<Control-o>', lambda e: self.load_image())
        self.root.bind('<Control-s>', lambda e: self.save_image())
        self.root.bind('<Control-z>', lambda e: self.undo())

    # =========================================================================
    # ИНТЕРФЕЙС
    # =========================================================================
    def create_interface(self):
        """Создание основного интерфейса"""
        self.status_bar = tk.Label(self.root, text="Готово", anchor="w",
                                   relief="sunken", bd=1, font=("Arial", 9))
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)
        # Левая панель с кнопками
        left_panel = tk.Frame(self.root, width=280, bg='#f0f0f0')
        left_panel.pack(side=tk.LEFT, fill=tk.Y, padx=5, pady=5)

        tk.Label(left_panel, text="Операции:", font=('Arial', 12, 'bold'),
                 bg='#f0f0f0').pack(pady=10)

        # Плоский список кнопок без группировки
        buttons = [
            ("Открыть изображение", self.load_image),
            ("Сохранить результат", self.save_image),
            ("Отменить шаг (Ctrl+Z)", self.undo),
            ("Восстановить исходное", self.reset_image),
            ("Изменить яркость", self.change_brightness),
            ("Изменить контраст", self.change_contrast),
            ("Оттенки серого", self.to_grayscale),
            ("Негатив", self.get_negative),
            ("Бинаризация (порог)", lambda: self.binarize('simple')),
            ("Бинаризация (Оцу)", lambda: self.binarize('otsu')),
            ("Бинаризация (адапт.)", lambda: self.binarize('adaptive')),
            ("Гистограмма яркости", self.show_histogram),
            ("Гистограмма фрагмента", self.show_roi_histogram),
            ("Эквализация гистограммы", self.equalize_histogram),
            ("Показать изображение", self.show_current_image),
            ("Выделить фрагмент мышью", self.start_roi_selection),
            ("Обработать выделенный", self.process_roi),
            ("Снять выделение", self.clear_roi_selection),
        ]

        for text, cmd in buttons:
            btn = tk.Button(left_panel, text=text, command=cmd,
                            font=('Arial', 10), width=28, anchor='w')
            btn.pack(pady=2, padx=5)

        # Счётчик истории
        self.history_label = tk.Label(left_panel, text="История: 0 шагов",
                                      font=('Arial', 9, 'italic'),
                                      bg='#f0f0f0', fg='#555')
        self.history_label.pack(pady=10)

        # Правая панель с изображением
        right_panel = tk.Frame(self.root)
        right_panel.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=5, pady=5)

        self.info_label = tk.Label(right_panel,
                                   text="Загрузите изображение для начала работы",
                                   font=('Arial', 11))
        self.info_label.pack(pady=5)

        self.fig = Figure(figsize=(9, 7), dpi=100)
        self.ax = self.fig.add_subplot(111)
        self.ax.axis('off')
        self.ax.text(0.5, 0.5, 'Нет изображения', ha='center', va='center',
                     fontsize=14, transform=self.ax.transAxes)

        self.canvas = FigureCanvasTkAgg(self.fig, master=right_panel)
        self.canvas.draw()
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)


    # =========================================================================
    # ИСТОРИЯ ИЗМЕНЕНИЙ
    # =========================================================================
    def save_to_history(self):
        """Сохраняет текущее состояние в историю перед изменением."""
        if self.current_image is None:
            return
        self.history.append(self.current_image.copy())
        if len(self.history) > self.max_history:
            self.history.pop(0)
        self._update_history_label()

    def undo(self):
        """Отменяет последнее действие."""
        if not self.history:
            messagebox.showinfo("Отмена", "Нет действий для отмены.")
            return
        self.current_image = self.history.pop()
        self._remove_roi_selector()
        self.roi_coords = None
        self.roi_patch = None
        self.display_image(self.current_image,
                           f"Отменено (осталось шагов: {len(self.history)})")
        self.status_bar.config(
            text=f"Отменено. Шагов в истории: {len(self.history)}")
        self._update_history_label()

    def clear_history(self):
        self.history.clear()
        self._update_history_label()

    def _update_history_label(self):
        count = len(self.history)
        word = 'шаг' if count == 1 else 'шагов'
        self.history_label.config(text=f"История: {count} {word}")

    # =========================================================================
    # КОНВЕРТАЦИЯ ЦВЕТОВЫХ ПРОСТРАНСТВ (РУЧНАЯ РЕАЛИЗАЦИЯ)
    # =========================================================================
    @staticmethod
    def rgb_to_ycrcb(img):
        """
        Ручная конвертация RGB → YCrCb.
        Формулы:
        Y  =  0.299*R + 0.587*G + 0.114*B
        Cr =  0.500*R - 0.419*G - 0.081*B + 128
        Cb = -0.169*R - 0.331*G + 0.500*B + 128
        """
        img = img.astype(np.float32)
        R = img[:, :, 0]
        G = img[:, :, 1]
        B = img[:, :, 2]

        Y = 0.299 * R + 0.587 * G + 0.114 * B
        Cr = 0.500 * R - 0.419 * G - 0.081 * B + 128
        Cb = -0.169 * R - 0.331 * G + 0.500 * B + 128

        ycrcb = np.stack((Y, Cr, Cb), axis=-1)
        return np.clip(ycrcb, 0, 255).astype(np.uint8)

    @staticmethod
    def ycrcb_to_rgb(img):
        """
        Ручная конвертация YCrCb → RGB.
        Формулы:
        R = Y + 1.402*(Cr-128)
        G = Y - 0.344*(Cb-128) - 0.714*(Cr-128)
        B = Y + 1.772*(Cb-128)
        """
        img = img.astype(np.float32)
        Y = img[:, :, 0]
        Cr = img[:, :, 1]
        Cb = img[:, :, 2]

        R = Y + 1.402 * (Cr - 128)
        G = Y - 0.344 * (Cb - 128) - 0.714 * (Cr - 128)
        B = Y + 1.772 * (Cb - 128)

        rgb = np.stack((R, G, B), axis=-1)
        return np.clip(rgb, 0, 255).astype(np.uint8)

    # =========================================================================
    # ЗАГРУЗКА И СОХРАНЕНИЕ (через PIL, без OpenCV)
    # =========================================================================
    def load_image(self):
        file_path = filedialog.askopenfilename(
            title="Выберите изображение",
            filetypes=[
                ("Все изображения", "*.jpg *.jpeg *.png *.bmp *.tif *.tiff"),
                ("JPEG", "*.jpg *.jpeg"),
                ("PNG", "*.png"),
                ("BMP", "*.bmp"),
                ("Все файлы", "*.*")
            ]
        )
        if not file_path:
            return
        try:
            # Используем PIL для чтения изображения
            pil_img = Image.open(file_path)

            # Конвертируем в RGB (PIL автоматически обрабатывает альфа-канал)
            if pil_img.mode == 'RGBA':
                # Накладываем на белый фон
                background = Image.new('RGB', pil_img.size, (255, 255, 255))
                background.paste(pil_img, mask=pil_img.split()[3])
                pil_img = background
            elif pil_img.mode != 'RGB':
                pil_img = pil_img.convert('RGB')

            # Конвертируем PIL Image в numpy array
            img_rgb = np.array(pil_img)

            self.original_image = img_rgb
            self.current_image = self.original_image.copy()
            self.image_path = file_path
            self.clear_history()
            self.display_image(self.current_image, "Исходное изображение")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось загрузить:\n{e}")

    def save_image(self):
        if not self.check_image_loaded():
            return
        file_path = filedialog.asksaveasfilename(
            title="Сохранить изображение",
            defaultextension=".png",
            filetypes=[
                ("PNG", "*.png"),
                ("JPEG", "*.jpg *.jpeg"),
                ("BMP", "*.bmp"),
                ("Все файлы", "*.*")
            ]
        )
        if not file_path:
            return
        try:
            # Используем PIL для сохранения изображения
            pil_img = Image.fromarray(self.current_image)
            pil_img.save(file_path)
            self.status_bar.config(text=f"Сохранено: {file_path}")
            messagebox.showinfo("Успех", f"Изображение сохранено:\n{file_path}")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось сохранить:\n{e}")

    def check_image_loaded(self):
        if self.current_image is None:
            messagebox.showwarning("Внимание", "Сначала загрузите изображение!")
            return False
        return True

    # =========================================================================
    # ОТОБРАЖЕНИЕ
    # =========================================================================
    def display_image(self, img, title="Изображение"):
        self._remove_roi_selector()
        self.roi_coords = None
        self.roi_patch = None
        self.ax.clear()
        if img.ndim == 2:
            self.ax.imshow(img, cmap='gray')
        else:
            self.ax.imshow(img)
        self.ax.set_title(title, fontsize=12)
        self.ax.axis('off')
        self.fig.tight_layout()
        self.canvas.draw()

    def show_current_image(self):
        if not self.check_image_loaded():
            return
        self._remove_roi_selector()
        if self.roi_patch is not None:
            try:
                self.roi_patch.remove()
            except ValueError:
                pass
            self.roi_patch = None

        self.ax.clear()
        if self.current_image.ndim == 2:
            self.ax.imshow(self.current_image, cmap="gray")
        else:
            self.ax.imshow(self.current_image)
        self.ax.set_title("Текущее изображение", fontsize=12)
        self.ax.axis("off")

        if self.roi_coords is not None:
            x1, y1, x2, y2 = self.roi_coords
            self.roi_patch = Rectangle(
                (x1 - 0.5, y1 - 0.5), x2 - x1, y2 - y1,
                linewidth=2, edgecolor="red", facecolor="none"
            )
            self.ax.add_patch(self.roi_patch)

        self.fig.tight_layout()
        self.canvas.draw_idle()
        self.status_bar.config(text="Показано текущее изображение")

    # =========================================================================
    # РАСЧЁТ ЯРКОСТИ (формула из методички, стр. 80)
    # Y = 0.299*R + 0.5876*G + 0.114*B
    # =========================================================================
    def calculate_luminance(self, img):
        img = np.asarray(img)
        if img.ndim == 2:
            return img.astype(np.uint8)
        if img.ndim == 3 and img.shape[2] >= 3:
            rgb = img[:, :, :3].astype(np.float32)
            # Коэффициенты из методички Андреевой А.Ю.
            y = (0.299 * rgb[:, :, 0] +
                 0.5876 * rgb[:, :, 1] +
                 0.114 * rgb[:, :, 2])
            return np.clip(np.rint(y), 0, 255).astype(np.uint8)
        raise ValueError("Неподдерживаемый формат для расчёта яркости")

    # =========================================================================
    # РУЧНЫЕ РЕАЛИЗАЦИИ АЛГОРИТМОВ (без OpenCV)
    # =========================================================================
    def manual_change_brightness(self, img, delta):
        """
        Сложение/вычитание константы с контролем [0, 255].
        Формула: Y_new = Y_old + delta
        """
        img_float = img.astype(np.float32) + delta
        return np.clip(img_float, 0, 255).astype(np.uint8)

    def manual_change_contrast(self, img, k):
        """
        Двухпроходовый алгоритм изменения контрастности.
        Проход 1: Y_avg = среднее по изображению
        Проход 2: Y_new = K*(Y_old - Y_avg) + Y_avg
        """
        img_float = img.astype(np.float32)
        y_avg = np.mean(img_float)
        img_contrast = k * (img_float - y_avg) + y_avg
        return np.clip(img_contrast, 0, 255).astype(np.uint8)

    def manual_binarize_simple(self, lum, threshold):
        """
        Бинаризация простым порогом.
        Если Y < threshold → 0, иначе → 255
        """
        return np.where(lum < threshold, 0, 255).astype(np.uint8)

    def manual_otsu_threshold(self, lum):
        """
        Ручная реализация метода Оцу.
        Ищет порог, максимизирующий межклассовую дисперсию.
        """
        hist, _ = np.histogram(lum.ravel(), bins=256, range=[0, 256])
        N = lum.size
        max_variance = 0
        best_threshold = 0

        for t in range(256):
            w0 = np.sum(hist[:t + 1]) / N
            w1 = np.sum(hist[t + 1:]) / N
            if w0 == 0 or w1 == 0:
                continue
            mu0 = np.sum(np.arange(t + 1) * hist[:t + 1]) / (N * w0)
            mu1 = np.sum(np.arange(t + 1, 256) * hist[t + 1:]) / (N * w1)
            variance = w0 * w1 * (mu0 - mu1) ** 2
            if variance > max_variance:
                max_variance = variance
                best_threshold = t
        return best_threshold

    def manual_adaptive_threshold(self, lum, block_size=15, C=5):
        """
        Ручная адаптивная бинаризация.
        Для каждого пикселя: порог = среднее в окне block_size×block_size - C
        """
        h, w = lum.shape
        binary = np.zeros_like(lum)
        pad = block_size // 2
        padded = np.pad(lum, pad, mode='constant')

        for y in range(h):
            for x in range(w):
                window = padded[y:y + block_size, x:x + block_size]
                local_threshold = np.mean(window) - C
                if lum[y, x] > local_threshold:
                    binary[y, x] = 255
        return binary

    def manual_equalize_histogram(self, lum):
        """
        Ручная эквализация через кумулятивную функцию распределения (CDF).
        Формула: CDF_norm = (CDF - CDF_min) * 255 / (N - CDF_min)
        """
        hist, _ = np.histogram(lum.ravel(), bins=256, range=[0, 256])
        cdf = hist.cumsum()
        cdf_min = cdf[np.nonzero(cdf)][0]
        cdf_masked = np.ma.masked_equal(cdf, 0)
        cdf_norm = (cdf_masked - cdf_min) * 255 / (cdf_masked.max() - cdf_min)
        cdf_final = cdf_norm.filled(0).astype(np.uint8)
        return cdf_final[lum]

    # =========================================================================
    # ОПЕРАЦИИ ОБРАБОТКИ (все ручные, без OpenCV)
    # =========================================================================
    def change_brightness(self):
        if not self.check_image_loaded():
            return
        delta = simpledialog.askinteger(
            "Изменение яркости",
            "Введите значение (-255...255):",
            initialvalue=50, minvalue=-255, maxvalue=255)
        if delta is None:
            return
        self.save_to_history()
        self.current_image = self.manual_change_brightness(self.current_image, delta)
        self.display_image(self.current_image,
                           f"Яркость: {'+' if delta >= 0 else ''}{delta}")
        self.status_bar.config(text=f"Яркость изменена на {delta}")

    def change_contrast(self):
        if not self.check_image_loaded():
            return
        k = simpledialog.askfloat(
            "Изменение контрастности",
            "Коэффициент K (K>1 - повышение, K<1 - снижение):",
            initialvalue=1.5, minvalue=0.1)
        if k is None:
            return
        self.save_to_history()
        self.current_image = self.manual_change_contrast(self.current_image, k)
        self.display_image(self.current_image, f"Контрастность: K={k}")
        self.status_bar.config(text=f"Контрастность изменена (K={k})")

    def to_grayscale(self):
        if not self.check_image_loaded():
            return
        self.save_to_history()
        Y = self.calculate_luminance(self.current_image)
        self.current_image = np.stack((Y, Y, Y), axis=-1)
        self.display_image(self.current_image, "Оттенки серого (R=G=B=Y)")
        self.status_bar.config(text="Преобразовано в оттенки серого")

    def get_negative(self):
        if not self.check_image_loaded():
            return
        self.save_to_history()
        self.current_image = 255 - self.current_image
        self.display_image(self.current_image, "Негатив (255 - X)")
        self.status_bar.config(text="Получен негатив")

    def binarize(self, method):
        if not self.check_image_loaded():
            return
        lum = self.calculate_luminance(self.current_image)

        if method == 'simple':
            threshold = simpledialog.askinteger(
                "Бинаризация",
                "Пороговое значение (0-255):",
                initialvalue=128, minvalue=0, maxvalue=255)
            if threshold is None:
                return
            binary = self.manual_binarize_simple(lum, threshold)
            title = f"Бинаризация (порог={threshold})"

        elif method == 'otsu':
            threshold = self.manual_otsu_threshold(lum)
            binary = self.manual_binarize_simple(lum, threshold)
            title = f"Бинаризация Оцу (порог={threshold})"

        elif method == 'adaptive':
            binary = self.manual_adaptive_threshold(lum, 15, 5)
            title = "Адаптивная бинаризация"

        self.save_to_history()
        self.current_image = np.stack((binary, binary, binary), axis=-1)
        self.display_image(self.current_image, title)
        self.status_bar.config(text=f"Бинаризация: {method}")

    # =========================================================================
    # ГИСТОГРАММЫ
    # =========================================================================
    def _draw_brightness_histogram(self, luminance, title):
        values = np.asarray(luminance, dtype=np.uint8).ravel()
        counts = np.bincount(values, minlength=256)
        levels = np.arange(256)

        self.ax.clear()
        self.ax.set_aspect('auto')
        self.ax.bar(levels, counts, width=1.0, color='gray',
                    edgecolor='gray', linewidth=0.15, align='center')
        self.ax.set_xlim(-0.5, 255.5)
        self.ax.set_title(title, fontsize=12)
        self.ax.set_xlabel("Яркость")
        self.ax.set_ylabel("Количество пикселей")
        self.ax.set_xticks(np.arange(0, 256, 25))
        self.ax.grid(True, axis='y', alpha=0.3)

        used_levels = int(np.count_nonzero(counts))
        self.ax.text(
            0.99, 0.97,
            f"Уровней: {used_levels}/256\nПикселей: {values.size}",
            transform=self.ax.transAxes, ha='right', va='top', fontsize=9,
            bbox={"facecolor": "white", "alpha": 0.75, "edgecolor": "none"}
        )
        self.fig.tight_layout()
        self.canvas.draw()

    def show_histogram(self):
        if not self.check_image_loaded():
            return
        lum = self.calculate_luminance(self.current_image)
        self._draw_brightness_histogram(lum, "Гистограмма яркости")
        self.status_bar.config(text="Отображена гистограмма яркости")


    def show_roi_histogram(self):
        if not self.check_image_loaded():
            return
        if self.roi_coords is None:
            messagebox.showinfo(
                "Нет выделения",
                "Сначала выберите «Выделить фрагмент мышью»."
            )
            return
        x1, y1, x2, y2 = self.roi_coords
        roi = self.current_image[y1:y2, x1:x2]
        if roi.size == 0:
            messagebox.showwarning("Пустой фрагмент",
                                   "Выделенная область пуста.")
            return
        lum = self.calculate_luminance(roi)
        self._draw_brightness_histogram(
            lum, f"Гистограмма фрагмента (X={x1}:{x2}, Y={y1}:{y2})")
        self.status_bar.config(
            text=f"Гистограмма фрагмента: X={x1}:{x2}, Y={y1}:{y2}")

    def equalize_histogram(self):
        """
        Эквализация гистограммы с сохранением цвета.
        Конвертируем RGB → YCrCb (ручная конвертация),
        эквализуем канал Y, конвертируем обратно.
        """
        if not self.check_image_loaded():
            return
        self.save_to_history()

        # Ручная конвертация RGB → YCrCb
        ycrcb = self.rgb_to_ycrcb(self.current_image)
        Y_channel = ycrcb[:, :, 0]

        # Ручная эквализация канала Y
        Y_equalized = self.manual_equalize_histogram(Y_channel)

        # Заменяем канал Y и конвертируем обратно
        ycrcb[:, :, 0] = Y_equalized
        self.current_image = self.ycrcb_to_rgb(ycrcb)

        self.display_image(self.current_image,
                           "Эквализация гистограммы (цвет сохранён)")
        self.status_bar.config(
            text="Эквализация канала Y; цвет сохранён")

    # =========================================================================
    # РАБОТА С ФРАГМЕНТОМ
    # =========================================================================
    def _remove_roi_selector(self):
        if self.roi_selector is not None:
            self.roi_selector.set_active(False)
            self.roi_selector.disconnect_events()
            self.roi_selector = None

    def clear_roi_selection(self):
        self._remove_roi_selector()
        self.roi_coords = None
        if self.roi_patch is not None:
            try:
                self.roi_patch.remove()
            except ValueError:
                pass
            self.roi_patch = None
        self.canvas.draw_idle()
        self.status_bar.config(text="Выделение снято")

    def start_roi_selection(self):
        if not self.check_image_loaded():
            return
        self._remove_roi_selector()
        self.roi_coords = None
        if self.roi_patch is not None:
            try:
                self.roi_patch.remove()
            except ValueError:
                pass
            self.roi_patch = None

        self.display_image(self.current_image,
                           "Выделите фрагмент: зажмите ЛКМ и протяните")
        self.roi_selector = RectangleSelector(
            self.ax, self.on_roi_selected,
            useblit=True, button=[1],
            minspanx=3, minspany=3,
            spancoords="pixels", interactive=True,
            props={"facecolor": "none", "edgecolor": "red",
                   "linewidth": 2}
        )
        self.status_bar.config(
            text="Выделите область мышью. Затем постройте гистограмму "
                 "или обработайте фрагмент.")

    def on_roi_selected(self, press_event, release_event):
        if (press_event.xdata is None or press_event.ydata is None or
                release_event.xdata is None or release_event.ydata is None):
            return
        h, w = self.current_image.shape[:2]
        x1 = int(np.floor(min(press_event.xdata, release_event.xdata)))
        x2 = int(np.ceil(max(press_event.xdata, release_event.xdata))) + 1
        y1 = int(np.floor(min(press_event.ydata, release_event.ydata)))
        y2 = int(np.ceil(max(press_event.ydata, release_event.ydata))) + 1

        x1, x2 = max(0, min(x1, w - 1)), max(0, min(x2, w))
        y1, y2 = max(0, min(y1, h - 1)), max(0, min(y2, h))

        if x2 - x1 < 2 or y2 - y1 < 2:
            self.status_bar.config(
                text="Слишком маленькая область.")
            return

        self.roi_coords = (x1, y1, x2, y2)
        if self.roi_patch is not None:
            try:
                self.roi_patch.remove()
            except ValueError:
                pass
        self.roi_patch = Rectangle(
            (x1 - 0.5, y1 - 0.5), x2 - x1, y2 - y1,
            linewidth=2, edgecolor="red", facecolor="none"
        )
        self.ax.add_patch(self.roi_patch)
        self.canvas.draw_idle()
        self.status_bar.config(
            text=f"Выделено: X={x1}:{x2}, Y={y1}:{y2}. "
                 "Нажмите «Обработать выделенный».")

    def _apply_operation_to_roi(self, operation_func, operation_name):
        if self.roi_coords is None:
            messagebox.showinfo("Нет выделения",
                                "Сначала выделите фрагмент мышью.")
            return
        x1, y1, x2, y2 = self.roi_coords
        full_image_backup = self.current_image.copy()
        roi = full_image_backup[y1:y2, x1:x2].copy()
        history_backup = [img.copy() for img in self.history]

        self.current_image = roi
        original_display = self.display_image
        captured = {"image": None, "title": ""}

        def capture_display(img, title=""):
            captured["image"] = img.copy()
            captured["title"] = title

        self.display_image = capture_display
        try:
            operation_func()
        except Exception as e:
            messagebox.showerror("Ошибка", str(e))
            captured["image"] = None
        finally:
            self.display_image = original_display
            self.current_image = full_image_backup
            self.history = history_backup
            self._update_history_label()

        if captured["image"] is None:
            return
        processed_roi = captured["image"]
        if processed_roi.shape[:2] != roi.shape[:2]:
            messagebox.showwarning(
                "Несовместимость",
                "Размер результата отличается от выделения.")
            return

        self.history.append(full_image_backup.copy())
        if len(self.history) > self.max_history:
            self.history.pop(0)
        self._update_history_label()

        self.current_image[y1:y2, x1:x2] = processed_roi
        self._redraw_with_roi(f"Фрагмент обработан: {operation_name}")
        self.status_bar.config(
            text=f"Фрагмент [Y:{y1}:{y2}, X:{x1}:{x2}] → «{operation_name}»")

    def _redraw_with_roi(self, title):
        self._remove_roi_selector()
        if self.roi_patch is not None:
            try:
                self.roi_patch.remove()
            except ValueError:
                pass
            self.roi_patch = None

        self.ax.clear()
        if self.current_image.ndim == 2:
            self.ax.imshow(self.current_image, cmap="gray")
        else:
            self.ax.imshow(self.current_image)
        self.ax.set_title(title, fontsize=12)
        self.ax.axis("off")

        if self.roi_coords is not None:
            x1, y1, x2, y2 = self.roi_coords
            self.roi_patch = Rectangle(
                (x1 - 0.5, y1 - 0.5), x2 - x1, y2 - y1,
                linewidth=2, edgecolor="red", facecolor="none"
            )
            self.ax.add_patch(self.roi_patch)
        self.fig.tight_layout()
        self.canvas.draw_idle()

    def process_roi(self):
        if not self.check_image_loaded():
            return
        if self.roi_coords is None:
            messagebox.showinfo("Нет выделения",
                                "Сначала выделите фрагмент мышью.")
            return

        operations = [
            ("☀ Изменить яркость", self.change_brightness),
            ("◐ Изменить контраст", self.change_contrast),
            ("▣ Оттенки серого", self.to_grayscale),
            ("◙ Негатив", self.get_negative),
            ("▤ Бинаризация (порог)", lambda: self.binarize('simple')),
            ("▤ Бинаризация (Оцу)", lambda: self.binarize('otsu')),
            ("▤ Бинаризация (адапт.)", lambda: self.binarize('adaptive')),
            ("📈 Эквализация гистограммы", self.equalize_histogram),
        ]

        op_window = tk.Toplevel(self.root)
        op_window.title("Операция для фрагмента")
        op_window.geometry("380x540")
        op_window.resizable(False, False)
        op_window.transient(self.root)
        op_window.grab_set()

        tk.Label(
            op_window,
            text=f"Фрагмент: X={self.roi_coords[0]}:{self.roi_coords[2]}, "
                 f"Y={self.roi_coords[1]}:{self.roi_coords[3]}",
            font=("Arial", 10, "bold"), wraplength=350
        ).pack(pady=(10, 5))

        tk.Label(
            op_window,
            text="Выберите операцию:",
            font=("Arial", 9), wraplength=350, fg="#555"
        ).pack(pady=(0, 10))

        canvas_frame = tk.Frame(op_window)
        canvas_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        result = {"op_name": None, "op_func": None}

        def select_op(name, func):
            result["op_name"] = name
            result["op_func"] = func
            op_window.destroy()

        for name, func in operations:
            btn = tk.Button(
                canvas_frame, text=name,
                command=lambda n=name, f=func: select_op(n, f),
                font=("Arial", 10), width=34, anchor='w'
            )
            btn.pack(pady=2)

        tk.Button(op_window, text="Отмена", command=op_window.destroy,
                  font=("Arial", 10), width=15).pack(pady=10)

        self.root.wait_window(op_window)
        if result["op_func"] is not None:
            self._apply_operation_to_roi(result["op_func"], result["op_name"])

    def reset_image(self):
        if self.original_image is not None:
            self.current_image = self.original_image.copy()
            self.clear_history()
            self.display_image(self.current_image, "Исходное изображение")
            self.status_bar.config(text="Восстановлено исходное")
        else:
            messagebox.showinfo("Информация",
                                "Исходное изображение не загружено")


if __name__ == "__main__":
    root = tk.Tk()
    app = ImageProcessorApp(root)
    root.mainloop()