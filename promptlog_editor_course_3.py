"""Prompt log editor for coursework using generative AI.

Uses only Python's standard library (Tkinter). Run with: python promptlog_editor.py
"""
from __future__ import annotations

import json
import tkinter as tk
from datetime import date
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Any


PHASES = [
    {
        "phase": "1. Exercise and independent solution",
        "purpose": "Record your first attempt before working with GenAI, as recommended by the coursework guideline.",
        "fields": [
            ("turn_or_date", "Turn or date", "text"),
            ("exercise_or_problem", "Exercise or problem", "long"),
            ("independent_prompt_or_notes", "Your independent approach / notes", "long"),
            ("independent_solution", "Independent solution (or reference to attached work)", "long"),
            ("reasoning_and_assumptions", "Reasoning, assumptions, and questions", "long"),
            ("confidence_and_difficulties", "Confidence and difficulties", "long"),
        ],
    },
    {
        "phase": "2. GenAI-assisted work and prompt log",
        "purpose": "Preserve prompts, relevant chatbot contributions, and your decisions across iterations.",
        "fields": [
            ("turn_or_date", "Turn or date", "text"),
            ("tool_or_model", "Tool or model (optional)", "text"),
            ("prompt_to_chatbot", "Prompt sent to chatbot", "long"),
            ("chatbot_response_or_reference", "Chatbot response (or reference to saved response)", "long"),
            ("how_i_used_or_changed_response", "How I used, checked, or changed the response", "long"),
            ("verification_or_sources", "Verification, sources, or checks", "long"),
            ("what_i_learned", "What I learned", "long"),
            ("next_prompt_or_action", "Next prompt or action", "long"),
        ],
    },
    {
        "phase": "3. Compare and evaluate solutions",
        "purpose": "Evaluate and compare the independent and GenAI-assisted solutions using scholarly reasoning.",
        "fields": [
            ("turn_or_date", "Turn or date", "text"),
            ("genai_assisted_solution", "GenAI-assisted solution (or reference to attached work)", "long"),
            ("similarities", "Similarities between solutions", "long"),
            ("differences", "Differences between solutions", "long"),
            ("evaluation_criteria", "Evaluation criteria (one item per line)", "list"),
            ("independent_solution_evaluation", "Evaluation of independent solution", "long"),
            ("genai_solution_evaluation", "Evaluation of GenAI-assisted solution", "long"),
            ("errors_or_limitations_found", "Errors, limitations, or unsupported claims found", "long"),
            ("preferred_solution_and_justification", "Preferred solution and scholarly justification", "long"),
            ("how_my_understanding_changed", "How my understanding changed", "long"),
        ],
    },
    {
        "phase": "4. Final reflection and oral examination preparation",
        "purpose": "Connect the exercise and use of GenAI to course content and prepare to explain your reasoning orally.",
        "fields": [
            ("turn_or_date", "Turn or date", "text"),
            ("final_deliverable_or_reference", "Final deliverable or reference", "long"),
            ("course_concepts_and_sources", "Relevant course concepts and scholarly sources", "long"),
            ("what_i_can_explain_orally", "What I can explain orally and why", "long"),
            ("questions_for_oral_exam", "Questions I should be ready to discuss (one per line)", "list"),
            ("critical_reflection_on_genai", "Critical reflection on GenAI's contribution and limitations", "long"),
            ("remaining_questions", "Remaining questions or next steps", "long"),
        ],
    },
]


def blank_entry(phase: dict[str, Any]) -> dict[str, Any]:
    return {key: ([] if kind == "list" else "") for key, _, kind in phase["fields"]}


def new_document() -> dict[str, Any]:
    return {"promptlog": {
        "schema_version": "1.0",
        "session": {"title": "", "student_name": "", "date_started": date.today().isoformat(),
                    "learning_context": "", "overall_learning_goal": "", "final_deliverable_or_outcome": ""},
        "coursework_guideline": "Recommended workflow: first attempt an independent solution, then work with GenAI; save this prompt log with the exercise; compare and evaluate both solutions and be prepared to discuss the scholarly content and your critical evaluation of GenAI in the oral examination. No limits on GenAI use are specified here.",
        "exercises": [{"title": "Exercise 1", "phases": [{"phase": p["phase"], "purpose": p["purpose"], "entries": [blank_entry(p)]} for p in PHASES]}]
    }}


