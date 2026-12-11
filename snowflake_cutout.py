# -*- coding: utf-8 -*-
"""
Paper Snowflake Cutout - Pure Tkinter, single-file application.

Toolbar: V-Notch | Circle | Triangle | Reset
         Symmetry: 6-fold / 8-fold toggle
Canvas:  Radial preview of the folded wedge with symmetrical cuts applied.
"""

import math
import tkinter as tk
from tkinter import ttk

# ---------------------------------------------------------------------------
# Geometry helpers
# ---------------------------------------------------------------------------

def rotate_point(x, y, angle_rad, cx=0, cy=0):
    """Rotate (x, y) around (cx, cy) by angle_rad."""
    cos_a = math.cos(angle_rad)
    sin_a = math.sin(angle_rad)
    nx = cos_a * (x - cx) - sin_a * (y - cy) + cx
    ny = sin_a * (x - cx) + cos_a * (y - cy) + cy
    return nx, ny


def polygon_subtract(subject, clip_polygon):
    """
    Sutherland–Hodgman polygon clipping: returns the portion of *subject*
    that lies OUTSIDE *clip_polygon* (the "cut" region removed).
    We achieve a visual cut by drawing the clip polygon filled white on top.
    Returns the clip polygon itself (caller fills it white).
    """
    return clip_polygon


def mirror_points(points, angle_rad, cx, cy):
    """Mirror a list of (x,y) across the line through (cx,cy) at angle_rad."""
    result = []
    for x, y in points:
        # translate
        dx, dy = x - cx, y - cy
        # reflect across line at angle_rad
        cos2 = math.cos(2 * angle_rad)
        sin2 = math.sin(2 * angle_rad)
        rx = cos2 * dx + sin2 * dy
        ry = sin2 * dx - cos2 * dy
        result.append((rx + cx, ry + cy))
    return result


# ---------------------------------------------------------------------------
# Cut pattern definitions  (relative to a unit wedge, centre = 0,0)
# Each pattern is a list of polygons expressed in polar (r, theta_fraction)
# where theta_fraction ∈ [0, 1] maps to [0, wedge_angle].
# We convert to canvas coords inside SnowflakeCanvas.
# ---------------------------------------------------------------------------

CUT_PATTERNS = {
    "V-Notch": [
        # A narrow V cut from the outer edge toward the centre
        [(0.55, 0.45), (0.85, 0.50), (0.55, 0.55)],
    ],
    "Circle": [
        # Approximated circle near mid-radius using many small triangles
        # stored as a single polygon (16-gon)
        [(0.45 + 0.14 * math.cos(math.pi * 2 * i / 16),
          0.50 + 0.14 * math.sin(math.pi * 2 * i / 16))
         for i in range(16)],
    ],
    "Triangle": [
        # Equilateral-ish triangle cut
        [(0.40, 0.30), (0.70, 0.50), (0.40, 0.70)],
    ],
}


def polar_to_cartesian(r_frac, theta_frac, wedge_angle_rad, radius, cx, cy):
    """
    Convert a (r_fraction, theta_fraction) coordinate inside the wedge to
    canvas (x, y).

    r_frac       : 0 = centre, 1 = outer edge
    theta_frac   : 0 = left edge of wedge, 1 = right edge
    wedge_angle  : full wedge angle in radians
    radius       : pixel radius of the snowflake
    cx, cy       : canvas centre
    """
    r = r_frac * radius
    theta = (theta_frac - 0.5) * wedge_angle_rad   # centred on wedge bisector
    x = cx + r * math.cos(theta)
    y = cy + r * math.sin(theta)
    return x, y


# ---------------------------------------------------------------------------
# Main Application
# ---------------------------------------------------------------------------

class SnowflakeApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Paper Snowflake Cutout")
        self.resizable(True, True)
        self.configure(bg="#f0f4f8")

        self.folds = tk.IntVar(value=6)        # 6-fold or 8-fold
        self.active_cuts = []                  # list of pattern names applied
        self.canvas_size = 540

        self._build_ui()
        self._draw_snowflake()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self):
        # ── Top toolbar ────────────────────────────────────────────────
        toolbar = tk.Frame(self, bg="#1e293b", pady=6, padx=8)
        toolbar.pack(side=tk.TOP, fill=tk.X)

        title_lbl = tk.Label(
            toolbar, text="**  Paper Snowflake Cutout",
            bg="#1e293b", fg="#e2e8f0",
            font=("Segoe UI", 13, "bold")
        )
        title_lbl.pack(side=tk.LEFT, padx=(4, 20))

        # Cut pattern buttons
        btn_style = dict(
            bg="#3b82f6", fg="white",
            activebackground="#2563eb", activeforeground="white",
            relief=tk.FLAT, padx=12, pady=4,
            font=("Segoe UI", 10, "bold"), cursor="hand2",
            bd=0
        )
        patterns = ["V-Notch", "Circle", "Triangle"]
        for name in patterns:
            btn = tk.Button(
                toolbar, text=name,
                command=lambda n=name: self._apply_cut(n),
                **btn_style
            )
            btn.pack(side=tk.LEFT, padx=4)

        reset_btn = tk.Button(
            toolbar, text="Reset",
            command=self._reset,
            bg="#ef4444", fg="white",
            activebackground="#dc2626", activeforeground="white",
            relief=tk.FLAT, padx=12, pady=4,
            font=("Segoe UI", 10, "bold"), cursor="hand2",
            bd=0
        )
        reset_btn.pack(side=tk.LEFT, padx=(12, 4))

        # Separator
        sep = tk.Frame(toolbar, bg="#334155", width=1)
        sep.pack(side=tk.LEFT, fill=tk.Y, padx=12, pady=2)

        # Fold selector
        fold_lbl = tk.Label(
            toolbar, text="Symmetry:",
            bg="#1e293b", fg="#94a3b8",
            font=("Segoe UI", 10)
        )
        fold_lbl.pack(side=tk.LEFT)

        for folds, label in [(6, "6-fold"), (8, "8-fold")]:
            rb = tk.Radiobutton(
                toolbar, text=label, variable=self.folds, value=folds,
                command=self._on_fold_change,
                bg="#1e293b", fg="#e2e8f0",
                activebackground="#1e293b", activeforeground="#e2e8f0",
                selectcolor="#1e4780",
                font=("Segoe UI", 10)
            )
            rb.pack(side=tk.LEFT, padx=6)

        # ── Status bar ─────────────────────────────────────────────────
        self.status_var = tk.StringVar(value="Apply cut patterns to shape your snowflake.")
        status_bar = tk.Label(
            self, textvariable=self.status_var,
            bg="#e2e8f0", fg="#475569",
            font=("Segoe UI", 9), anchor="w", padx=10, pady=3
        )
        status_bar.pack(side=tk.BOTTOM, fill=tk.X)

        # ── Main area: canvas + right panel ────────────────────────────
        main_frame = tk.Frame(self, bg="#f0f4f8")
        main_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        # Canvas
        canvas_frame = tk.Frame(main_frame, bg="#ffffff",
                                relief=tk.FLAT, bd=0)
        canvas_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True,
                          padx=12, pady=12)

        self.canvas = tk.Canvas(
            canvas_frame,
            width=self.canvas_size, height=self.canvas_size,
            bg="#ffffff", highlightthickness=1,
            highlightbackground="#cbd5e1"
        )
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.bind("<Configure>", self._on_resize)

        # ── Right info panel ───────────────────────────────────────────
        right_panel = tk.Frame(main_frame, bg="#f8fafc",
                               relief=tk.FLAT, bd=0, width=190)
        right_panel.pack(side=tk.RIGHT, fill=tk.Y, padx=(0, 12), pady=12)
        right_panel.pack_propagate(False)

        tk.Label(
            right_panel, text="Applied Cuts",
            bg="#f8fafc", fg="#1e293b",
            font=("Segoe UI", 11, "bold")
        ).pack(anchor="w", padx=10, pady=(12, 4))

        self.cuts_listbox = tk.Listbox(
            right_panel,
            bg="#ffffff", fg="#1e293b",
            selectbackground="#3b82f6",
            font=("Segoe UI", 10),
            relief=tk.FLAT, bd=1,
            highlightthickness=1,
            highlightbackground="#e2e8f0",
            height=8
        )
        self.cuts_listbox.pack(fill=tk.X, padx=10, pady=4)

        remove_btn = tk.Button(
            right_panel, text="Remove Selected",
            command=self._remove_selected_cut,
            bg="#f1f5f9", fg="#475569",
            activebackground="#e2e8f0",
            relief=tk.FLAT, padx=8, pady=3,
            font=("Segoe UI", 9), cursor="hand2"
        )
        remove_btn.pack(fill=tk.X, padx=10, pady=(0, 8))

        tk.Frame(right_panel, bg="#e2e8f0", height=1).pack(
            fill=tk.X, padx=10, pady=4)

        tk.Label(
            right_panel, text="How to use",
            bg="#f8fafc", fg="#1e293b",
            font=("Segoe UI", 10, "bold")
        ).pack(anchor="w", padx=10, pady=(6, 2))

        help_text = (
            "1. Choose a symmetry\n"
            "   (6-fold or 8-fold).\n\n"
            "2. Click a cut button to\n"
            "   add that pattern.\n\n"
            "3. Stack multiple cuts\n"
            "   for complex designs.\n\n"
            "4. Click Reset to clear\n"
            "   all cuts."
        )
        tk.Label(
            right_panel, text=help_text,
            bg="#f8fafc", fg="#64748b",
            font=("Segoe UI", 9),
            justify=tk.LEFT, anchor="nw"
        ).pack(anchor="w", padx=10, pady=2)

    # ------------------------------------------------------------------
    # Event handlers
    # ------------------------------------------------------------------

    def _apply_cut(self, name):
        self.active_cuts.append(name)
        self.cuts_listbox.insert(tk.END, f"  {name}")
        self._update_status(f"Added '{name}' cut  --  {len(self.active_cuts)} cut(s) total.")
        self._draw_snowflake()

    def _reset(self):
        self.active_cuts.clear()
        self.cuts_listbox.delete(0, tk.END)
        self._update_status("All cuts cleared.")
        self._draw_snowflake()

    def _remove_selected_cut(self):
        sel = self.cuts_listbox.curselection()
        if not sel:
            return
        idx = sel[0]
        self.cuts_listbox.delete(idx)
        removed = self.active_cuts.pop(idx)
        self._update_status(f"Removed '{removed}' cut.")
        self._draw_snowflake()

    def _on_fold_change(self):
        self._update_status(
            f"Symmetry changed to {self.folds.get()}-fold.")
        self._draw_snowflake()

    def _on_resize(self, event):
        self._draw_snowflake()

    def _update_status(self, msg):
        self.status_var.set(msg)

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------

    def _draw_snowflake(self):
        self.canvas.delete("all")
        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()
        if w < 10 or h < 10:
            w, h = self.canvas_size, self.canvas_size

        cx = w / 2
        cy = h / 2
        radius = min(w, h) * 0.44
        n = self.folds.get()
        wedge_angle = 2 * math.pi / n          # angle of one wedge

        # Background circle (paper)
        self.canvas.create_oval(
            cx - radius, cy - radius,
            cx + radius, cy + radius,
            fill="#f8fafc", outline="#cbd5e1", width=1
        )

        # Draw each wedge segment
        for i in range(n):
            base_angle = i * wedge_angle - math.pi / 2  # start from top
            self._draw_wedge(cx, cy, radius, base_angle, wedge_angle)

        # Decorative centre dot
        r_dot = radius * 0.03
        self.canvas.create_oval(
            cx - r_dot, cy - r_dot,
            cx + r_dot, cy + r_dot,
            fill="#94a3b8", outline=""
        )

        # Thin fold lines
        for i in range(n):
            angle = -math.pi / 2 + i * wedge_angle
            x_end = cx + radius * math.cos(angle)
            y_end = cy + radius * math.sin(angle)
            self.canvas.create_line(
                cx, cy, x_end, y_end,
                fill="#cbd5e1", width=1, dash=(4, 4)
            )

    def _draw_wedge(self, cx, cy, radius, base_angle, wedge_angle):
        """Draw one wedge (paper segment) and apply all active cuts."""

        # ── Build wedge outline polygon ────────────────────────────────
        steps = 40
        wedge_pts = [(cx, cy)]
        for s in range(steps + 1):
            t = s / steps
            angle = base_angle + t * wedge_angle
            x = cx + radius * math.cos(angle)
            y = cy + radius * math.sin(angle)
            wedge_pts.append((x, y))
        wedge_pts.append((cx, cy))

        # Draw paper fill
        self.canvas.create_polygon(
            *[coord for pt in wedge_pts for coord in pt],
            fill="#e0f2fe", outline="#94a3b8", width=1
        )

        # ── Apply cuts ─────────────────────────────────────────────────
        for cut_name in self.active_cuts:
            if cut_name not in CUT_PATTERNS:
                continue
            polygons = CUT_PATTERNS[cut_name]

            for poly_frac in polygons:
                # Convert fractional coords → canvas coords
                cut_pts = [
                    polar_to_cartesian(
                        r, theta,
                        wedge_angle, radius, cx, cy
                    )
                    for r, theta in poly_frac
                ]

                # Rotate the cut to align with this wedge's base_angle
                # The cut is defined centred on angle 0 (east); rotate to base_angle + half wedge
                mid_angle = base_angle + wedge_angle / 2
                rotated = [
                    rotate_point(x, y, mid_angle, cx, cy)
                    for x, y in cut_pts
                ]

                # Draw cut as white polygon (the "removed" paper)
                if len(rotated) >= 3:
                    self.canvas.create_polygon(
                        *[coord for pt in rotated for coord in pt],
                        fill="#ffffff", outline="#bfdbfe", width=1
                    )

                    # Mirror cut across the wedge bisector for symmetry
                    mirror_angle = mid_angle
                    mirrored = mirror_points(rotated, mirror_angle, cx, cy)
                    self.canvas.create_polygon(
                        *[coord for pt in mirrored for coord in pt],
                        fill="#ffffff", outline="#bfdbfe", width=1
                    )

        # Re-draw wedge outline on top for clean borders
        self.canvas.create_polygon(
            *[coord for pt in wedge_pts for coord in pt],
            fill="", outline="#93c5fd", width=1
        )


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    app = SnowflakeApp()
    # Set a comfortable minimum and initial size
    app.geometry("820x600")
    app.minsize(640, 480)
    app.mainloop()
