package org.saada.agent;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.SharedPreferences;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.text.Editable;
import android.text.TextWatcher;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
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
    private static final int MAX_NOTES = 100;
    private static final int MAX_NOTE_LENGTH = 2000;

    private SharedPreferences preferences;
    private EditText noteEditor;
    private EditText searchEditor;
    private LinearLayout notesContainer;
    private TextView countLabel;
    private JSONArray notes;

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

    private JSONArray loadNotes() {
        try {
            return new JSONArray(preferences.getString(NOTES_KEY, "[]"));
        } catch (JSONException error) {
            return new JSONArray();
        }
    }

    private void persistNotes() {
        preferences.edit().putString(NOTES_KEY, notes.toString()).apply();
        renderNotes();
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
            notes.put(note);
            persistNotes();
            noteEditor.setText("");
            Toast.makeText(this, "تم الحفظ على هذا الجهاز فقط", Toast.LENGTH_SHORT).show();
        } catch (JSONException error) {
            Toast.makeText(this, "تعذر حفظ الملاحظة", Toast.LENGTH_SHORT).show();
        }
    }

    private void deleteNote(int index) {
        JSONArray updated = new JSONArray();
        for (int i = 0; i < notes.length(); i++) {
            if (i != index) updated.put(notes.optJSONObject(i));
        }
        notes = updated;
        persistNotes();
    }

    private void renderNotes() {
        if (notesContainer == null) return;
        notesContainer.removeAllViews();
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
                    notes = new JSONArray();
                    persistNotes();
                    Toast.makeText(this, "تم مسح المحفوظات المحلية", Toast.LENGTH_SHORT).show();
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
        TextView subtitle = label("الإصدار 0.2.0 • يعمل دون اتصال بالإنترنت", 13, false);
        subtitle.setTextColor(0xFF526579);
        page.addView(subtitle);

        LinearLayout status = card();
        status.addView(label("حالة التشغيل", 17, true));
        status.addView(label("جاهز محلياً — لا توجد اتصالات خارجية أو إرسال تلقائي للبيانات.", 14, false));
        page.addView(status);

        LinearLayout privacy = card();
        privacy.addView(label("الخصوصية", 17, true));
        privacy.addView(label("الملاحظات تُحفظ داخل مساحة التطبيق الخاصة على هذا الهاتف. لا نطلب صلاحية الإنترنت، والنسخ الاحتياطي التلقائي معطّل.", 14, false));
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

        LinearLayout engine = card();
        engine.addView(label("المحرك الذكي", 17, true));
        engine.addView(label("واجهة إدارة المعرفة المحلية أصبحت عملية. ربط محركي الاستدلال A وB وتشغيل النماذج محلياً ما زال عملاً منفصلاً ولم يُفعّل في هذا الإصدار.", 13, false));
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
