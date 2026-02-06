import cv2
import numpy as np
import tkinter as tk
from tkinter import messagebox
from PIL import Image, ImageTk, ImageGrab

class MinesweeperAssistant:
    def __init__(self, root):
        self.root = root
        self.root.title("Minesweeper Assistant")
        self.root.geometry("400x200")

        # Инструкция в окне
        self.label = tk.Label(root, text="Нажмите Ctrl+V или Ctrl+М\nдля анализа скриншота", pady=20, font=("Arial", 12))
        self.label.pack()

        # Кнопка удаления/очистки
        self.clear_btn = tk.Button(root, text="Удалить скриншот / Очистить", command=self.clear_all, state=tk.DISABLED)
        self.clear_btn.pack(pady=10)

        # Универсальная привязка для Ctrl + любая клавиша
        # Это позволит нам обрабатывать нажатия гибко
        self.root.bind("<Control-KeyPress>", self.handle_hotkeys)

        self.window_name = "Minesweeper Logic Result"
        self.check_window_active()

    def handle_hotkeys(self, event):
        """Обработка горячих клавиш с учетом раскладки"""
        # event.keycode == 86 (физическая клавиша V на Windows)
        # event.keysym == 'Cyrillic_em' (русская 'м' в системе X11/Tkinter)
        key = event.keysym.lower()
        if event.keycode == 86 or key in ['v', 'm', 'cyrillic_em']:
            self.paste_image()

    def check_window_active(self):
        """Проверка, закрыто ли окно OpenCV вручную"""
        try:
            if self.clear_btn['state'] == tk.NORMAL:
                prop = cv2.getWindowProperty(self.window_name, cv2.WND_PROP_VISIBLE)
                if prop < 1:
                    self.clear_all()
        except:
            pass
        
        # Повторяем проверку каждые 200мс
        self.root.after(200, self.check_window_active)

    def clear_all(self):
        cv2.destroyAllWindows()
        self.clear_btn.config(state=tk.DISABLED)
        self.label.config(text="Нажмите Ctrl+V или Ctrl+М для вставки скриншота", fg="black")

    def paste_image(self, event=None):
        try:
            # Получаем изображение из буфера обмена
            img_clipboard = ImageGrab.grabclipboard()
            
            if isinstance(img_clipboard, Image.Image):
                # Конвертируем PIL Image в формат OpenCV (BGR)
                open_cv_image = np.array(img_clipboard)
                
                # Исправляем размерности, если есть альфа-канал
                if len(open_cv_image.shape) == 3:
                    if open_cv_image.shape[2] == 4:
                        open_cv_image = cv2.cvtColor(open_cv_image, cv2.COLOR_RGBA2BGR)
                    else:
                        open_cv_image = cv2.cvtColor(open_cv_image, cv2.COLOR_RGB2BGR)
                
                self.label.config(text="Обработка скриншота...", fg="blue")
                self.process_logic(open_cv_image)
                self.clear_btn.config(state=tk.NORMAL)
            else:
                messagebox.showwarning("Внимание", "В буфере обмена нет изображения!")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось вставить изображение: {e}")

    def process_logic(self, image):
        """Логика детекции ячеек и анализа"""
        output = image.copy()
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        blurred = cv2.GaussianBlur(gray, (3, 3), 0)
        thresh = cv2.adaptiveThreshold(blurred, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, 
                                       cv2.THRESH_BINARY_INV, 11, 2)
        
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
        thresh = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)

        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        detected_cells = []
        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area < 400: continue
            
            peri = cv2.arcLength(cnt, True)
            approx = cv2.approxPolyDP(cnt, 0.02 * peri, True)
            
            if len(approx) == 4:
                x, y, w, h = cv2.boundingRect(approx)
                aspect_ratio = float(w) / h
                if 0.6 < aspect_ratio < 1.4 and w > 15 and h > 15:
                    detected_cells.append((x, y, w, h))

        if not detected_cells:
            self.label.config(text="Ячейки не найдены. Проверьте скриншот.", fg="red")
            return

        # Сортировка сетки
        detected_cells.sort(key=lambda b: b[1])
        num_cols, num_rows = 6, 5
        sorted_cells = []
        for i in range(0, len(detected_cells), num_cols):
            row = detected_cells[i:i+num_cols]
            row.sort(key=lambda b: b[0])
            sorted_cells.extend(row)

        sorted_cells = sorted_cells[:30]

        # Анализ цветов
        hsv_img = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
        rarity_configs = {
            "Gold":  {"lower": [15, 150, 150],  "upper": [35, 255, 255], "bgr": (26, 147, 251)},
            "White": {"lower": [0, 0, 140],     "upper": [180, 40, 210], "bgr": (176, 176, 176)}
        }
        
        lower_red1 = np.array([0, 100, 100]); upper_red1 = np.array([10, 255, 255])
        lower_red2 = np.array([160, 100, 100]); upper_red2 = np.array([180, 255, 255])
        lower_purple = np.array([100, 40, 40]); upper_purple = np.array([140, 255, 150])

        grid_results = []
        for i, (x, y, w, h) in enumerate(sorted_cells):
            roi_hsv = hsv_img[y:y+h, x:x+w]
            mask_closed = cv2.inRange(roi_hsv, lower_purple, upper_purple)
            is_closed = (cv2.countNonZero(mask_closed) / mask_closed.size) > 0.1
            
            inset, thickness = 5, 2
            inner_mask = np.zeros((h, w), dtype=np.uint8)
            cv2.rectangle(inner_mask, (inset, inset), (w - inset, h - inset), 255, thickness)
            
            status, max_px, final_color = "None", 0, (0, 255, 0)
            
            if is_closed:
                status, final_color = "Closed", (114, 71, 73)
            else:
                m_r1 = cv2.inRange(roi_hsv, lower_red1, upper_red1)
                m_r2 = cv2.inRange(roi_hsv, lower_red2, upper_red2)
                m_red = cv2.bitwise_and(cv2.bitwise_or(m_r1, m_r2), inner_mask)
                red_px = cv2.countNonZero(m_red)
                if red_px > 5:
                    max_px, status, final_color = red_px, "Red", (92, 71, 240)

                for name, cfg in rarity_configs.items():
                    m_c = cv2.bitwise_and(cv2.inRange(roi_hsv, np.array(cfg['lower']), np.array(cfg['upper'])), inner_mask)
                    px = cv2.countNonZero(m_c)
                    if px > max_px and px > 5:
                        max_px, status, final_color = px, name, cfg['bgr']
            
            grid_results.append({
                "pos": (x, y, w, h), "status": status, "color": final_color,
                "to_skip": False, "probability": 0.0
            })

        # Логика Сапера (соседи)
        def get_neighbors(idx):
            r, c = idx // num_cols, idx % num_cols
            res = []
            for dr, dc in [(-1,0), (1,0), (0,-1), (0,1)]:
                nr, nc = r + dr, c + dc
                if 0 <= nr < num_rows and 0 <= nc < num_cols:
                    res.append(nr * num_cols + nc)
            return res

        for i, cell in enumerate(grid_results):
            if cell["status"] in ["White", "Red"]:
                for n_idx in get_neighbors(i):
                    if n_idx < len(grid_results) and grid_results[n_idx]["status"] == "Closed":
                        grid_results[n_idx]["to_skip"] = True

        for i, cell in enumerate(grid_results):
            if cell["status"] == "Gold":
                valid = [n for n in get_neighbors(i) if n < len(grid_results) and 
                         grid_results[n]["status"] == "Closed" and not grid_results[n]["to_skip"]]
                if valid:
                    p = 1.0 / len(valid)
                    for v_idx in valid: grid_results[v_idx]["probability"] += p

        # Отрисовка с улучшенным отображением процентов
        for i, cell in enumerate(grid_results):
            x, y, w, h = cell["pos"]
            cv2.rectangle(output, (x, y), (x + w, y + h), cell["color"], 2)
            if cell["to_skip"]:
                cv2.line(output, (x+10, y+10), (x+w-10, y+h-10), (0, 0, 255), 2)
                cv2.line(output, (x+w-10, y+10), (x+10, y+h-10), (0, 0, 255), 2)
            elif cell["probability"] > 0:
                txt = f"{int(cell['probability'] * 100)}%"
                
                # Определение размера текста
                font_scale = 0.8
                font = cv2.FONT_HERSHEY_SIMPLEX
                thickness = 2
                
                # Получаем размеры текста
                (text_width, text_height), baseline = cv2.getTextSize(txt, font, font_scale, thickness)
                
                # Вычисляем координаты для размещения текста по центру ячейки
                text_x = x + (w - text_width) // 2
                text_y = y + (h + text_height) // 2
                
                # Рисуем текст
                cv2.putText(output, txt, (text_x, text_y), font, font_scale, (0, 255, 255), thickness)

        self.label.config(text=f"Найдено ячеек: {len(sorted_cells)}/30", fg="green")
        cv2.imshow(self.window_name, output)
        cv2.setWindowProperty(self.window_name, cv2.WND_PROP_TOPMOST, 1)

if __name__ == "__main__":
    root = tk.Tk()
    app = MinesweeperAssistant(root)
    root.mainloop()