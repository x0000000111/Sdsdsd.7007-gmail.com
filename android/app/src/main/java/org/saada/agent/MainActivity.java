package org.saada.agent;

import android.app.Activity;
import android.os.Bundle;
import android.view.Gravity;
import android.view.ViewGroup;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

public final class MainActivity extends Activity {
    private int dp(float value) {
        return (int) (value * getResources().getDisplayMetrics().density + 0.5f);
    }

    private TextView text(String value, float size, boolean bold) {
        TextView view = new TextView(this);
        view.setText(value);
        view.setTextSize(size);
        view.setTextColor(0xFF172033);
        view.setGravity(Gravity.RIGHT);
        view.setTextDirection(TextView.TEXT_DIRECTION_RTL);
        if (bold) view.setTypeface(null, android.graphics.Typeface.BOLD);
        view.setPadding(dp(4), dp(8), dp(4), dp(8));
        return view;
    }

    private void section(LinearLayout parent, String heading, String detail) {
        LinearLayout card = new LinearLayout(this);
        card.setOrientation(LinearLayout.VERTICAL);
        card.setPadding(dp(16), dp(12), dp(16), dp(12));
        card.setBackgroundColor(0xFFF1F4F8);
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        params.setMargins(0, dp(8), 0, dp(8));
        card.addView(text(heading, 18, true));
        card.addView(text(detail, 14, false));
        parent.addView(card, params);
    }

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        ScrollView scroll = new ScrollView(this);
        LinearLayout page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setPadding(dp(20), dp(28), dp(20), dp(24));
        page.setLayoutDirection(android.view.View.LAYOUT_DIRECTION_RTL);
        page.setBackgroundColor(0xFFFFFFFF);

        page.addView(text("SAADA", 30, true));
        page.addView(text("المساعد الذكي المحلي", 19, true));
        page.addView(text("نسخة أولية — تعمل دون اتصال بالشبكة", 14, false));

        section(page, "حالة التشغيل", "الواجهة المحلية جاهزة. لا توجد اتصالات خارجية مفعّلة.");
        section(page, "الخصوصية والأمان", "لا يطلب التطبيق صلاحية الإنترنت، ولا يرسل بياناتك تلقائياً.");
        section(page, "محرك المعرفة", "مساحة الربط بالمحرك الداخلي قيد التطوير والتحقق.");
        section(page, "سياسة الصلاحيات", "القراءة افتراضية. أي إجراء حساس يحتاج موافقة محددة.");
        section(page, "الخطوة التالية", "ربط واجهة Android بمحرك SAADA بعد اجتياز اختبارات التكامل.");

        scroll.addView(page);
        setContentView(scroll);
    }
}