def blank_exercise(title: str) -> dict[str, Any]:
    return {"title": title, "phases": [{"phase": p["phase"], "purpose": p["purpose"], "entries": [blank_entry(p)]} for p in PHASES]}


class PromptLogEditor(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Coursework Prompt Log Editor")
        self.geometry("1050x780")
        self.minsize(760, 560)
        self.doc = new_document()
        self.exercise_index = 0
        self.path: Path | None = None
        self.dirty = False
        self.suspend_dirty = False
        self._build()
        self._load_session()
        self._load_phase(0, 0)
        self.protocol("WM_DELETE_WINDOW", self._close)

    def _build(self) -> None:
        toolbar = ttk.Frame(self, padding=8)
        toolbar.pack(fill="x")
        for label, action in (("New", self.new), ("Open…", self.open_file), ("Save", self.save), ("Save as…", self.save_as)):
            ttk.Button(toolbar, text=label, command=action).pack(side="left", padx=(0, 6))
        self.status = ttk.Label(toolbar, text="New prompt log")
        self.status.pack(side="right")

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        self.session_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.session_tab, text="Session")
        self.session_vars: dict[str, tk.Text] = {}
        self._make_fields(self.session_tab, [
            ("title", "Exercise / prompt log title", "text"), ("student_name", "Student name", "text"),
            ("date_started", "Date started", "text"), ("learning_context", "Course and learning context", "long"),
            ("overall_learning_goal", "Overall learning goal", "long"),
            ("final_deliverable_or_outcome", "Final deliverable or outcome", "long"),
        ], self.session_vars)
        exercise_bar = ttk.Frame(self.session_tab, padding=(8, 2, 8, 8))
        exercise_bar.grid(row=20, column=0, columnspan=3, sticky="ew")
        ttk.Label(exercise_bar, text="Exercise").pack(side="left", padx=(0, 8))
        self.exercise_choice = ttk.Combobox(exercise_bar, state="readonly", width=32)
        self.exercise_choice.pack(side="left", padx=(0, 8))
        self.exercise_choice.bind("<<ComboboxSelected>>", self._select_exercise)
        ttk.Button(exercise_bar, text="＋ Add exercise", command=self.add_exercise).pack(side="left", padx=4)
        ttk.Button(exercise_bar, text="Rename", command=self.rename_exercise).pack(side="left", padx=4)
        ttk.Button(exercise_bar, text="Delete", command=self.delete_exercise).pack(side="left", padx=4)
        self._refresh_exercise_choice()

        for pidx, phase in enumerate(PHASES):
            tab = ttk.Frame(self.notebook)
            self.notebook.add(tab, text=f"{pidx + 1}. {phase['phase'].split('. ', 1)[-1][:24]}")
            top = ttk.Frame(tab, padding=(8, 8, 8, 4)); top.pack(fill="x")
            ttk.Label(top, text=phase["purpose"], wraplength=900).pack(side="left", fill="x", expand=True)
            ttk.Button(top, text="＋ Add iteration", command=lambda i=pidx: self.add_entry(i)).pack(side="right")
            nav = ttk.Frame(tab, padding=(8, 4)); nav.pack(fill="x")
            ttk.Button(nav, text="‹ Previous", command=lambda i=pidx: self.change_entry(i, -1)).pack(side="left")
            counter = ttk.Label(nav, text=""); counter.pack(side="left", padx=10)
            ttk.Button(nav, text="Next ›", command=lambda i=pidx: self.change_entry(i, 1)).pack(side="left")
            ttk.Button(nav, text="Delete iteration", command=lambda i=pidx: self.delete_entry(i)).pack(side="right")
            container = ttk.Frame(tab); container.pack(fill="both", expand=True, padx=8, pady=(0, 8))
            canvas = tk.Canvas(container, highlightthickness=0)
            scroll = ttk.Scrollbar(container, orient="vertical", command=canvas.yview)
            body = ttk.Frame(canvas, padding=8)
            body.bind("<Configure>", lambda e, c=canvas: c.configure(scrollregion=c.bbox("all")))
            canvas.create_window((0, 0), window=body, anchor="nw", tags="body")
            canvas.configure(yscrollcommand=scroll.set)
            canvas.bind("<Configure>", lambda e, c=canvas: c.itemconfigure("body", width=e.width))
            canvas.pack(side="left", fill="both", expand=True); scroll.pack(side="right", fill="y")
            widgets: dict[str, tk.Text] = {}
            self._make_fields(body, phase["fields"], widgets)
            self.phase_ui.append((widgets, counter))
        self.notebook.bind("<<NotebookTabChanged>>", self._tab_changed)
        self._active_phase = 0
        self._active_entry = [0] * len(PHASES)

    @property
    def phase_ui(self):
        if not hasattr(self, "_phase_ui"):
            self._phase_ui = []
        return self._phase_ui

    def _make_fields(self, parent: ttk.Frame, fields: list[tuple[str, str, str]], store: dict[str, tk.Text]) -> None:
        parent.columnconfigure(1, weight=1)
        for row, (key, label, kind) in enumerate(fields):
            ttk.Label(parent, text=label, wraplength=235).grid(row=row, column=0, sticky="nw", padx=(0, 12), pady=5)
            height = 1 if kind == "text" else (4 if kind == "list" else 5)
            widget = tk.Text(parent, height=height, wrap="word", undo=True)
            widget.grid(row=row, column=1, sticky="ew", pady=5)
            widget.bind("<<Modified>>", self._modified)
            if kind == "list":
                ttk.Label(parent, text="One item per line", foreground="#666").grid(row=row, column=2, sticky="nw", padx=8, pady=5)
            store[key] = widget

    def _modified(self, event=None) -> None:
        widget = event.widget if event else None
        if widget is not None:
            widget.edit_modified(False)
        if not self.suspend_dirty:
            self.dirty = True
            self._set_status()

    def _set_status(self) -> None:
        name = str(self.path) if self.path else "New prompt log"
        self.status.configure(text=("● Unsaved changes — " if self.dirty else "") + name)

    def _get(self, widgets: dict[str, tk.Text], fields: list[tuple[str, str, str]]) -> dict[str, Any]:
        out = {}
        for key, _, kind in fields:
            value = widgets[key].get("1.0", "end-1c")
            out[key] = [line.strip() for line in value.splitlines() if line.strip()] if kind == "list" else value
        return out

    def _put(self, widgets: dict[str, tk.Text], fields: list[tuple[str, str, str]], values: dict[str, Any]) -> None:
        for key, _, kind in fields:
            w = widgets[key]; w.delete("1.0", "end")
            value = values.get(key, [] if kind == "list" else "")
            w.insert("1.0", "\n".join(str(x) for x in value) if kind == "list" and isinstance(value, list) else str(value or ""))
            w.edit_modified(False)

    def _load_session(self) -> None:
        self.suspend_dirty = True
        self._put(self.session_vars, [("title", "", "text"), ("student_name", "", "text"), ("date_started", "", "text"),
                    ("learning_context", "", "long"), ("overall_learning_goal", "", "long"), ("final_deliverable_or_outcome", "", "long")], self.doc["promptlog"]["session"])
        self.suspend_dirty = False

    def _capture_session(self) -> None:
        fields = [("title", "", "text"), ("student_name", "", "text"), ("date_started", "", "text"),
                  ("learning_context", "", "long"), ("overall_learning_goal", "", "long"), ("final_deliverable_or_outcome", "", "long")]
        self.doc["promptlog"]["session"] = self._get(self.session_vars, fields)

    def _exercise(self) -> dict[str, Any]:
        return self.doc["promptlog"]["exercises"][self.exercise_index]

    def _capture_phase(self, idx: int) -> None:
        widgets, _ = self.phase_ui[idx]
        self._exercise()["phases"][idx]["entries"][self._active_entry[idx]] = self._get(widgets, PHASES[idx]["fields"])

    def _load_phase(self, idx: int, entry: int) -> None:
        self.suspend_dirty = True
        self._put(self.phase_ui[idx][0], PHASES[idx]["fields"], self._exercise()["phases"][idx]["entries"][entry])
        self.phase_ui[idx][1].configure(text=f"Iteration {entry + 1} of {len(self._exercise()['phases'][idx]['entries'])}")
        self.suspend_dirty = False

    def _tab_changed(self, event=None) -> None:
        if not self.phase_ui: return
        new = self.notebook.index(self.notebook.select()) - 1
        if new == self._active_phase: return
        if self._active_phase >= 0:
            self._capture_phase(self._active_phase)
        self._capture_session()
        if new >= 0:
            self._active_phase = new
            self._load_phase(new, self._active_entry[new])
        else: self._active_phase = -1

    def add_entry(self, idx: int) -> None:
        self._capture_session()
        if idx == self._active_phase: self._capture_phase(idx)
        entries = self._exercise()["phases"][idx]["entries"]
        entries.append(blank_entry(PHASES[idx])); self._active_entry[idx] = len(entries) - 1
        self.notebook.select(idx + 1); self._active_phase = idx; self._load_phase(idx, self._active_entry[idx])
        self.dirty = True; self._set_status()

    def change_entry(self, idx: int, delta: int) -> None:
        entries = self._exercise()["phases"][idx]["entries"]
        target = self._active_entry[idx] + delta
        if not 0 <= target < len(entries): return
        if idx == self._active_phase: self._capture_phase(idx)
        self._active_entry[idx] = target; self._load_phase(idx, target)

    def delete_entry(self, idx: int) -> None:
        entries = self._exercise()["phases"][idx]["entries"]
        if len(entries) == 1:
            messagebox.showinfo("Keep one iteration", "Each phase must contain at least one entry.", parent=self); return
        if not messagebox.askyesno("Delete iteration", "Delete this iteration?", parent=self): return
        if idx == self._active_phase: self._capture_phase(idx)
        del entries[self._active_entry[idx]]
        self._active_entry[idx] = min(self._active_entry[idx], len(entries) - 1)
        self._load_phase(idx, self._active_entry[idx]); self.dirty = True; self._set_status()

    def _collect(self) -> dict[str, Any]:
        self._capture_session()
        if self._active_phase >= 0: self._capture_phase(self._active_phase)
        return self.doc

    def _refresh_exercise_choice(self) -> None:
        exercises = self.doc["promptlog"]["exercises"]
        self.exercise_choice["values"] = [x["title"] for x in exercises]
        if exercises:
            self.exercise_choice.current(self.exercise_index)

    def _select_exercise(self, event=None) -> None:
        target = self.exercise_choice.current()
        if target < 0 or target == self.exercise_index:
            return
        if self._active_phase >= 0:
            self._capture_phase(self._active_phase)
        self._capture_session()
        self.exercise_index = target
        self._active_entry = [0] * len(PHASES)
        if self._active_phase >= 0:
            self._load_phase(self._active_phase, 0)

    def add_exercise(self) -> None:
        self._collect()
        items = self.doc["promptlog"]["exercises"]
        self.exercise_index = len(items)
        items.append(blank_exercise(f"Exercise {len(items) + 1}"))
        self._active_entry = [0] * len(PHASES)
        self._refresh_exercise_choice()
        if self._active_phase >= 0:
            self._load_phase(self._active_phase, 0)
        self.dirty = True
        self._set_status()

    def rename_exercise(self) -> None:
        from tkinter.simpledialog import askstring
        current = self._exercise()["title"]
        title = askstring("Rename exercise", "Exercise title:", initialvalue=current, parent=self)
        if title and title.strip():
            self._exercise()["title"] = title.strip()
            self._refresh_exercise_choice()
            self.dirty = True
            self._set_status()

    def delete_exercise(self) -> None:
        exercises = self.doc["promptlog"]["exercises"]
        if len(exercises) == 1:
            messagebox.showinfo("Keep one exercise", "A prompt log must contain at least one exercise.", parent=self)
            return
        if not messagebox.askyesno("Delete exercise", f"Delete '{self._exercise()['title']}' and all its entries?", parent=self):
            return
        del exercises[self.exercise_index]
        self.exercise_index = min(self.exercise_index, len(exercises) - 1)
        self._active_entry = [0] * len(PHASES)
        self._refresh_exercise_choice()
        if self._active_phase >= 0:
            self._load_phase(self._active_phase, 0)
        self.dirty = True
        self._set_status()

    def _confirm_discard(self) -> bool:
        if not self.dirty: return True
        answer = messagebox.askyesnocancel("Unsaved changes", "Save changes before continuing?", parent=self)
        if answer is None: return False
        return self.save() if answer else True

    def new(self) -> None:
        if not self._confirm_discard(): return
        self.doc = new_document(); self.path = None; self.exercise_index = 0; self._active_entry = [0] * len(PHASES)
        self._refresh_exercise_choice()
        self._load_session(); self._load_phase(max(self._active_phase, 0), 0); self.dirty = False; self._set_status()
        self.notebook.select(0); self._active_phase = -1

    def open_file(self) -> None:
        if not self._confirm_discard(): return
        filename = filedialog.askopenfilename(parent=self, filetypes=[("JSON prompt logs", "*.json"), ("All files", "*.*")])
        if not filename: return
        try:
            loaded = json.loads(Path(filename).read_text(encoding="utf-8"))
            root = loaded.get("promptlog")
            if not isinstance(root, dict) or not isinstance(root.get("session"), dict):
                raise ValueError("Expected a promptlog object with a session.")
            source_exercises = root.get("exercises")
            if not isinstance(source_exercises, list):
                source_exercises = [{"title": root.get("session", {}).get("title") or "Exercise 1", "phases": root.get("phases", [])}]
            exercises = []
            for ex_index, source in enumerate(source_exercises):
                source_phases = source.get("phases", []) if isinstance(source, dict) else []
                phases = []
                for p in PHASES:
                    phase_title = p["phase"].split(". ", 1)[-1]
                    match = next((x for x in source_phases if isinstance(x, dict) and isinstance(x.get("phase"), str)
                                  and x["phase"].split(". ", 1)[-1] == phase_title), None)
                    entries = match.get("entries", []) if match else []
                    clean = [{k: entry.get(k, [] if kind == "list" else "") for k, _, kind in p["fields"]}
                             if isinstance(entry, dict) else blank_entry(p) for entry in entries] if isinstance(entries, list) else []
                    phases.append({"phase": p["phase"], "purpose": p["purpose"], "entries": clean or [blank_entry(p)]})
                title = source.get("title", f"Exercise {ex_index + 1}") if isinstance(source, dict) else f"Exercise {ex_index + 1}"
                exercises.append({"title": title, "phases": phases})
            self.doc = {"promptlog": {"schema_version": root.get("schema_version", "1.0"), "session": root["session"],
                                      "coursework_guideline": root.get("coursework_guideline", new_document()["promptlog"]["coursework_guideline"]),
                                      "exercises": exercises or [blank_exercise("Exercise 1")]}}
            self.path = Path(filename); self.exercise_index = 0; self._active_entry = [0] * len(PHASES)
            self._refresh_exercise_choice()
            self._load_session(); self._active_phase = -1; self.notebook.select(0); self._load_phase(0, 0)
            self.dirty = False; self._set_status()
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            messagebox.showerror("Could not open prompt log", str(exc), parent=self)

    def save(self) -> bool:
        if self.path is None: return self.save_as()
        try:
            self.path.write_text(json.dumps(self._collect(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            self.dirty = False; self._set_status(); return True
        except OSError as exc:
            messagebox.showerror("Could not save prompt log", str(exc), parent=self); return False

    def save_as(self) -> bool:
        filename = filedialog.asksaveasfilename(parent=self, defaultextension=".json", filetypes=[("JSON prompt logs", "*.json")])
        if not filename: return False
        self.path = Path(filename); return self.save()

    def _close(self) -> None:
        if self._confirm_discard(): self.destroy()


if __name__ == "__main__":
    app = PromptLogEditor()
    app.mainloop()
