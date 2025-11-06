"""
Минимальный GUI для термо-обработки полётов.

Функции:
- Выбор директории полёта
- Запуск анализа (использует ThermalOverlayProcessor из extract_thermal_overlay.py)
- Результат складывает в <выбранная>/complete/{blended,overlay,thermal_only,hotspot,layers}
"""

import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path

from extract_thermal_overlay import ThermalOverlayProcessor


class ThermalGUI(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('Thermal Processor')
        self.geometry('760x460')
        self.resizable(False, False)

        self.folder_var = tk.StringVar()
        self.cmap_var = tk.StringVar(value='hot')
        self.alpha_var = tk.DoubleVar(value=0.5)
        self.align_var = tk.StringVar(value='to_thermal')
        self.grid_rows = tk.IntVar(value=0)
        self.grid_cols = tk.IntVar(value=0)
        self.global_scale = tk.BooleanVar(value=False)
        self.global_p_low = tk.DoubleVar(value=2.0)
        self.global_p_high = tk.DoubleVar(value=98.0)
        self.robust_roi = tk.BooleanVar(value=True)
        self.roi_p_low = tk.DoubleVar(value=5.0)
        self.roi_p_high = tk.DoubleVar(value=95.0)

        frm = ttk.Frame(self, padding=12)
        frm.pack(fill='both', expand=True)

        row = 0
        ttk.Label(frm, text='Папка полёта:').grid(row=row, column=0, sticky='w')
        ent = ttk.Entry(frm, textvariable=self.folder_var, width=72)
        ent.grid(row=row, column=1, sticky='we', padx=6)
        ttk.Button(frm, text='Выбрать...', command=self.pick_folder).grid(row=row, column=2)

        row += 1
        ttk.Label(frm, text='Colormap:').grid(row=row, column=0, sticky='w')
        ttk.Entry(frm, textvariable=self.cmap_var, width=16).grid(row=row, column=1, sticky='w')
        ttk.Label(frm, text='Alpha:').grid(row=row, column=1, sticky='e')
        ttk.Entry(frm, textvariable=self.alpha_var, width=6).grid(row=row, column=2, sticky='w')

        row += 1
        ttk.Label(frm, text='Align:').grid(row=row, column=0, sticky='w')
        ttk.Combobox(frm, textvariable=self.align_var, values=['to_thermal', 'to_visible'], width=16, state='readonly').grid(row=row, column=1, sticky='w')
        ttk.Label(frm, text='ROI grid (rows x cols):').grid(row=row, column=2, sticky='e')

        row += 1
        grid_frame = ttk.Frame(frm)
        grid_frame.grid(row=row, column=0, columnspan=3, sticky='w')
        ttk.Entry(grid_frame, textvariable=self.grid_rows, width=5).grid(row=0, column=0)
        ttk.Label(grid_frame, text='x').grid(row=0, column=1)
        ttk.Entry(grid_frame, textvariable=self.grid_cols, width=5).grid(row=0, column=2)

        row += 1
        ttk.Checkbutton(frm, text='Глобальная шкала по полету', variable=self.global_scale).grid(row=row, column=0, sticky='w')
        pfrm = ttk.Frame(frm)
        pfrm.grid(row=row, column=1, columnspan=2, sticky='w')
        ttk.Label(pfrm, text='pLow').grid(row=0, column=0)
        ttk.Entry(pfrm, textvariable=self.global_p_low, width=6).grid(row=0, column=1)
        ttk.Label(pfrm, text='pHigh').grid(row=0, column=2)
        ttk.Entry(pfrm, textvariable=self.global_p_high, width=6).grid(row=0, column=3)

        row += 1
        ttk.Checkbutton(frm, text='Robust ROI (усеченная средняя)', variable=self.robust_roi).grid(row=row, column=0, sticky='w')
        rfrm = ttk.Frame(frm)
        rfrm.grid(row=row, column=1, columnspan=2, sticky='w')
        ttk.Label(rfrm, text='ROI pLow').grid(row=0, column=0)
        ttk.Entry(rfrm, textvariable=self.roi_p_low, width=6).grid(row=0, column=1)
        ttk.Label(rfrm, text='ROI pHigh').grid(row=0, column=2)
        ttk.Entry(rfrm, textvariable=self.roi_p_high, width=6).grid(row=0, column=3)

        row += 1
        self.run_btn = ttk.Button(frm, text='Старт', command=self.start)
        self.run_btn.grid(row=row, column=0, pady=8, sticky='w')
        self.progress = ttk.Progressbar(frm, mode='indeterminate')
        self.progress.grid(row=row, column=1, columnspan=2, sticky='we', padx=6)

        row += 1
        self.log = tk.Text(frm, height=12, wrap='word')
        self.log.grid(row=row, column=0, columnspan=3, sticky='nsew', pady=8)
        frm.rowconfigure(row, weight=1)
        frm.columnconfigure(1, weight=1)

    def pick_folder(self):
        d = filedialog.askdirectory(title='Выберите папку полёта')
        if d:
            self.folder_var.set(d)

    def start(self):
        folder = self.folder_var.get().strip()
        if not folder:
            messagebox.showwarning('Внимание', 'Выберите папку полёта')
            return
        input_dir = Path(folder)
        if not input_dir.exists():
            messagebox.showerror('Ошибка', 'Папка не существует')
            return
        output_dir = input_dir / 'complete'
        self.progress.start(12)
        self.run_btn.config(state='disabled')
        threading.Thread(target=self._run_process, args=(input_dir, output_dir), daemon=True).start()

    def _log(self, text: str):
        self.log.insert('end', text + '\n')
        self.log.see('end')
        self.update_idletasks()

    def _run_process(self, input_dir: Path, output_dir: Path):
        try:
            self._log(f'Старт обработки: {input_dir}')
            roi = None
            if self.grid_rows.get() > 0 and self.grid_cols.get() > 0:
                roi = (self.grid_rows.get(), self.grid_cols.get())
            proc = ThermalOverlayProcessor(
                input_dir=str(input_dir),
                output_dir=str(output_dir),
                align_mode=self.align_var.get(),
                cmap=self.cmap_var.get(),
                alpha_blend=self.alpha_var.get(),
                roi_grid=roi,
                use_global_scale=self.global_scale.get(),
                global_percentiles=(self.global_p_low.get(), self.global_p_high.get()),
                robust_roi=self.robust_roi.get(),
                roi_percentiles=(self.roi_p_low.get(), self.roi_p_high.get()),
            )
            results = proc.process_all()
            self._log(f'Готово. Обработано {len(results)} изображений')
            messagebox.showinfo('Готово', f'Обработано {len(results)} изображений. Результат: {output_dir}')
        except Exception as e:
            self._log(f'Ошибка: {e}')
            messagebox.showerror('Ошибка', str(e))
        finally:
            self.progress.stop()
            self.run_btn.config(state='normal')


def main():
    app = ThermalGUI()
    app.mainloop()


if __name__ == '__main__':
    main()


