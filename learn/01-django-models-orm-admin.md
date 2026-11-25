# Lesson 01: Django Apps, ORM Models, Migrations, Admin & `factory_boy`

## 1. Concepts (Bridged from FastAPI + SQLAlchemy + Alembic)

1. **Django Apps = Vertical Domain Slices**
   - In FastAPI, you usually organize `models/`, `schemas/`, and `routers/` horizontally, or group folders by feature without framework enforcement.
   - In Django, each entry in `INSTALLED_APPS` (`accounts`, `credentialing`, `scans`, `reviews`, `audit` in `backend/config/settings.py:46-51`) is a self-contained package owning its own `models.py`, `migrations/`, `admin.py`, and (in `M3`) `serializers.py` + `views.py`.
2. **Active Record (`Model.objects` & `instance.save()`) vs SQLAlchemy Unit-of-Work (`Session`)**
   - SQLAlchemy separates the `Session` (Unit of Work + Identity Map) from model classes.
   - Django uses the **Active Record** pattern: `Clip.objects.filter(...)` builds a lazy `QuerySet`, and `clip.save()` immediately issues an `INSERT` or `UPDATE`.
   - **Crucial Gotcha — No Identity Map!** In SQLAlchemy, querying row `X` twice inside one `Session` returns the *exact same Python object*. In Django, two queries for the same primary key instantiate **two independent Python objects**. If you mutate `review.save()` on one object while holding an older `clip` whose `clip.review` relation was already cached in memory, `clip.review` stays stale until `clip.refresh_from_db()` or a fresh PK lookup (`backend/scans/models.py:116-120`).
3. **`save()` Does NOT Call `full_clean()` Automatically!**
   - Coming from Pydantic, developers expect `RedactionBox(x=-0.5, ...).save()` to run field validators (`MinValueValidator(0.0)`). **It does not!** Django runs `full_clean()` automatically inside `ModelForm` / Django Admin, and DRF `ModelSerializer` runs field validators during `serializer.is_valid()`, whereas raw `Model.save()` goes straight to SQL unless you call `full_clean()` or enforce invariants inside `save()` / DB `CheckConstraint`s.
4. **Deterministic Migrations Without a Live DB (`makemigrations`)**
   - Unlike `alembic revision --autogenerate` (which diffs Python metadata against a running Postgres schema), `python manage.py makemigrations` replays your existing migration graph in memory and diffs it against `models.py`.

---

## 2. Code Tour (`file:line`)

1. `backend/config/settings.py:45-54` — Registers all five domain apps and sets `AUTH_USER_MODEL = "accounts.User"` *before* generating `0001_initial.py` migrations.
2. `backend/accounts/models.py:11-50` — Custom UUID `User(AbstractUser)` with `TextChoices` (`Role`) and explicit `sync_role_group()` (`lines 39-48`) instead of hidden `post_save` signals (`ADR-0009`).
3. `backend/credentialing/models.py:29-78` — `Rubric` (`OneToOneField` to `ScanType`) and `RubricCriterion` with composite `UniqueConstraint(fields=["rubric", "slug"])` (`lines 69-74`).
4. `backend/scans/models.py:13-124` — `Clip` lifecycle state (`PipelineStatus`, `RedactionStatus`), composite indexes (`lines 102-105`), and `counts_toward_credentialing` (`lines 112-120`).
5. `backend/scans/models.py:126-154` — `RedactionBox` stores normalized `[0.0, 1.0]` coordinates and `source`/`confidence`, intentionally omitting any `detected_text` column so OCR'd PHI never lands in PostgreSQL (`ADR-0004`).
6. `backend/reviews/models.py:38-67` — Fat-model domain logic: `Review.evaluate_against_rubric()` validates `1..5` integer scores, computes `ROUND_HALF_UP` `Decimal` averages, and sets `is_passing` against `clip.scan_type.rubric.min_passing_score` inside `save()`.
7. `backend/audit/models.py:13-70` — Two-layer append-only enforcement: `AuditEventQuerySet` (`lines 13-21`) blocks bulk `.update()`/`.delete()`, while `AuditEvent.save()` (`lines 61-66`) checks `self._state.adding` to block mutating existing rows.
8. `backend/audit/admin.py:11-34` — Read-only `AuditEventAdmin` overriding `has_add_permission`, `has_change_permission`, and `has_delete_permission` to `False`.
9. `backend/tests/factories.py:16-164` — `factory_boy` factories with PEP 695 generic typing (`BaseModelFactory[T]`) so `mypy` knows `ClipFactory()` returns a `Clip`.

---

## 3. Trace an Invariant: `Review.save()` → `Clip.counts_toward_credentialing`

Follow `backend/tests/test_models.py:70-103`:

1. `ReviewFactory(clip=clip, reviewer=reviewer, scores={"acquisition": 4, "quality": 4})` calls `Review.save()` (`backend/reviews/models.py:64`).
2. `save()` invokes `self.evaluate_against_rubric()` (`reviews/models.py:38`), verifying every criterion value is a non-boolean `int` in `1..5`, computing `Decimal("4.00")`, reading `self.clip.scan_type.rubric.min_passing_score` (`Decimal("3.50")`), and setting `self.is_passing = True`.
3. When `clip.counts_toward_credentialing` runs (`scans/models.py:112`), it checks `self.is_quarantined` first (`redaction_status != "confirmed"`). Even with a `4.00` review, `counts_toward_credentialing` returns `False` until human redaction confirmation flips `redaction_status = "confirmed"`.
4. Once confirmed, `Review.objects.filter(clip_id=self.pk, is_passing=True).exists()` (`scans/models.py:120`) executes an indexed `SELECT 1 ... LIMIT 1` check and returns `True`.

