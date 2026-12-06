package org.saada.agent;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.SharedPreferences;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.text.Editable;
import android.text.TextWatcher;
import android.text.InputType;
import android.text.InputFilter;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.ArrayAdapter;
import android.widget.Spinner;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.text.DateFormat;
import java.util.Date;
import java.util.Locale;

public final class MainActivity extends Activity {
    private static final String PREFS = "saada_local_vault";
    private static final String NOTES_KEY = "notes_v1";
    private static final String ENCRYPTED_NOTES_KEY = "notes_enc_v1";
    private static final int MAX_NOTES = 100;
    private static final int MAX_NOTE_LENGTH = 2000;

    private SharedPreferences preferences;
    private EditText noteEditor;
    private EditText searchEditor;
    private LinearLayout notesContainer;
    private TextView countLabel;
    private JSONArray notes;
    private boolean vaultAvailable = true;

    private int dp(float value) {
        return (int) (value * getResources().getDisplayMetrics().density + 0.5f);
    }

    private TextView label(String value, float size, boolean bold) {
        TextView view = new TextView(this);
        view.setText(value);
        view.setTextSize(size);
        view.setTextColor(0xFF172033);
        view.setGravity(Gravity.RIGHT);
        view.setTextDirection(View.TEXT_DIRECTION_RTL);
        if (bold) view.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        view.setPadding(dp(2), dp(6), dp(2), dp(6));
        return view;
    }

    private GradientDrawable surface(int color, int stroke) {
        GradientDrawable drawable = new GradientDrawable();
        drawable.setColor(color);
        drawable.setCornerRadius(dp(16));
        if (stroke != 0) drawable.setStroke(dp(1), stroke);
        return drawable;
    }

    private LinearLayout card() {
        LinearLayout card = new LinearLayout(this);
        card.setOrientation(LinearLayout.VERTICAL);
        card.setPadding(dp(16), dp(12), dp(16), dp(12));
        card.setBackground(surface(0xFFF3F6FA, 0xFFE2E8F0));
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        params.setMargins(0, dp(7), 0, dp(7));
        card.setLayoutParams(params);
        return card;
    }

    private Button button(String caption, int color) {
        Button button = new Button(this);
        button.setText(caption);
        button.setTextColor(0xFFFFFFFF);
        button.setTextSize(14);
        button.setAllCaps(false);
        button.setBackground(surface(color, 0));
        button.setPadding(dp(12), dp(4), dp(12), dp(4));
        return button;
    }


    private EditText decisionField(String hint, int inputType) {
        EditText field = new EditText(this);
        field.setHint(hint);
        field.setTextSize(14);
        boolean multiLine = (inputType & InputType.TYPE_TEXT_FLAG_MULTI_LINE) != 0;
        field.setSingleLine(!multiLine);
        if (multiLine) {
            field.setMinLines(2);
            field.setMaxLines(4);
            field.setFilters(new InputFilter[] { new InputFilter.LengthFilter(4000) });
        } else {
            field.setFilters(new InputFilter[] { new InputFilter.LengthFilter(16) });
        }
        field.setInputType(inputType);
        field.setGravity(Gravity.RIGHT);
        field.setTextDirection(View.TEXT_DIRECTION_RTL);
        field.setPadding(dp(12), dp(8), dp(12), dp(8));
        field.setBackground(surface(0xFFFFFFFF, 0xFFCBD5E1));
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        params.setMargins(0, dp(4), 0, dp(4));
        field.setLayoutParams(params);
        return field;
    }

