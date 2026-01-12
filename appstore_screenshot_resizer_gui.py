import threading
from pathlib import Path
from dataclasses import dataclass

import customtkinter as ctk
from tkinter import filedialog, messagebox
from PIL import Image, ImageOps


# -----------------------------
# Presets App Store (iPhone + iPad)
# -----------------------------
SEP_IPHONE = "──────── iPhone ────────"
SEP_IPAD   = "──────── iPad ────────"

PRESETS = {
    SEP_IPHONE: None,

    # iPhone 6.7"
    "iPhone 6.7\" Portrait (1284×2778)": (1284, 2778),
    "iPhone 6.7\" Paysage (2778×1284)": (2778, 1284),

    # iPhone 6.5"
    "iPhone 6.5\" Portrait (1242×2688)": (1242, 2688),
    "iPhone 6.5\" Paysage (2688×1242)": (2688, 1242),

    SEP_IPAD: None,

    # iPad (acceptés App Store)
    "iPad Portrait (2064×2752)": (2064, 2752),
    "iPad Paysage (2752×2064)": (2752, 2064),
    "iPad Portrait (2048×2732)": (2048, 2732),
    "iPad Paysage (2732×2048)": (2732, 2048),

    "Custom…": None,
}

SUPPORTED_EXT = {".png", ".jpg", ".jpeg", ".webp"}


@dataclass
class JobSettings:
    target_w: int
    target_h: int
    mode: str          # "cover" or "contain"
    fmt: str           # "PNG" or "JPG"
    jpg_quality: int   # 1..100
    out_dir: Path
    add_suffix: bool
    background: tuple  # RGB background for contain


def human_size(path: Path) -> str:
    try:
        b = path.stat().st_size
        kb = b / 1024
        if kb < 1024:
            return f"{kb:.0f} KB"
        return f"{kb/1024:.1f} MB"
    except Exception:
        return ""


# -----------------------------
# UI
# -----------------------------
ctk.set_appearance_mode("System")      # "Dark" / "Light" / "System"
ctk.set_default_color_theme("blue")    # clean & modern