---

## 4. Why It's Built This Way

- **Explicit `sync_role_group()` over `post_save` signals (`ADR-0009`)**: Django signals execute implicitly inside `User.objects.create()`, migrations, and factories—making control flow hard to trace and causing extra queries per user creation. Calling `sync_role_group()` explicitly in `UserAdmin.save_model`, `UserFactory._create`, and account creation services keeps side effects grep-able.
- **`on_delete=models.PROTECT` on `ScanType`, `Cohort`, and `Review.reviewer`**: Unlike SQL's default or naive `CASCADE`, `PROTECT` prevents accidentally deleting 500 learner clips if a Director tries to delete a `ScanType` in `/admin/`.

---

## 5. Try It (Hands-On Exercises)

### Exercise 1: Add a DB-level `CheckConstraint` to `RedactionBox`
Validators (`MinValueValidator`) run in Python during `full_clean()` / DRF serialization, while `models.CheckConstraint` enforces bounds inside PostgreSQL/SQLite even on raw `.save()`. Add a `CheckConstraint` ensuring `x >= 0.0` and `x <= 1.0` in `RedactionBox.Meta.constraints`.

<details>
<summary>Solution</summary>

```python
constraints = [
    models.CheckConstraint(
        condition=models.Q(x__gte=0.0, x__lte=1.0),
        name="redaction_box_x_normalized",
    )
]
```
Note: In Django 5.1+, `CheckConstraint` uses `condition=` (replacing the older `check=` keyword). Run `uv run python manage.py makemigrations --dry-run` to preview the generated migration!
</details>

### Exercise 2: Test cross-clip `FeedbackNote` reply rejection
Write a test in `backend/tests/test_models.py` creating `clip_a` and `clip_b`, creating `note_a` on `clip_a`, and attempting to `full_clean()` a reply on `clip_b` with `parent=note_a`.

<details>
<summary>Solution</summary>

`FeedbackNote.clean()` (`backend/reviews/models.py:98-100`) compares `self.parent.clip_id != self.clip_id` and raises `ValidationError({"parent": "Reply must belong to the same Clip as parent note."})`.
</details>

### Exercise 3: Observe `bool` vs `int` gotcha in Python score validation
Look at `backend/reviews/models.py:48`: `if not isinstance(raw_val, int) or isinstance(raw_val, bool)`. Why did we explicitly reject `isinstance(raw_val, bool)`?

<details>
<summary>Solution</summary>

In Python, `bool` is a subclass of `int` (`issubclass(bool, int) == True`, and `True == 1`)! Without `isinstance(raw_val, bool)`, passing `{"acquisition": True}` in JSON would silently pass `isinstance(True, int)` and `1 <= True <= 5` as a score of `1`!
</details>

---

## 6. Quiz (5 Interview-Style Questions)

1. **Why must `AUTH_USER_MODEL = "accounts.User"` be configured before running the very first `migrate` in a Django project?**
<details>
<summary>Answer</summary>

Built-in apps like `django.contrib.admin` and `django.contrib.auth` generate foreign keys pointing to `settings.AUTH_USER_MODEL` (with UUID vs integer column types). Switching `AUTH_USER_MODEL` after initial migrations have run breaks the migration dependency graph and column types across existing tables.
</details>

2. **Why did `AuditEvent` need BOTH `AuditEvent.delete()` AND `AuditEventQuerySet.delete()` overridden to guarantee append-only immutability?**
<details>
<summary>Answer</summary>

In Django ORM, calling `AuditEvent.objects.filter(...).delete()` or `.update(...)` executes a bulk SQL `DELETE`/`UPDATE` directly through the `QuerySet` **without** instantiating models or calling `Model.save()` / `Model.delete()`! Overriding only the model methods leaves bulk QuerySet operations wide open.
</details>

3. **How does Django's lack of a Session Identity Map differ from SQLAlchemy when two variables reference the same database row?**
<details>
<summary>Answer</summary>

Django instantiates a fresh Python object per query. Mutating and saving `obj_a` updates the database row, but another in-memory variable `obj_b` (or a cached relation like `clip.review`) keeps its old attribute values until `refresh_from_db()` or a fresh query runs.
</details>

4. **Why does `RedactionBox` store normalized `[0.0, 1.0]` floats and omit the OCR-detected text string?**
<details>
<summary>Answer</summary>

Two reasons: (1) Privacy by design—storing OCR'd strings would copy burned-in patient names/MRNs into PostgreSQL rows, logs, and API payloads; (2) Resolution independence—normalized `[0, 1]` coordinates render accurately across responsive `<canvas>` sizes on the frontend and map cleanly to pixel dimensions `(x * width, y * height)` in `ffmpeg`/Pillow.
</details>

5. **Does calling `model_instance.save()` automatically run Django field `validators=[...]` and `Model.clean()`?**
<details>
<summary>Answer</summary>

No. `save()` writes directly to the database unless you explicitly call `full_clean()` (or validate via a DRF `Serializer` / `ModelForm`) or enforce the invariant inside `save()` / database `CheckConstraint`s.
</details>