    private void addSiroPanel(LinearLayout page) {
        LinearLayout panel = card();
        panel.addView(label("بوابة SIRO للمقارنة", 18, true));
        panel.addView(label("أدخل مخرجات خبيرين للمقارنة التجريبية. هذه الواجهة لا تشغّل نموذج ذكاء اصطناعي؛ ولا تعتبر الثقة أو الأدلة المدخلة حقائق متحققة. لا تضع بيانات شخصية أو أسراراً في هذه الحقول.", 13, false));

        EditText answerA = decisionField("إجابة الخبير A", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE);
        EditText answerB = decisionField("إجابة الخبير B", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE);
        EditText confidenceA = decisionField("ثقة A من 0 إلى 100", InputType.TYPE_CLASS_NUMBER | InputType.TYPE_NUMBER_FLAG_DECIMAL);
        EditText confidenceB = decisionField("ثقة B من 0 إلى 100", InputType.TYPE_CLASS_NUMBER | InputType.TYPE_NUMBER_FLAG_DECIMAL);
        EditText evidenceA = decisionField("عدد أدلة A", InputType.TYPE_CLASS_NUMBER);
        EditText evidenceB = decisionField("عدد أدلة B", InputType.TYPE_CLASS_NUMBER);
        EditText ood = decisionField("تقدير خروج السؤال عن النطاق من 0 إلى 100", InputType.TYPE_CLASS_NUMBER | InputType.TYPE_NUMBER_FLAG_DECIMAL);

        panel.addView(label("مخرجات الخبراء", 14, true));
        panel.addView(answerA);
        panel.addView(answerB);
        panel.addView(label("مدخلات التقييم (يدوية وغير موثقة تلقائياً)", 14, true));
        panel.addView(confidenceA);
        panel.addView(confidenceB);
        panel.addView(evidenceA);
        panel.addView(evidenceB);
        panel.addView(ood);

        Spinner risk = new Spinner(this);
        String[] riskLabels = {"مخاطر منخفضة", "مخاطر متوسطة", "مخاطر عالية", "مخاطر حرجة"};
        ArrayAdapter<String> adapter = new ArrayAdapter<>(this,
                android.R.layout.simple_spinner_item, riskLabels);
        adapter.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);
        risk.setAdapter(adapter);
        risk.setSelection(1); // Safer default: medium risk always routes to human review.
        panel.addView(label("تصنيف المخاطر", 14, true));
        panel.addView(risk);