class App(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("App Store Screenshot Resizer")
        self.geometry("1100x680")
        self.minsize(980, 620)

        # State
        self.files: list[Path] = []
        self.selected_index: int | None = None
        self.preview_image_ref = None
        self.is_working = False

        # Layout: left (files), right (settings + preview)
        self.grid_columnconfigure(0, weight=1, uniform="a")
        self.grid_columnconfigure(1, weight=2, uniform="a")
        self.grid_rowconfigure(0, weight=1)

        self._build_left_panel()
        self._build_right_panel()

        # Default output dir
        self.out_dir_var.set(str(Path.home() / "Desktop" / "screenshots_out"))
        self._ensure_out_dir()

        # Default preset (iPhone 6.7 Portrait)
        self.preset_var.set("iPhone 6.7\" Portrait (1284×2778)")
        self._apply_preset()


    # -------------------------
    # Panels
    # -------------------------
    def _build_left_panel(self):
        left = ctk.CTkFrame(self, corner_radius=18)
        left.grid(row=0, column=0, padx=16, pady=16, sticky="nsew")
        left.grid_rowconfigure(2, weight=1)
        left.grid_columnconfigure(0, weight=1)

        title = ctk.CTkLabel(left, text="📸 Fichiers", font=ctk.CTkFont(size=18, weight="bold"))
        title.grid(row=0, column=0, padx=14, pady=(14, 8), sticky="w")

        btn_row = ctk.CTkFrame(left, fg_color="transparent")
        btn_row.grid(row=1, column=0, padx=14, pady=(0, 10), sticky="ew")
        btn_row.grid_columnconfigure((0, 1, 2), weight=1)

        self.add_btn = ctk.CTkButton(btn_row, text="➕ Ajouter", command=self.add_files)
        self.add_btn.grid(row=0, column=0, padx=(0, 8), sticky="ew")

        self.clear_btn = ctk.CTkButton(
            btn_row, text="🧹 Vider",
            fg_color="#2b2b2b", hover_color="#3a3a3a",
            command=self.clear_files
        )
        self.clear_btn.grid(row=0, column=1, padx=8, sticky="ew")

        self.remove_btn = ctk.CTkButton(
            btn_row, text="🗑️ Supprimer",
            fg_color="#8b1d1d", hover_color="#a82424",
            command=self.remove_selected
        )
        self.remove_btn.grid(row=0, column=2, padx=(8, 0), sticky="ew")

        # Scrollable list
        self.list_frame = ctk.CTkScrollableFrame(left, corner_radius=14)
        self.list_frame.grid(row=2, column=0, padx=14, pady=(0, 14), sticky="nsew")
        self.list_frame.grid_columnconfigure(0, weight=1)

        self._render_file_list()

    def _build_right_panel(self):
        right = ctk.CTkFrame(self, corner_radius=18)
        right.grid(row=0, column=1, padx=(0, 16), pady=16, sticky="nsew")
        right.grid_rowconfigure(3, weight=1)
        right.grid_columnconfigure(0, weight=1)

        header = ctk.CTkFrame(right, corner_radius=14)
        header.grid(row=0, column=0, padx=14, pady=14, sticky="ew")
        header.grid_columnconfigure(0, weight=1)

        h_title = ctk.CTkLabel(header, text="⚙️ Réglages", font=ctk.CTkFont(size=18, weight="bold"))
        h_title.grid(row=0, column=0, padx=12, pady=(10, 2), sticky="w")

        h_sub = ctk.CTkLabel(
            header,
            text="Choisis la taille App Store (iPhone/iPad), le mode et exporte en 1 clic.",
            text_color=("gray30", "gray75"),
            font=ctk.CTkFont(size=13)
        )
        h_sub.grid(row=1, column=0, padx=12, pady=(0, 10), sticky="w")

        settings = ctk.CTkFrame(right, corner_radius=14)
        settings.grid(row=1, column=0, padx=14, pady=(0, 14), sticky="ew")
        settings.grid_columnconfigure((0, 1, 2, 3), weight=1)

        # Preset dropdown (avec séparateurs)
        ctk.CTkLabel(settings, text="Preset").grid(row=0, column=0, padx=10, pady=(12, 6), sticky="w")
        self.preset_var = ctk.StringVar()
        self.preset_menu = ctk.CTkOptionMenu(
            settings,
            variable=self.preset_var,
            values=list(PRESETS.keys()),
            command=self._on_preset_selected
        )
        self.preset_menu.grid(row=0, column=1, columnspan=3, padx=10, pady=(12, 6), sticky="ew")

        # Width / Height
        ctk.CTkLabel(settings, text="Largeur (px)").grid(row=1, column=0, padx=10, pady=6, sticky="w")
        self.w_var = ctk.StringVar(value="1284")
        self.w_entry = ctk.CTkEntry(settings, textvariable=self.w_var)
        self.w_entry.grid(row=1, column=1, padx=10, pady=6, sticky="ew")

        ctk.CTkLabel(settings, text="Hauteur (px)").grid(row=1, column=2, padx=10, pady=6, sticky="w")
        self.h_var = ctk.StringVar(value="2778")
        self.h_entry = ctk.CTkEntry(settings, textvariable=self.h_var)
        self.h_entry.grid(row=1, column=3, padx=10, pady=6, sticky="ew")

        # Mode segmented
        ctk.CTkLabel(settings, text="Mode").grid(row=2, column=0, padx=10, pady=6, sticky="w")
        self.mode_var = ctk.StringVar(value="cover")
        self.mode_seg = ctk.CTkSegmentedButton(
            settings,
            values=["cover (recadrer)", "contain (sans recadrer)"],
            command=self._on_mode_change
        )
        self.mode_seg.grid(row=2, column=1, columnspan=3, padx=10, pady=6, sticky="ew")
        self.mode_seg.set("cover (recadrer)")

        # Format
        ctk.CTkLabel(settings, text="Format").grid(row=3, column=0, padx=10, pady=6, sticky="w")
        self.fmt_var = ctk.StringVar(value="PNG")
        self.fmt_menu = ctk.CTkOptionMenu(settings, variable=self.fmt_var, values=["PNG", "JPG"])
        self.fmt_menu.grid(row=3, column=1, padx=10, pady=6, sticky="ew")

        # JPG quality
        ctk.CTkLabel(settings, text="Qualité JPG").grid(row=3, column=2, padx=10, pady=6, sticky="w")
        self.quality_var = ctk.IntVar(value=95)
        self.quality_slider = ctk.CTkSlider(settings, from_=60, to=100, number_of_steps=40, variable=self.quality_var)
        self.quality_slider.grid(row=3, column=3, padx=10, pady=6, sticky="ew")

        # Output folder
        ctk.CTkLabel(settings, text="Dossier de sortie").grid(row=4, column=0, padx=10, pady=(6, 12), sticky="w")
        self.out_dir_var = ctk.StringVar()
        self.out_entry = ctk.CTkEntry(settings, textvariable=self.out_dir_var)
        self.out_entry.grid(row=4, column=1, columnspan=2, padx=10, pady=(6, 12), sticky="ew")
        self.out_btn = ctk.CTkButton(settings, text="📁 Choisir", command=self.choose_out_dir)
        self.out_btn.grid(row=4, column=3, padx=10, pady=(6, 12), sticky="ew")

        # Suffix checkbox
        self.suffix_var = ctk.BooleanVar(value=True)
        self.suffix_ck = ctk.CTkCheckBox(settings, text="Ajouter suffixe _WxH au nom", variable=self.suffix_var)
        self.suffix_ck.grid(row=5, column=0, columnspan=4, padx=10, pady=(0, 12), sticky="w")

        # Preview + progress area
        bottom = ctk.CTkFrame(right, corner_radius=14)
        bottom.grid(row=2, column=0, padx=14, pady=(0, 14), sticky="nsew")
        bottom.grid_rowconfigure(0, weight=1)
        bottom.grid_columnconfigure(1, weight=1)

        # Preview box
        preview_box = ctk.CTkFrame(bottom, corner_radius=14)
        preview_box.grid(row=0, column=0, padx=12, pady=12, sticky="ns")
        ctk.CTkLabel(preview_box, text="Aperçu", font=ctk.CTkFont(weight="bold")).grid(
            row=0, column=0, padx=10, pady=(10, 6), sticky="w"
        )
        self.preview_label = ctk.CTkLabel(
            preview_box,
            text="Ajoute des images\npour voir l’aperçu",
            width=320, height=420,
            corner_radius=12,
            fg_color=("gray90", "gray20")
        )
        self.preview_label.grid(row=1, column=0, padx=10, pady=(0, 10))

        # Actions + log
        action_box = ctk.CTkFrame(bottom, corner_radius=14)
        action_box.grid(row=0, column=1, padx=(0, 12), pady=12, sticky="nsew")
        action_box.grid_rowconfigure(3, weight=1)
        action_box.grid_columnconfigure(0, weight=1)

        self.convert_btn = ctk.CTkButton(action_box, text="🚀 Convertir", height=44, command=self.start_convert)
        self.convert_btn.grid(row=0, column=0, padx=12, pady=(12, 8), sticky="ew")

        self.progress = ctk.CTkProgressBar(action_box)
        self.progress.set(0)
        self.progress.grid(row=1, column=0, padx=12, pady=(0, 6), sticky="ew")

        self.status_var = ctk.StringVar(value="Prêt.")
        self.status_lbl = ctk.CTkLabel(action_box, textvariable=self.status_var, text_color=("gray30", "gray75"))
        self.status_lbl.grid(row=2, column=0, padx=12, pady=(0, 8), sticky="w")

        self.log_box = ctk.CTkTextbox(action_box, height=250, corner_radius=12)
        self.log_box.grid(row=3, column=0, padx=12, pady=(0, 12), sticky="nsew")
        self._log("✅ Lance l’app, ajoute tes screenshots, choisis la taille iPhone/iPad, puis Convertir.")


    # -------------------------
    # Presets handling
    # -------------------------
    def _on_preset_selected(self, value: str):
        # Ignore separators
        if value in (SEP_IPHONE, SEP_IPAD):
            # Revenir au dernier vrai preset utilisé (ou un défaut)
            current = self.preset_var.get()
            if current in (SEP_IPHONE, SEP_IPAD):
                self.preset_var.set("iPhone 6.7\" Portrait (1284×2778)")
            return

        self._apply_preset()

    def _apply_preset(self):
        label = self.preset_var.get()
        size = PRESETS.get(label)

        if label in (SEP_IPHONE, SEP_IPAD):
            return

        if size:
            w, h = size
            self.w_var.set(str(w))
            self.h_var.set(str(h))
            self.w_entry.configure(state="normal")
            self.h_entry.configure(state="normal")
        else:
            # custom
            self.w_entry.configure(state="normal")
            self.h_entry.configure(state="normal")


    # -------------------------
    # File list rendering
    # -------------------------
    def _render_file_list(self):
        for w in self.list_frame.winfo_children():
            w.destroy()

        if not self.files:
            empty = ctk.CTkLabel(self.list_frame, text="Aucun fichier.\nClique sur “Ajouter”.",
                                 text_color=("gray40", "gray70"))
            empty.grid(row=0, column=0, padx=10, pady=14, sticky="w")
            return

        for i, p in enumerate(self.files):
            row = ctk.CTkFrame(self.list_frame, corner_radius=12)
            row.grid(row=i, column=0, padx=8, pady=6, sticky="ew")
            row.grid_columnconfigure(0, weight=1)

            meta = f"{human_size(p)}  •  {p.suffix.lower()}"
            label = ctk.CTkLabel(row, text=f"{p.name}\n{meta}", justify="left")
            label.grid(row=0, column=0, padx=10, pady=8, sticky="w")

            btn = ctk.CTkButton(row, text="Voir", width=70, command=lambda idx=i: self.select_index(idx))
            btn.grid(row=0, column=1, padx=10, pady=8)

            if self.selected_index == i:
                row.configure(fg_color=("gray88", "gray25"))

    def select_index(self, idx: int):
        self.selected_index = idx
        self._render_file_list()
        self._update_preview()


    # -------------------------
    # Actions
    # -------------------------
    def add_files(self):
        if self.is_working:
            return
        paths = filedialog.askopenfilenames(
            title="Choisir des images",
            filetypes=[("Images", "*.png *.jpg *.jpeg *.webp")]
        )
        if not paths:
            return

        added = 0
        for s in paths:
            p = Path(s)
            if p.suffix.lower() in SUPPORTED_EXT and p not in self.files:
                self.files.append(p)
                added += 1

        if added:
            if self.selected_index is None:
                self.selected_index = 0
            self._render_file_list()
            self._update_preview()
            self._log(f"➕ {added} image(s) ajoutée(s).")
        else:
            self._log("ℹ️ Aucune image valide ajoutée.")

    def clear_files(self):
        if self.is_working:
            return
        self.files.clear()
        self.selected_index = None
        self._render_file_list()
        self.preview_label.configure(image=None, text="Ajoute des images\npour voir l’aperçu")
        self._log("🧹 Liste vidée.")

    def remove_selected(self):
        if self.is_working:
            return
        if self.selected_index is None or not self.files:
            return
        p = self.files.pop(self.selected_index)
        self._log(f"🗑️ Supprimé: {p.name}")
        if not self.files:
            self.selected_index = None
        else:
            self.selected_index = min(self.selected_index, len(self.files) - 1)
        self._render_file_list()
        self._update_preview()

    def choose_out_dir(self):
        if self.is_working:
            return
        d = filedialog.askdirectory(title="Choisir le dossier de sortie")
        if d:
            self.out_dir_var.set(d)
            self._ensure_out_dir()

    def _ensure_out_dir(self):
        try:
            out = Path(self.out_dir_var.get()).expanduser()
            out.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            messagebox.showerror("Dossier invalide", f"Impossible de créer ce dossier.\n\n{e}")

    def _on_mode_change(self, value: str):
        self.mode_var.set("cover" if value.startswith("cover") else "contain")


    # -------------------------
    # Preview
    # -------------------------
    def _update_preview(self):
        if self.selected_index is None or not self.files:
            self.preview_label.configure(image=None, text="Ajoute des images\npour voir l’aperçu")
            return

        p = self.files[self.selected_index]
        try:
            im = Image.open(p).convert("RGBA")
            preview_w, preview_h = 320, 420
            thumb = ImageOps.contain(im, (preview_w, preview_h), method=Image.Resampling.LANCZOS)

            ctk_img = ctk.CTkImage(light_image=thumb, dark_image=thumb, size=(thumb.width, thumb.height))
            self.preview_image_ref = ctk_img
            self.preview_label.configure(image=ctk_img, text="")
        except Exception as e:
            self.preview_label.configure(image=None, text="Aperçu indisponible")
            self._log(f"⚠️ Aperçu impossible: {p.name} ({e})")


    # -------------------------
    # Convert
    # -------------------------
    def start_convert(self):
        if self.is_working:
            return
        if not self.files:
            messagebox.showwarning("Aucune image", "Ajoute d’abord tes images.")
            return

        try:
            tw = int(self.w_var.get().strip())
            th = int(self.h_var.get().strip())
            if tw <= 0 or th <= 0:
                raise ValueError()
        except Exception:
            messagebox.showerror("Dimensions invalides", "Largeur/hauteur doivent être des entiers > 0.")
            return

        out_dir = Path(self.out_dir_var.get()).expanduser()
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            messagebox.showerror("Erreur dossier", f"Impossible d’utiliser ce dossier.\n\n{e}")
            return

        settings = JobSettings(
            target_w=tw,
            target_h=th,
            mode=self.mode_var.get(),
            fmt=self.fmt_var.get(),
            jpg_quality=int(self.quality_var.get()),
            out_dir=out_dir,
            add_suffix=bool(self.suffix_var.get()),
            background=(0, 0, 0),
        )

        self.is_working = True
        self._set_ui_enabled(False)
        self.progress.set(0)
        self.status_var.set("Conversion en cours…")
        self._log(f"🚀 Début conversion → {tw}x{th} | mode={settings.mode} | format={settings.fmt}")

        t = threading.Thread(target=self._convert_worker, args=(settings,), daemon=True)
        t.start()

    def _convert_worker(self, s: JobSettings):
        total = len(self.files)
        ok = 0

        for i, src in enumerate(self.files, start=1):
            try:
                self._convert_one(src, s)
                ok += 1
                self._ui_progress(i / total, f"OK: {src.name}")
            except Exception as e:
                self._ui_progress(i / total, f"ERREUR: {src.name} → {e}")

        def done():
            self.is_working = False
            self._set_ui_enabled(True)
            self.status_var.set(f"Terminé ✅  ({ok}/{total} exportées)")
            messagebox.showinfo("Terminé", f"Export terminé ✅\n\n{ok}/{total} images exportées.\nDossier: {s.out_dir}")

        self.after(0, done)

    def _convert_one(self, src: Path, s: JobSettings):
        im = Image.open(src)

        # Convert to RGBA for safe processing
        if im.mode not in ("RGB", "RGBA"):
            im = im.convert("RGBA")
        else:
            im = im.copy()

        target = (s.target_w, s.target_h)

        if s.mode == "cover":
            out = ImageOps.fit(im, target, method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
        else:
            contained = ImageOps.contain(im, target, method=Image.Resampling.LANCZOS)
            bg = Image.new("RGBA", target, s.background + (255,))
            x = (target[0] - contained.width) // 2
            y = (target[1] - contained.height) // 2
            bg.paste(contained, (x, y), contained if contained.mode == "RGBA" else None)
            out = bg

        suffix = f"_{s.target_w}x{s.target_h}" if s.add_suffix else ""
        base_name = src.stem + suffix

        if s.fmt == "PNG":
            dest = s.out_dir / f"{base_name}.png"
            out.save(dest, format="PNG", optimize=True)
        else:
            dest = s.out_dir / f"{base_name}.jpg"
            out_rgb = out.convert("RGB")
            out_rgb.save(dest, format="JPEG", quality=s.jpg_quality, optimize=True)


    # -------------------------
    # Helpers UI thread-safe
    # -------------------------
    def _ui_progress(self, value: float, msg: str):
        def _update():
            self.progress.set(max(0, min(1, value)))
            self._log(msg)
        self.after(0, _update)

    def _set_ui_enabled(self, enabled: bool):
        state = "normal" if enabled else "disabled"
        widgets = [
            self.add_btn, self.clear_btn, self.remove_btn, self.convert_btn, self.out_btn,
            self.preset_menu, self.w_entry, self.h_entry, self.fmt_menu, self.quality_slider, self.suffix_ck
        ]
        for w in widgets:
            try:
                w.configure(state=state)
            except Exception:
                pass

    def _log(self, text: str):
        self.log_box.insert("end", text + "\n")
        self.log_box.see("end")


if __name__ == "__main__":
    app = App()
    app.mainloop()