        TextView result = label("لم يتم إجراء مقارنة بعد.", 14, true);
        result.setPadding(dp(10), dp(12), dp(10), dp(12));
        result.setBackground(surface(0xFFEAF0F6, 0xFFCBD5E1));
        Button evaluate = button("قارن المخرجات عبر SIRO", 0xFF245B83);
        evaluate.setOnClickListener(v -> {
            try {
                String a = answerA.getText().toString().trim();
                String b = answerB.getText().toString().trim();
                double ca = Double.parseDouble(confidenceA.getText().toString().trim()) / 100.0;
                double cb = Double.parseDouble(confidenceB.getText().toString().trim()) / 100.0;
                int ea = Integer.parseInt(evidenceA.getText().toString().trim());
                int eb = Integer.parseInt(evidenceB.getText().toString().trim());
                double outOfDomain = Double.parseDouble(ood.getText().toString().trim()) / 100.0;
                if (ca < 0 || ca > 1 || cb < 0 || cb > 1 || outOfDomain < 0 || outOfDomain > 1
                        || ea < 0 || eb < 0 || a.isEmpty() || b.isEmpty()) {
                    throw new IllegalArgumentException("تحقق من الإجابات والقيم المدخلة.");
                }
                SiroDecisionEngine.Risk selectedRisk;
                switch (risk.getSelectedItemPosition()) {
                    case 1: selectedRisk = SiroDecisionEngine.Risk.MEDIUM; break;
                    case 2: selectedRisk = SiroDecisionEngine.Risk.HIGH; break;
                    case 3: selectedRisk = SiroDecisionEngine.Risk.CRITICAL; break;
                    default: selectedRisk = SiroDecisionEngine.Risk.LOW;
                }
                SiroDecisionEngine.Request request = new SiroDecisionEngine.Request(
                        new SiroDecisionEngine.ExpertResult("A", a, ca, ea, true),
                        new SiroDecisionEngine.ExpertResult("B", b, cb, eb, true),
                        selectedRisk, outOfDomain, false, false);
                SiroDecisionEngine.Decision decision = new SiroDecisionEngine().evaluate(request);
                String status;
                if (decision.outcome == SiroDecisionEngine.Outcome.ACCEPT) status = "قبول ضمن الحدود المحددة";
                else if (decision.outcome == SiroDecisionEngine.Outcome.REVIEW) status = "مراجعة بشرية مطلوبة";
                else status = "امتناع آمن";
                result.setText("النتيجة: " + status + "\\nالسبب: " + decision.reason
                        + "\\nاتفاق الخبيرين: " + (decision.agreement ? "نعم" : "لا")
                        + "\\nأقل ثقة مدخلة: " + Math.round(decision.minimumConfidence * 100) + "%"
                        + "\\n\\nتنبيه: لا يوجد حتى الآن تقرير معايرة مستقل أو نموذج محلي متصل؛ لذلك لا يسمح هذا الإصدار بالاعتماد النهائي.");
            } catch (Exception error) {
                result.setText("تعذر التقييم: أدخل جميع الحقول بأرقام صحيحة، وتأكد أن النسب بين 0 و100.");
            }
        });
        panel.addView(evaluate);
        panel.addView(result);
        page.addView(panel);
    }

    private JSONArray loadNotes() {
        try {
            if (preferences.contains(ENCRYPTED_NOTES_KEY)) {
                return new JSONArray(EncryptedLocalVault.decrypt(
                        preferences.getString(ENCRYPTED_NOTES_KEY, "")));
            }
            String legacy = preferences.getString(NOTES_KEY, null);
            if (legacy == null || legacy.isEmpty()) return new JSONArray();

            // One-time migration: write encrypted data successfully before removing plaintext.
            String encrypted = EncryptedLocalVault.encrypt(legacy);
            boolean saved = preferences.edit()
                    .putString(ENCRYPTED_NOTES_KEY, encrypted)
                    .remove(NOTES_KEY)
                    .commit();
            if (!saved) throw new IllegalStateException("Could not migrate local notes");
            return new JSONArray(legacy);
        } catch (Exception error) {
            // Fail closed: never replace unreadable encrypted data with an empty vault.
            vaultAvailable = false;
            return new JSONArray();
        }
    }

    private boolean persistNotes(JSONArray updated) {
        if (!vaultAvailable) return false;
        try {
            String encrypted = EncryptedLocalVault.encrypt(updated.toString());
            boolean saved = preferences.edit()
                    .putString(ENCRYPTED_NOTES_KEY, encrypted)
                    .remove(NOTES_KEY)
                    .commit();
            if (!saved) return false;
            notes = updated;
            renderNotes();
            return true;
        } catch (Exception error) {
            return false;
        }
    }

    private void saveNote() {
        String value = noteEditor.getText().toString().trim();
        if (value.isEmpty()) {
            Toast.makeText(this, "اكتب ملاحظة أولاً", Toast.LENGTH_SHORT).show();
            return;
        }
        if (value.length() > MAX_NOTE_LENGTH) {
            Toast.makeText(this, "الحد الأقصى 2000 حرف", Toast.LENGTH_SHORT).show();
            return;
        }
        if (notes.length() >= MAX_NOTES) {
            Toast.makeText(this, "وصلت إلى الحد الأقصى: 100 ملاحظة", Toast.LENGTH_LONG).show();
            return;
        }
        JSONObject note = new JSONObject();
        try {
            note.put("text", value);
            note.put("created", System.currentTimeMillis());
            JSONArray updated = new JSONArray(notes.toString());
            updated.put(note);
            if (!persistNotes(updated)) {
                Toast.makeText(this, "تعذر الحفظ الآمن؛ لم يتم تغيير المحفوظات", Toast.LENGTH_LONG).show();
                return;
            }
            noteEditor.setText("");
            Toast.makeText(this, "تم الحفظ مشفراً على هذا الجهاز فقط", Toast.LENGTH_SHORT).show();
        } catch (JSONException error) {
            Toast.makeText(this, "تعذر حفظ الملاحظة", Toast.LENGTH_SHORT).show();
        }
    }

    private void deleteNote(int index) {
        JSONArray updated = new JSONArray();
        for (int i = 0; i < notes.length(); i++) {
            if (i != index) updated.put(notes.optJSONObject(i));
        }
        if (!persistNotes(updated)) {
            Toast.makeText(this, "تعذر تحديث الخزنة الآمنة؛ لم يتم حذف الملاحظة", Toast.LENGTH_LONG).show();
        }
    }

    private void renderNotes() {
        if (notesContainer == null) return;
        notesContainer.removeAllViews();
        if (!vaultAvailable) {
            countLabel.setText("الخزنة الآمنة غير متاحة — لم تُحذف البيانات");
            notesContainer.addView(label(
                    "تعذر فك تشفير المحفوظات. أوقف SAADA التعديل لحماية بياناتك؛ لا تمسح بيانات التطبيق.",
                    14, false));
            return;
        }
        countLabel.setText("المحفوظات: " + notes.length() + " / " + MAX_NOTES);
        String query = searchEditor == null ? "" : searchEditor.getText().toString().trim();
        int shown = 0;
        for (int i = notes.length() - 1; i >= 0; i--) {
            JSONObject note = notes.optJSONObject(i);
            if (note == null) continue;
            String body = note.optString("text", "");
            if (!query.isEmpty() && !body.toLowerCase(Locale.ROOT).contains(query.toLowerCase(Locale.ROOT))) continue;
            final int noteIndex = i;
            LinearLayout item = card();
            item.addView(label(body, 15, false));
            long created = note.optLong("created", 0);
            String date = created > 0
                    ? DateFormat.getDateTimeInstance(DateFormat.SHORT, DateFormat.SHORT).format(new Date(created))
                    : "تاريخ غير معروف";
            TextView meta = label(date, 11, false);
            meta.setTextColor(0xFF64748B);
            item.addView(meta);
            Button remove = button("حذف الملاحظة", 0xFF9B2C2C);
            remove.setOnClickListener(v -> new AlertDialog.Builder(this)
                    .setTitle("حذف الملاحظة؟")
                    .setMessage("سيتم حذفها من مساحة SAADA المحلية على هذا الجهاز.")
                    .setNegativeButton("إلغاء", null)
                    .setPositiveButton("حذف", (dialog, which) -> deleteNote(noteIndex))
                    .show());
            item.addView(remove);
            notesContainer.addView(item);
            shown++;
        }
        if (shown == 0) {
            TextView empty = label(query.isEmpty() ? "لا توجد ملاحظات بعد. ابدأ بإضافة أول معلومة." : "لا توجد نتائج مطابقة.", 14, false);
            empty.setGravity(Gravity.CENTER);
            notesContainer.addView(empty);
        }
    }

    private void confirmClearAll() {
        if (notes.length() == 0) return;
        new AlertDialog.Builder(this)
                .setTitle("مسح كل المحفوظات؟")
                .setMessage("هذا الإجراء يحذف الملاحظات المحلية نهائياً من مساحة التطبيق.")
                .setNegativeButton("إلغاء", null)
                .setPositiveButton("مسح الكل", (dialog, which) -> {
                    if (persistNotes(new JSONArray())) {
                        Toast.makeText(this, "تم مسح المحفوظات المحلية", Toast.LENGTH_SHORT).show();
                    } else {
                        Toast.makeText(this, "تعذر تحديث الخزنة الآمنة؛ لم تتغير المحفوظات", Toast.LENGTH_LONG).show();
                    }
                })
                .show();
    }

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        preferences = getSharedPreferences(PREFS, MODE_PRIVATE);
        notes = loadNotes();

        ScrollView scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        LinearLayout page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setPadding(dp(20), dp(24), dp(20), dp(28));
        page.setLayoutDirection(View.LAYOUT_DIRECTION_RTL);
        page.setBackgroundColor(0xFFFFFFFF);

        page.addView(label("SAADA", 30, true));
        page.addView(label("مساعدك المحلي لتنظيم المعرفة", 19, true));
        TextView subtitle = label("الإصدار 0.6.0 • يعمل دون اتصال بالإنترنت", 13, false);
        subtitle.setTextColor(0xFF526579);
        page.addView(subtitle);

        LinearLayout status = card();
        status.addView(label("حالة التشغيل", 17, true));
        status.addView(label(vaultAvailable
                ? "جاهز محلياً — لا توجد اتصالات خارجية أو إرسال تلقائي للبيانات."
                : "تنبيه أمني: تعذر فتح الخزنة. تم إيقاف الحفظ والحذف لحماية بياناتك.",
                14, false));
        page.addView(status);

        LinearLayout privacy = card();
        privacy.addView(label("الخصوصية", 17, true));
        privacy.addView(label("الملاحظات مشفّرة باستخدام Android Keystore داخل مساحة التطبيق الخاصة. لا نطلب صلاحية الإنترنت، والنسخ الاحتياطي التلقائي معطّل.", 14, false));
        page.addView(privacy);

        LinearLayout knowledge = card();
        knowledge.addView(label("دفتر المعرفة المحلي", 18, true));
        knowledge.addView(label("احفظ أفكارك ومهامك ومعلومات المشروع. الحد الأقصى 100 ملاحظة، وبحد 2000 حرف للملاحظة.", 13, false));

        noteEditor = new EditText(this);
        noteEditor.setHint("اكتب ملاحظة أو مهمة...");
        noteEditor.setTextSize(15);
        noteEditor.setGravity(Gravity.RIGHT | Gravity.TOP);
        noteEditor.setTextDirection(View.TEXT_DIRECTION_RTL);
        noteEditor.setMinLines(3);
        noteEditor.setMaxLines(6);
        noteEditor.setFilters(new InputFilter[] { new InputFilter.LengthFilter(MAX_NOTE_LENGTH) });
        noteEditor.setPadding(dp(12), dp(10), dp(12), dp(10));
        noteEditor.setBackground(surface(0xFFFFFFFF, 0xFFCBD5E1));
        knowledge.addView(noteEditor, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        Button save = button("حفظ على هذا الجهاز", 0xFF245B83);
        LinearLayout.LayoutParams saveParams = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        saveParams.topMargin = dp(8);
        knowledge.addView(save, saveParams);
        save.setOnClickListener(v -> saveNote());
        page.addView(knowledge);

        LinearLayout saved = card();
        TextView heading = label("ملاحظاتي", 18, true);
        saved.addView(heading);
        countLabel = label("", 12, false);
        countLabel.setTextColor(0xFF526579);
        saved.addView(countLabel);

        searchEditor = new EditText(this);
        searchEditor.setSingleLine(true);
        searchEditor.setHint("ابحث في ملاحظاتك...");
        searchEditor.setTextSize(14);
        searchEditor.setGravity(Gravity.RIGHT);
        searchEditor.setTextDirection(View.TEXT_DIRECTION_RTL);
        searchEditor.setPadding(dp(12), dp(8), dp(12), dp(8));
        searchEditor.setBackground(surface(0xFFFFFFFF, 0xFFCBD5E1));
        saved.addView(searchEditor, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        searchEditor.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int start, int count, int after) {}
            @Override public void onTextChanged(CharSequence s, int start, int before, int count) { renderNotes(); }
            @Override public void afterTextChanged(Editable s) {}
        });

        notesContainer = new LinearLayout(this);
        notesContainer.setOrientation(LinearLayout.VERTICAL);
        saved.addView(notesContainer);
        Button clear = button("مسح كل المحفوظات", 0xFF7F1D1D);
        saved.addView(clear);
        clear.setOnClickListener(v -> confirmClearAll());
        page.addView(saved);

        addSiroPanel(page);

        LinearLayout engine = card();
        engine.addView(label("حالة الذكاء المحلي", 17, true));
        engine.addView(label("SIRO يقارن مدخلين يقدمهما المستخدم عبر بوابة قرار حتمية. لا توجد نماذج استدلال محلية مدمجة، ولا معايرة مستقلة موثقة، لذلك يظل القبول النهائي معطلاً وتبقى القرارات للمراجعة أو الامتناع.", 13, false));
        page.addView(engine);

        TextView footer = label("SAADA • خصوصيتك أولاً • لا خدمات مدفوعة مفعّلة", 12, true);
        footer.setGravity(Gravity.CENTER);
        footer.setTextColor(0xFF526579);
        page.addView(footer);

        scroll.addView(page);
        setContentView(scroll);
        renderNotes();
    }
}
