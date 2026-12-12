#!/usr/bin/env python3
"""Patch AutoSeatHeat smali: add adjustable ON temperature thresholds.

Existing behaviour: one threshold (offTemp) doubles as start and stop
condition. New behaviour: separate onTemp (heating ON below / ventilation
ON above), falling back to offTemp when the new pref is not set.
Stop condition stays offTemp. UI: second slider in footer() settings,
mirroring the existing threshold slider ($9/$10 -> $31/$32).
"""
import pathlib, sys

ROOT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path("decoded/smali/ru/chanuni/autoseat")

def patch(fname, old, new, count=1):
    p = ROOT / fname
    txt = p.read_text(encoding="utf-8")
    n = txt.count(old)
    assert n == count, f"{fname}: expected {count} occurrence(s), found {n} for:\n{old[:200]}"
    p.write_text(txt.replace(old, new, count), encoding="utf-8")
    print(f"patched {fname}: {old.strip().splitlines()[0][:70]}...")

def method_slice(txt, start_marker):
    s = txt.index(start_marker)
    e = txt.index(".end method", s) + len(".end method")
    return s, e

# ---------------------------------------------------------------- Profile
profile_methods = r'''
.method onTemp()I
    .locals 2

    invoke-virtual {p0}, Lru/chanuni/autoseat/Profile;->seasonMode()I

    move-result v0

    const/4 v1, 0x2

    if-eq v0, v1, :cond_0

    const/4 v0, 0x1

    goto :goto_0

    :cond_0
    const/4 v0, 0x0

    :goto_0
    invoke-virtual {p0, v0}, Lru/chanuni/autoseat/Profile;->onTemp(Z)I

    move-result v0

    return v0
.end method

.method onTemp(Z)I
    .locals 4

    invoke-direct {p0}, Lru/chanuni/autoseat/Profile;->p()Landroid/content/SharedPreferences;

    move-result-object v0

    if-eqz p1, :cond_0

    const-string v1, "on_temp"

    const/16 v3, 0x14

    goto :goto_0

    :cond_0
    const-string v1, "on_temp_summer"

    const/16 v3, 0x19

    :goto_0
    invoke-interface {v0, v1}, Landroid/content/SharedPreferences;->contains(Ljava/lang/String;)Z

    move-result v2

    if-nez v2, :cond_1

    invoke-virtual {p0, p1}, Lru/chanuni/autoseat/Profile;->offTemp(Z)I

    move-result v0

    return v0

    :cond_1
    invoke-interface {v0, v1, v3}, Landroid/content/SharedPreferences;->getInt(Ljava/lang/String;I)I

    move-result v0

    const/4 v1, 0x5

    const/16 v2, 0x23

    invoke-static {v0, v1, v2}, Lru/chanuni/autoseat/Profile;->clamp(III)I

    move-result v0

    return v0
.end method

.method setOnTemp(ZI)V
    .locals 3

    invoke-direct {p0}, Lru/chanuni/autoseat/Profile;->p()Landroid/content/SharedPreferences;

    move-result-object v0

    invoke-interface {v0}, Landroid/content/SharedPreferences;->edit()Landroid/content/SharedPreferences$Editor;

    move-result-object v0

    if-eqz p1, :cond_0

    const-string p1, "on_temp"

    goto :goto_0

    :cond_0
    const-string p1, "on_temp_summer"

    :goto_0
    const/4 v1, 0x5

    const/16 v2, 0x23

    invoke-static {p2, v1, v2}, Lru/chanuni/autoseat/Profile;->clamp(III)I

    move-result p2

    invoke-interface {v0, p1, p2}, Landroid/content/SharedPreferences$Editor;->putInt(Ljava/lang/String;I)Landroid/content/SharedPreferences$Editor;

    move-result-object p1

    invoke-interface {p1}, Landroid/content/SharedPreferences$Editor;->apply()V

    return-void
.end method

'''
patch("Profile.smali", "\n.method setScale(I)V", profile_methods + ".method setScale(I)V")

# describe(): log on-temps after off-temps: "порог=W/S вкл=W/S циклы="
patch("Profile.smali",
r'''    invoke-virtual {p0, v4}, Lru/chanuni/autoseat/Profile;->offTemp(Z)I

    move-result v5

    invoke-virtual {v0, v5}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;

    const-string v5, " \u0446\u0438\u043a\u043b\u044b="''',
r'''    invoke-virtual {p0, v4}, Lru/chanuni/autoseat/Profile;->offTemp(Z)I

    move-result v5

    invoke-virtual {v0, v5}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;

    const-string v5, " \u0432\u043a\u043b="

    invoke-virtual {v0, v5}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    invoke-virtual {p0, v3}, Lru/chanuni/autoseat/Profile;->onTemp(Z)I

    move-result v5

    invoke-virtual {v0, v5}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;

    const/16 v5, 0x2f

    invoke-virtual {v0, v5}, Ljava/lang/StringBuilder;->append(C)Ljava/lang/StringBuilder;

    invoke-virtual {p0, v4}, Lru/chanuni/autoseat/Profile;->onTemp(Z)I

    move-result v5

    invoke-virtual {v0, v5}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;

    const-string v5, " \u0446\u0438\u043a\u043b\u044b="''')

# ------------------------------------------------------- AutoSeatService
# climateStep: need (start) condition uses onTemp (v8, free register), stop uses offTemp (v5)
patch("AutoSeatService.smali",
'''    invoke-virtual {v5}, Lru/chanuni/autoseat/Profile;->offTemp()I

    move-result v5

    .line 634
    invoke-virtual {v0}, Ljava/lang/Float;->floatValue()F

    move-result v6

    int-to-float v7, v5''',
'''    invoke-virtual {v5}, Lru/chanuni/autoseat/Profile;->offTemp()I

    move-result v5

    iget-object v8, p0, Lru/chanuni/autoseat/AutoSeatService;->profile:Lru/chanuni/autoseat/Profile;

    invoke-virtual {v8}, Lru/chanuni/autoseat/Profile;->onTemp()I

    move-result v8

    .line 634
    invoke-virtual {v0}, Ljava/lang/Float;->floatValue()F

    move-result v6

    int-to-float v7, v8''')

# restartCycle: re-evaluate start condition against onTemp
p = ROOT / "AutoSeatService.smali"
txt = p.read_text(encoding="utf-8")
s, e = method_slice(txt, ".method private restartCycle(ZFLjava/lang/String;)V")
seg = txt[s:e]
assert seg.count("offTemp()I") == 1, seg.count("offTemp()I")
seg2 = seg.replace("Lru/chanuni/autoseat/Profile;->offTemp()I", "Lru/chanuni/autoseat/Profile;->onTemp()I")
p.write_text(txt[:s] + seg2 + txt[e:], encoding="utf-8")
print("patched AutoSeatService restartCycle: offTemp -> onTemp")

# ------------------------------------------------------------ MainActivity
patch("MainActivity.smali",
".field private thresholdValue:Landroid/widget/TextView;",
""".field private thresholdValue:Landroid/widget/TextView;

.field private onSlider:Lru/chanuni/autoseat/UiKit$SliderView;

.field private onSliderTemp:I

.field private onThresholdValue:Landroid/widget/TextView;""")

patch("MainActivity.smali",
'''.method static synthetic access$3000(Lru/chanuni/autoseat/MainActivity;)V
    .locals 0

    .line 39
    invoke-direct {p0}, Lru/chanuni/autoseat/MainActivity;->openCredits()V

    return-void
.end method''',
'''.method static synthetic access$3000(Lru/chanuni/autoseat/MainActivity;)V
    .locals 0

    .line 39
    invoke-direct {p0}, Lru/chanuni/autoseat/MainActivity;->openCredits()V

    return-void
.end method

.method static synthetic access$3102(Lru/chanuni/autoseat/MainActivity;I)I
    .locals 0

    .line 39
    iput p1, p0, Lru/chanuni/autoseat/MainActivity;->onSliderTemp:I

    return p1
.end method

.method static synthetic access$3200(Lru/chanuni/autoseat/MainActivity;)Landroid/widget/TextView;
    .locals 0

    .line 39
    iget-object p0, p0, Lru/chanuni/autoseat/MainActivity;->onThresholdValue:Landroid/widget/TextView;

    return-object p0
.end method

.method static synthetic access$3300(Lru/chanuni/autoseat/MainActivity;)V
    .locals 0

    .line 39
    invoke-direct {p0}, Lru/chanuni/autoseat/MainActivity;->saveOnThreshold()V

    return-void
.end method''')

# loadDraft: also load onSliderTemp
patch("MainActivity.smali",
'''    invoke-virtual {v1, v0}, Lru/chanuni/autoseat/Profile;->offTemp(Z)I

    move-result v0

    iput v0, p0, Lru/chanuni/autoseat/MainActivity;->sliderTemp:I

    return-void''',
'''    invoke-virtual {v1, v0}, Lru/chanuni/autoseat/Profile;->offTemp(Z)I

    move-result v0

    iput v0, p0, Lru/chanuni/autoseat/MainActivity;->sliderTemp:I

    iget-object v1, p0, Lru/chanuni/autoseat/MainActivity;->profile:Lru/chanuni/autoseat/Profile;

    iget-boolean v0, p0, Lru/chanuni/autoseat/MainActivity;->draftWinter:Z

    invoke-virtual {v1, v0}, Lru/chanuni/autoseat/Profile;->onTemp(Z)I

    move-result v0

    iput v0, p0, Lru/chanuni/autoseat/MainActivity;->onSliderTemp:I

    return-void''')

# renderDraft (:cond_e): refresh on-slider too
patch("MainActivity.smali",
'''    invoke-virtual {v1, v2}, Landroid/widget/TextView;->setText(Ljava/lang/CharSequence;)V

    .line 718
    invoke-direct {p0}, Lru/chanuni/autoseat/MainActivity;->dirty()Z''',
'''    invoke-virtual {v1, v2}, Landroid/widget/TextView;->setText(Ljava/lang/CharSequence;)V

    iget-object v1, p0, Lru/chanuni/autoseat/MainActivity;->onSlider:Lru/chanuni/autoseat/UiKit$SliderView;

    iget v2, p0, Lru/chanuni/autoseat/MainActivity;->onSliderTemp:I

    invoke-virtual {v1, v2}, Lru/chanuni/autoseat/UiKit$SliderView;->setValue(I)V

    iget-object v1, p0, Lru/chanuni/autoseat/MainActivity;->onThresholdValue:Landroid/widget/TextView;

    new-instance v2, Ljava/lang/StringBuilder;

    invoke-direct {v2}, Ljava/lang/StringBuilder;-><init>()V

    iget v4, p0, Lru/chanuni/autoseat/MainActivity;->onSliderTemp:I

    invoke-virtual {v2, v4}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;

    const-string v4, " \\u00b0C"

    invoke-virtual {v2, v4}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    invoke-virtual {v2}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;

    move-result-object v2

    invoke-virtual {v1, v2}, Landroid/widget/TextView;->setText(Ljava/lang/CharSequence;)V

    .line 718
    invoke-direct {p0}, Lru/chanuni/autoseat/MainActivity;->dirty()Z''')

# footer(): second threshold row+slider after the first min/max row
on_block = r'''
    .line 448
    invoke-direct {v0}, Lru/chanuni/autoseat/MainActivity;->row()Landroid/widget/LinearLayout;

    move-result-object v1

    const/high16 v2, 0x41a80000    # 21.0f

    const v3, -0x2c2114

    const-string v4, "\u041f\u043e\u0440\u043e\u0433 \u0432\u043a\u043b\u044e\u0447\u0435\u043d\u0438\u044f"

    invoke-direct {v0, v4, v2, v3, v8}, Lru/chanuni/autoseat/MainActivity;->tv(Ljava/lang/String;FIZ)Landroid/widget/TextView;

    move-result-object v2

    new-instance v3, Landroid/widget/LinearLayout$LayoutParams;

    const/4 v9, 0x0

    const/4 v10, -0x2

    const/high16 v11, 0x3f800000    # 1.0f

    invoke-direct {v3, v9, v10, v11}, Landroid/widget/LinearLayout$LayoutParams;-><init>(IIF)V

    invoke-virtual {v1, v2, v3}, Landroid/widget/LinearLayout;->addView(Landroid/view/View;Landroid/view/ViewGroup$LayoutParams;)V

    const/high16 v2, 0x41b80000    # 23.0f

    const v3, -0x3a1108

    const-string v4, ""

    invoke-direct {v0, v4, v2, v3, v8}, Lru/chanuni/autoseat/MainActivity;->tv(Ljava/lang/String;FIZ)Landroid/widget/TextView;

    move-result-object v2

    iput-object v2, v0, Lru/chanuni/autoseat/MainActivity;->onThresholdValue:Landroid/widget/TextView;

    invoke-virtual {v1, v2}, Landroid/widget/LinearLayout;->addView(Landroid/view/View;)V

    invoke-virtual {v7, v1}, Landroid/widget/LinearLayout;->addView(Landroid/view/View;)V

    new-instance v1, Lru/chanuni/autoseat/UiKit$SliderView;

    iget v4, v0, Lru/chanuni/autoseat/MainActivity;->onSliderTemp:I

    iget v5, v0, Lru/chanuni/autoseat/MainActivity;->k:F

    const/4 v2, 0x5

    const/16 v3, 0x23

    move-object v15, v1

    move-object v1, v0

    move-object v0, v15

    invoke-direct/range {v0 .. v5}, Lru/chanuni/autoseat/UiKit$SliderView;-><init>(Landroid/content/Context;IIIF)V

    move-object v15, v1

    move-object v1, v0

    move-object v0, v15

    iput-object v1, v0, Lru/chanuni/autoseat/MainActivity;->onSlider:Lru/chanuni/autoseat/UiKit$SliderView;

    new-instance v2, Lru/chanuni/autoseat/MainActivity$31;

    invoke-direct {v2, v0}, Lru/chanuni/autoseat/MainActivity$31;-><init>(Lru/chanuni/autoseat/MainActivity;)V

    iput-object v2, v1, Lru/chanuni/autoseat/UiKit$SliderView;->listener:Lru/chanuni/autoseat/UiKit$SliderView$Listener;

    iget-object v1, v0, Lru/chanuni/autoseat/MainActivity;->onSlider:Lru/chanuni/autoseat/UiKit$SliderView;

    new-instance v2, Lru/chanuni/autoseat/MainActivity$32;

    invoke-direct {v2, v0}, Lru/chanuni/autoseat/MainActivity$32;-><init>(Lru/chanuni/autoseat/MainActivity;)V

    iput-object v2, v1, Lru/chanuni/autoseat/UiKit$SliderView;->onRelease:Ljava/lang/Runnable;

    iget-object v1, v0, Lru/chanuni/autoseat/MainActivity;->onSlider:Lru/chanuni/autoseat/UiKit$SliderView;

    new-instance v2, Landroid/widget/LinearLayout$LayoutParams;

    const/high16 v3, 0x42000000    # 32.0f

    invoke-direct {v0, v3}, Lru/chanuni/autoseat/MainActivity;->d(F)I

    move-result v3

    const/4 v12, -0x1

    invoke-direct {v2, v12, v3}, Landroid/widget/LinearLayout$LayoutParams;-><init>(II)V

    invoke-virtual {v7, v1, v2}, Landroid/widget/LinearLayout;->addView(Landroid/view/View;Landroid/view/ViewGroup$LayoutParams;)V

    invoke-direct {v0}, Lru/chanuni/autoseat/MainActivity;->row()Landroid/widget/LinearLayout;

    move-result-object v1

    const-string v2, "5 \u00b0C"

    const/high16 v3, 0x41880000    # 17.0f

    const v4, -0x493b2b

    invoke-direct {v0, v2, v3, v4, v9}, Lru/chanuni/autoseat/MainActivity;->tv(Ljava/lang/String;FIZ)Landroid/widget/TextView;

    move-result-object v2

    new-instance v5, Landroid/widget/LinearLayout$LayoutParams;

    invoke-direct {v5, v9, v10, v11}, Landroid/widget/LinearLayout$LayoutParams;-><init>(IIF)V

    invoke-virtual {v1, v2, v5}, Landroid/widget/LinearLayout;->addView(Landroid/view/View;Landroid/view/ViewGroup$LayoutParams;)V

    const-string v2, "35 \u00b0C"

    invoke-direct {v0, v2, v3, v4, v9}, Lru/chanuni/autoseat/MainActivity;->tv(Ljava/lang/String;FIZ)Landroid/widget/TextView;

    move-result-object v2

    invoke-virtual {v1, v2}, Landroid/widget/LinearLayout;->addView(Landroid/view/View;)V

    invoke-virtual {v7, v1}, Landroid/widget/LinearLayout;->addView(Landroid/view/View;)V

'''
patch("MainActivity.smali",
'''    .line 468
    invoke-virtual {v7, v1}, Landroid/widget/LinearLayout;->addView(Landroid/view/View;)V

    .line 471''',
'''    .line 468
    invoke-virtual {v7, v1}, Landroid/widget/LinearLayout;->addView(Landroid/view/View;)V
''' + on_block + '''
    .line 471''')

# saveOnThreshold() before saveThreshold()
save_on = r'''.method private saveOnThreshold()V
    .locals 3

    iget v0, p0, Lru/chanuni/autoseat/MainActivity;->onSliderTemp:I

    iget-object v1, p0, Lru/chanuni/autoseat/MainActivity;->profile:Lru/chanuni/autoseat/Profile;

    iget-boolean v2, p0, Lru/chanuni/autoseat/MainActivity;->draftWinter:Z

    invoke-virtual {v1, v2}, Lru/chanuni/autoseat/Profile;->onTemp(Z)I

    move-result v1

    if-ne v0, v1, :cond_0

    return-void

    :cond_0
    iget-object v0, p0, Lru/chanuni/autoseat/MainActivity;->profile:Lru/chanuni/autoseat/Profile;

    iget-boolean v1, p0, Lru/chanuni/autoseat/MainActivity;->draftWinter:Z

    iget v2, p0, Lru/chanuni/autoseat/MainActivity;->onSliderTemp:I

    invoke-virtual {v0, v1, v2}, Lru/chanuni/autoseat/Profile;->setOnTemp(ZI)V

    const-string v0, "on_threshold"

    invoke-direct {p0, v0}, Lru/chanuni/autoseat/MainActivity;->reload(Ljava/lang/String;)V

    new-instance v0, Ljava/lang/StringBuilder;

    const-string v1, "\u041f\u043e\u0440\u043e\u0433 \u0432\u043a\u043b\u044e\u0447\u0435\u043d\u0438\u044f "

    invoke-direct {v0, v1}, Ljava/lang/StringBuilder;-><init>(Ljava/lang/String;)V

    iget-boolean v1, p0, Lru/chanuni/autoseat/MainActivity;->draftWinter:Z

    if-eqz v1, :cond_1

    const-string v1, "\u0437\u0438\u043c\u044b"

    goto :goto_0

    :cond_1
    const-string v1, "\u043b\u0435\u0442\u0430"

    :goto_0
    invoke-virtual {v0, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    const-string v1, " "

    invoke-virtual {v0, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    iget v1, p0, Lru/chanuni/autoseat/MainActivity;->onSliderTemp:I

    invoke-virtual {v0, v1}, Ljava/lang/StringBuilder;->append(I)Ljava/lang/StringBuilder;

    const-string v1, " \u00b0C \u0441\u043e\u0445\u0440\u0430\u043d\u0451\u043d"

    invoke-virtual {v0, v1}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    invoke-virtual {v0}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;

    move-result-object v0

    invoke-direct {p0, v0}, Lru/chanuni/autoseat/MainActivity;->showNote(Ljava/lang/String;)V

    return-void
.end method

'''
patch("MainActivity.smali", ".method private saveThreshold()V", save_on + ".method private saveThreshold()V")

# ------------------------------------------------------------ MainActivity$7
patch("MainActivity$7.smali",
'''    invoke-static {p1, v0}, Lru/chanuni/autoseat/MainActivity;->access$1202(Lru/chanuni/autoseat/MainActivity;I)I

    .line 413''',
'''    invoke-static {p1, v0}, Lru/chanuni/autoseat/MainActivity;->access$1202(Lru/chanuni/autoseat/MainActivity;I)I

    iget-object v0, p0, Lru/chanuni/autoseat/MainActivity$7;->this$0:Lru/chanuni/autoseat/MainActivity;

    invoke-static {v0}, Lru/chanuni/autoseat/MainActivity;->access$800(Lru/chanuni/autoseat/MainActivity;)Lru/chanuni/autoseat/Profile;

    move-result-object v1

    iget-object v0, p0, Lru/chanuni/autoseat/MainActivity$7;->this$0:Lru/chanuni/autoseat/MainActivity;

    invoke-static {v0}, Lru/chanuni/autoseat/MainActivity;->access$1100(Lru/chanuni/autoseat/MainActivity;)Z

    move-result v0

    invoke-virtual {v1, v0}, Lru/chanuni/autoseat/Profile;->onTemp(Z)I

    move-result v0

    iget-object v1, p0, Lru/chanuni/autoseat/MainActivity$7;->this$0:Lru/chanuni/autoseat/MainActivity;

    invoke-static {v1, v0}, Lru/chanuni/autoseat/MainActivity;->access$3102(Lru/chanuni/autoseat/MainActivity;I)I

    .line 413''')

# ------------------------------------------------------- new inner classes
s9 = (ROOT / "MainActivity$9.smali").read_text(encoding="utf-8")
s31 = (s9.replace("MainActivity$9", "MainActivity$31")
         .replace("access$1202", "access$3102")
         .replace("access$1500", "access$3200"))
assert "access$3102" in s31 and "access$3200" in s31 and "MainActivity$9" not in s31
(ROOT / "MainActivity$31.smali").write_text(s31, encoding="utf-8")
print("created MainActivity$31.smali")

s10 = (ROOT / "MainActivity$10.smali").read_text(encoding="utf-8")
s32 = (s10.replace("MainActivity$10", "MainActivity$32")
          .replace("access$1600", "access$3300"))
assert "access$3300" in s32 and "MainActivity$10" not in s32
(ROOT / "MainActivity$32.smali").write_text(s32, encoding="utf-8")
print("created MainActivity$32.smali")

# ------------------------------------------- MainActivity: stopBtn always on
# renderHeader(): the manual stop button ("Выключить обогрев/вентиляцию") was
# disabled when no trip was active (v0==0) or already stopped (v5==1), and
# dimmed to alpha 0.45 without a trip. Force enabled=true and alpha=1.0 so it
# can switch everything off at any time. Label/colour state indication kept.
patch("MainActivity.smali",
'''    .line 652
    iget-object v1, p0, Lru/chanuni/autoseat/MainActivity;->stopBtn:Landroid/widget/TextView;

    if-eqz v0, :cond_8

    if-nez v5, :cond_8

    goto :goto_6

    :cond_8
    move v3, v4

    :goto_6
    invoke-virtual {v1, v3}, Landroid/widget/TextView;->setEnabled(Z)V''',
'''    .line 652
    iget-object v1, p0, Lru/chanuni/autoseat/MainActivity;->stopBtn:Landroid/widget/TextView;

    const/4 v3, 0x1

    invoke-virtual {v1, v3}, Landroid/widget/TextView;->setEnabled(Z)V''')

patch("MainActivity.smali",
'''    .line 653
    iget-object v1, p0, Lru/chanuni/autoseat/MainActivity;->stopBtn:Landroid/widget/TextView;

    if-eqz v0, :cond_9

    const/high16 v0, 0x3f800000    # 1.0f

    goto :goto_7

    :cond_9
    const v0, 0x3ee66666    # 0.45f

    :goto_7
    invoke-virtual {v1, v0}, Landroid/widget/TextView;->setAlpha(F)V''',
'''    .line 653
    iget-object v1, p0, Lru/chanuni/autoseat/MainActivity;->stopBtn:Landroid/widget/TextView;

    const/high16 v0, 0x3f800000    # 1.0f

    invoke-virtual {v1, v0}, Landroid/widget/TextView;->setAlpha(F)V''')
print("patched MainActivity stopBtn: always enabled")

# ------------------------------------- widget + «Разработал КАС» (credits out)
# Home-screen AppWidget (StopWidgetProvider) opening MainActivity, and removal
# of the "Журнал и благодарности" settings section: title becomes
# "Разработал КАС", its buttons are not added to the layout, listeners $26/$27
# become no-ops, CreditsActivity + QR assets are deleted.
DECODED = ROOT.parents[3]

WIDGET_PROVIDER = '''.class public Lru/chanuni/autoseat/StopWidgetProvider;
.super Landroid/appwidget/AppWidgetProvider;
.source "StopWidgetProvider.java"

.method public constructor <init>()V
    .locals 0

    invoke-direct {p0}, Landroid/appwidget/AppWidgetProvider;-><init>()V

    return-void
.end method

.method public onUpdate(Landroid/content/Context;Landroid/appwidget/AppWidgetManager;[I)V
    .locals 7

    const/4 v0, 0x0

    :goto_0
    array-length v1, p3

    if-ge v0, v1, :cond_0

    aget v1, p3, v0

    invoke-virtual {p1}, Landroid/content/Context;->getPackageName()Ljava/lang/String;

    move-result-object v2

    invoke-virtual {p1}, Landroid/content/Context;->getResources()Landroid/content/res/Resources;

    move-result-object v3

    const-string v4, "widget_stop"

    const-string v5, "layout"

    invoke-virtual {v3, v4, v5, v2}, Landroid/content/res/Resources;->getIdentifier(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;)I

    move-result v3

    new-instance v4, Landroid/widget/RemoteViews;

    invoke-direct {v4, v2, v3}, Landroid/widget/RemoteViews;-><init>(Ljava/lang/String;I)V

    invoke-virtual {p1}, Landroid/content/Context;->getResources()Landroid/content/res/Resources;

    move-result-object v3

    const-string v5, "widget_root"

    const-string v6, "id"

    invoke-virtual {v3, v5, v6, v2}, Landroid/content/res/Resources;->getIdentifier(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;)I

    move-result v3

    new-instance v5, Landroid/content/Intent;

    const-class v6, Lru/chanuni/autoseat/MainActivity;

    invoke-direct {v5, p1, v6}, Landroid/content/Intent;-><init>(Landroid/content/Context;Ljava/lang/Class;)V

    const v6, 0x14000000

    invoke-virtual {v5, v6}, Landroid/content/Intent;->addFlags(I)Landroid/content/Intent;

    const v6, 0x8000000

    invoke-static {p1, v1, v5, v6}, Landroid/app/PendingIntent;->getActivity(Landroid/content/Context;ILandroid/content/Intent;I)Landroid/app/PendingIntent;

    move-result-object v5

    invoke-virtual {v4, v3, v5}, Landroid/widget/RemoteViews;->setOnClickPendingIntent(ILandroid/app/PendingIntent;)V

    invoke-virtual {p2, v1, v4}, Landroid/appwidget/AppWidgetManager;->updateAppWidget(ILandroid/widget/RemoteViews;)V

    add-int/lit8 v0, v0, 0x1

    goto :goto_0

    :cond_0
    return-void
.end method
'''

WIDGET_LAYOUT = '''<?xml version="1.0" encoding="utf-8"?>
<LinearLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:id="@+id/widget_root"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:background="@drawable/widget_bg"
    android:gravity="center"
    android:orientation="vertical"
    android:padding="12dp">
    <TextView
        android:layout_width="wrap_content"
        android:layout_height="wrap_content"
        android:text="Автоподогрев сидений"
        android:textColor="#eef3fb"
        android:textSize="17sp"
        android:textStyle="bold" />
    <TextView
        android:layout_width="wrap_content"
        android:layout_height="wrap_content"
        android:text="Нажмите, чтобы открыть"
        android:textColor="#b6c4d5"
        android:textSize="13sp" />
</LinearLayout>
'''

WIDGET_BG = '''<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">
    <solid android:color="#151d29" />
    <corners android:radius="18dp" />
    <stroke android:width="1.5dp" android:color="#354357" />
</shape>
'''

WIDGET_INFO = '''<?xml version="1.0" encoding="utf-8"?>
<appwidget-provider xmlns:android="http://schemas.android.com/apk/res/android"
    android:description="@string/app_name"
    android:initialLayout="@layout/widget_stop"
    android:minHeight="90dp"
    android:minWidth="200dp"
    android:resizeMode="horizontal|vertical"
    android:updatePeriodMillis="0"
    android:widgetCategory="home_screen" />
'''

def patch_path(path, old, new, count=1):
    txt = path.read_text(encoding="utf-8")
    n = txt.count(old)
    assert n == count, f"{path}: expected {count}, found {n} for:\n{old[:200]}"
    path.write_text(txt.replace(old, new, count), encoding="utf-8")
    print(f"patched {path.name}: {old.strip().splitlines()[0][:70]}...")

def noop_onclick(fname):
    p = ROOT / fname
    txt = p.read_text(encoding="utf-8")
    s = txt.index(".method public onClick")
    e = txt.index(".end method", s) + len(".end method")
    new_method = (".method public onClick(Landroid/view/View;)V\n"
                  "    .locals 0\n\n"
                  "    return-void\n"
                  ".end method")
    p.write_text(txt[:s] + new_method + txt[e:], encoding="utf-8")
    print(f"no-op onClick in {fname}")

# settings section title -> signature
patch("MainActivity.smali",
    r'''const-string v2, "\u0416\u0443\u0440\u043d\u0430\u043b \u0438 \u0431\u043b\u0430\u0433\u043e\u0434\u0430\u0440\u043d\u043e\u0441\u0442\u0438"''',
    r'''const-string v2, "\u0420\u0430\u0437\u0440\u0430\u0431\u043e\u0442\u0430\u043b \u041a\u0410\u0421"''')

# hide both buttons of that section (don't addView), listeners -> no-op
patch("MainActivity.smali",
'''    .line 930
    invoke-virtual {v2, v4, v5}, Landroid/widget/LinearLayout;->addView(Landroid/view/View;Landroid/view/ViewGroup$LayoutParams;)V

    .line 937
    new-instance v8, Lru/chanuni/autoseat/MainActivity$27;''',
'''    .line 930
    nop

    .line 937
    new-instance v8, Lru/chanuni/autoseat/MainActivity$27;''')

patch("MainActivity.smali",
'''    .line 937
    invoke-virtual {v2, v4, v5}, Landroid/widget/LinearLayout;->addView(Landroid/view/View;Landroid/view/ViewGroup$LayoutParams;)V

    .line 942''',
'''    .line 937
    nop

    .line 942''')

noop_onclick("MainActivity$26.smali")
noop_onclick("MainActivity$27.smali")

# widget provider + resources
(ROOT / "StopWidgetProvider.smali").write_text(WIDGET_PROVIDER, encoding="utf-8")
(DECODED / "res/layout").mkdir(exist_ok=True)
(DECODED / "res/drawable").mkdir(exist_ok=True)
(DECODED / "res/layout/widget_stop.xml").write_text(WIDGET_LAYOUT, encoding="utf-8")
(DECODED / "res/drawable/widget_bg.xml").write_text(WIDGET_BG, encoding="utf-8")
(DECODED / "res/xml/widget_stop_info.xml").write_text(WIDGET_INFO, encoding="utf-8")
print("created StopWidgetProvider + widget resources")

# manifest: drop CreditsActivity, add widget receiver
patch_path(DECODED / "AndroidManifest.xml",
'''        <activity android:exported="false" android:label="Благодарности" android:name=".CreditsActivity" android:screenOrientation="landscape"/>\n''',
'''''')
patch_path(DECODED / "AndroidManifest.xml",
'''    </application>''',
'''        <receiver android:exported="true" android:label="@string/app_name" android:name=".StopWidgetProvider"><intent-filter><action android:name="android.appwidget.action.APPWIDGET_UPDATE"/></intent-filter><meta-data android:name="android.appwidget.metadata" android:resource="@xml/widget_stop_info"/></receiver>
    </application>''')

# delete CreditsActivity classes + QR assets
for f in sorted(ROOT.glob("CreditsActivity*.smali")):
    f.unlink()
    print("deleted", f.name)
for name in ("qr_tg.png", "qr_max.png"):
    a = DECODED / "assets" / name
    if a.exists():
        a.unlink()
        print("deleted asset", name)
# Make both threshold sliders fit in the fixed bottom footer (the original
# 88dp height clipped the newly added ON slider on the head-unit screen).
patch("MainActivity.smali",
'''    .line 363
    invoke-direct {p0}, Lru/chanuni/autoseat/MainActivity;->footer()Landroid/view/View;

    move-result-object v1

    new-instance v2, Landroid/widget/LinearLayout$LayoutParams;

    const/high16 v3, 0x42b00000    # 88.0f''',
'''    .line 363
    invoke-direct {p0}, Lru/chanuni/autoseat/MainActivity;->footer()Landroid/view/View;

    move-result-object v1

    new-instance v2, Landroid/widget/LinearLayout$LayoutParams;

    const/high16 v3, 0x43180000    # 152.0f''')

# Ask a supporting launcher to pin the AppWidget on the home screen. Existing
# placements are detected to avoid repeated requests. Pinning remains subject
# to explicit launcher/user confirmation (Android platform requirement).
patch("MainActivity.smali",
'''.method protected onCreate(Landroid/os/Bundle;)V
    .locals 2''',
'''.method protected onCreate(Landroid/os/Bundle;)V
    .locals 3''')
patch("MainActivity.smali",
'''    invoke-virtual {p0, p1}, Lru/chanuni/autoseat/MainActivity;->startService(Landroid/content/Intent;)Landroid/content/ComponentName;

    return-void
.end method

.method protected onPause()V''',
'''    invoke-virtual {p0, p1}, Lru/chanuni/autoseat/MainActivity;->startService(Landroid/content/Intent;)Landroid/content/ComponentName;

    invoke-static {p0}, Landroid/appwidget/AppWidgetManager;->getInstance(Landroid/content/Context;)Landroid/appwidget/AppWidgetManager;

    move-result-object v0

    invoke-virtual {v0}, Landroid/appwidget/AppWidgetManager;->isRequestPinAppWidgetSupported()Z

    move-result v1

    if-eqz v1, :pin_widget_done

    new-instance v1, Landroid/content/ComponentName;

    const-class v2, Lru/chanuni/autoseat/StopWidgetProvider;

    invoke-direct {v1, p0, v2}, Landroid/content/ComponentName;-><init>(Landroid/content/Context;Ljava/lang/Class;)V

    invoke-virtual {v0, v1}, Landroid/appwidget/AppWidgetManager;->getAppWidgetIds(Landroid/content/ComponentName;)[I

    move-result-object v2

    array-length v2, v2

    if-nez v2, :pin_widget_done

    const/4 v2, 0x0

    invoke-virtual {v0, v1, v2, v2}, Landroid/appwidget/AppWidgetManager;->requestPinAppWidget(Landroid/content/ComponentName;Landroid/os/Bundle;Landroid/app/PendingIntent;)Z

    :pin_widget_done
    return-void
.end method

.method protected onPause()V''')
print("patched widget pin prompt + expanded footer for both sliders")
# ------------------------------------- tap-to-toggle seat / wheel controls
# CabinView touch hit-tests the five drawn hotspots and forwards their zone
# index to MainActivity; the service drives the existing verified CarClient
# state machine for an immediate manual override (heat in winter, front-seat
# ventilation in summer). Tap again to send OFF. Unsupported summer zones are
# ignored with a log entry.
CABIN_TOUCH = '''.method public onTouchEvent(Landroid/view/MotionEvent;)Z
    .locals 14

    invoke-virtual {p1}, Landroid/view/MotionEvent;->getAction()I

    move-result v0

    if-nez v0, :touch_up

    const/4 v0, 0x1

    return v0

    :touch_up
    const/4 v1, 0x1

    if-ne v0, v1, :touch_no

    iget-object v0, p0, Lru/chanuni/autoseat/UiKit$CabinView;->box:Landroid/graphics/RectF;

    invoke-virtual {v0}, Landroid/graphics/RectF;->width()F

    move-result v6

    invoke-virtual {v0}, Landroid/graphics/RectF;->height()F

    move-result v7

    invoke-static {v6, v7}, Ljava/lang/Math;->min(FF)F

    move-result v8

    const v9, 0x3e23d70a    # 0.16f

    mul-float/2addr v8, v9

    mul-float v8, v8, v8

    invoke-virtual {p1}, Landroid/view/MotionEvent;->getX()F

    move-result v1

    invoke-virtual {p1}, Landroid/view/MotionEvent;->getY()F

    move-result v2

    const/4 v3, 0x0

    const/4 v4, -0x1

    const v5, 0x7f800000    # Float.POSITIVE_INFINITY

    sget-object v9, Lru/chanuni/autoseat/UiKit$CabinView;->POS:[[F

    :hit_loop
    const/4 v10, 0x5

    if-ge v3, v10, :hit_done

    aget-object v10, v9, v3

    const/4 v11, 0x0

    aget v11, v10, v11

    mul-float/2addr v11, v6

    iget v12, v0, Landroid/graphics/RectF;->left:F

    add-float/2addr v11, v12

    const/4 v12, 0x1

    aget v10, v10, v12

    mul-float/2addr v10, v7

    iget v12, v0, Landroid/graphics/RectF;->top:F

    add-float/2addr v10, v12

    sub-float v11, v1, v11

    sub-float v10, v2, v10

    mul-float v12, v11, v11

    mul-float v13, v10, v10

    add-float/2addr v12, v13

    cmpg-float v13, v12, v5

    if-gez v13, :hit_next

    move v5, v12

    move v4, v3

    :hit_next
    add-int/lit8 v3, v3, 0x1

    goto :hit_loop

    :hit_done
    if-ltz v4, :touch_no

    cmpg-float v1, v5, v8

    if-gez v1, :touch_no

    invoke-virtual {p0}, Lru/chanuni/autoseat/UiKit$CabinView;->getContext()Landroid/content/Context;

    move-result-object v0

    instance-of v1, v0, Lru/chanuni/autoseat/MainActivity;

    if-eqz v1, :touch_no

    check-cast v0, Lru/chanuni/autoseat/MainActivity;

    invoke-virtual {v0, v4}, Lru/chanuni/autoseat/MainActivity;->toggleManualZone(I)V

    const/4 v0, 0x1

    return v0

    :touch_no
    const/4 v0, 0x0

    return v0
.end method
'''

patch_path(ROOT / "UiKit$CabinView.smali",
'''.method protected onDraw(Landroid/graphics/Canvas;)V''',
CABIN_TOUCH + '''\n.method protected onDraw(Landroid/graphics/Canvas;)V''')

MAIN_MANUAL = '''.method public toggleManualZone(I)V
    .locals 3

    sget-object v0, Lru/chanuni/autoseat/MainActivity;->IDS:[Ljava/lang/String;

    aget-object v0, v0, p1

    new-instance v1, Landroid/content/Intent;

    const-class v2, Lru/chanuni/autoseat/AutoSeatService;

    invoke-direct {v1, p0, v2}, Landroid/content/Intent;-><init>(Landroid/content/Context;Ljava/lang/Class;)V

    const-string v2, "ru.chanuni.autoseat.MANUAL_ZONE"

    invoke-virtual {v1, v2}, Landroid/content/Intent;->setAction(Ljava/lang/String;)Landroid/content/Intent;

    move-result-object v1

    const-string v2, "zone"

    invoke-virtual {v1, v2, v0}, Landroid/content/Intent;->putExtra(Ljava/lang/String;Ljava/lang/String;)Landroid/content/Intent;

    move-result-object v1

    invoke-virtual {p0, v1}, Lru/chanuni/autoseat/MainActivity;->startService(Landroid/content/Intent;)Landroid/content/ComponentName;

    const-string v0, "\u0420\u0443\u0447\u043d\u043e\u0435 \u043f\u0435\u0440\u0435\u043a\u043b\u044e\u0447\u0435\u043d\u0438\u0435: \u043a\u043e\u043c\u0430\u043d\u0434\u0430 \u043e\u0442\u043f\u0440\u0430\u0432\u043b\u0435\u043d\u0430"

    invoke-direct {p0, v0}, Lru/chanuni/autoseat/MainActivity;->showNote(Ljava/lang/String;)V

    return-void
.end method

'''
patch_path(ROOT / "MainActivity.smali",
'''.method protected onCreate(Landroid/os/Bundle;)V''',
MAIN_MANUAL + '''.method protected onCreate(Landroid/os/Bundle;)V''')

SERVICE_MANUAL = '''.method private toggleManualZone(Ljava/lang/String;)V
    .locals 8

    if-eqz p1, :manual_done

    iget-object v0, p0, Lru/chanuni/autoseat/AutoSeatService;->zones:[Lru/chanuni/autoseat/AutoSeatService$Zone;

    array-length v1, v0

    const/4 v2, 0x0

    :manual_find
    if-ge v2, v1, :manual_done

    aget-object v3, v0, v2

    iget-object v4, v3, Lru/chanuni/autoseat/AutoSeatService$Zone;->id:Ljava/lang/String;

    invoke-virtual {v4, p1}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z

    move-result v4

    if-eqz v4, :manual_next

    iget v4, v3, Lru/chanuni/autoseat/AutoSeatService$Zone;->phase:I

    const/4 v5, 0x1

    if-ne v4, v5, :manual_check_override

    goto :manual_turn_off

    :manual_check_override
    const/4 v5, 0x4

    if-ne v4, v5, :manual_turn_on

    iget v4, v3, Lru/chanuni/autoseat/AutoSeatService$Zone;->level:I

    if-lez v4, :manual_turn_on

    :manual_turn_off
    const/4 v4, 0x0

    iget-boolean v5, v3, Lru/chanuni/autoseat/AutoSeatService$Zone;->vent:Z

    const/4 v6, -0x1

    invoke-direct {p0, v3, v4, v5, v6}, Lru/chanuni/autoseat/AutoSeatService;->toDriver(Lru/chanuni/autoseat/AutoSeatService$Zone;IZI)V

    const-string v5, "tap:off"

    invoke-direct {p0, v3, v4, v5}, Lru/chanuni/autoseat/AutoSeatService;->command(Lru/chanuni/autoseat/AutoSeatService$Zone;ILjava/lang/String;)V

    goto :manual_publish

    :manual_turn_on
    invoke-direct {p0}, Lru/chanuni/autoseat/AutoSeatService;->winter()Z

    move-result v4

    if-eqz v4, :manual_summer

    const/4 v5, 0x0

    goto :manual_level

    :manual_summer
    iget v5, v3, Lru/chanuni/autoseat/AutoSeatService$Zone;->ventArea:I

    if-ltz v5, :manual_unsupported

    const/4 v5, 0x1

    :manual_level
    iget-object v6, p0, Lru/chanuni/autoseat/AutoSeatService;->profile:Lru/chanuni/autoseat/Profile;

    iget-object v7, v3, Lru/chanuni/autoseat/AutoSeatService$Zone;->id:Ljava/lang/String;

    iget v4, v3, Lru/chanuni/autoseat/AutoSeatService$Zone;->maxLevel:I

    invoke-virtual {v6, v7, v5, v4}, Lru/chanuni/autoseat/Profile;->topLevel(Ljava/lang/String;ZI)I

    move-result v6

    if-lez v6, :manual_default_level

    goto :manual_send_on

    :manual_default_level
    iget v6, v3, Lru/chanuni/autoseat/AutoSeatService$Zone;->maxLevel:I

    :manual_send_on
    const/4 v4, 0x0

    const/4 v7, -0x1

    invoke-direct {p0, v3, v6, v5, v7}, Lru/chanuni/autoseat/AutoSeatService;->toDriver(Lru/chanuni/autoseat/AutoSeatService$Zone;IZI)V

    const-string v7, "tap:on"

    invoke-direct {p0, v3, v6, v7}, Lru/chanuni/autoseat/AutoSeatService;->command(Lru/chanuni/autoseat/AutoSeatService$Zone;ILjava/lang/String;)V

    iput-boolean v4, p0, Lru/chanuni/autoseat/AutoSeatService;->stoppedForTrip:Z

    iput-boolean v4, p0, Lru/chanuni/autoseat/AutoSeatService;->thresholdReached:Z

    iput v4, p0, Lru/chanuni/autoseat/AutoSeatService;->reachedCount:I

    goto :manual_publish

    :manual_unsupported
    const-string v4, "\u0412 \u043b\u0435\u0442\u043d\u0435\u043c \u0440\u0435\u0436\u0438\u043c\u0435 \u0443 \u044d\u0442\u043e\u0439 \u0437\u043e\u043d\u044b \u043d\u0435\u0442 \u0432\u0435\u043d\u0442\u0438\u043b\u044f\u0446\u0438\u0438"

    invoke-static {p0, v4}, Lru/chanuni/autoseat/Logger;->log(Landroid/content/Context;Ljava/lang/String;)V

    goto :manual_done

    :manual_next
    add-int/lit8 v2, v2, 0x1

    goto :manual_find

    :manual_publish
    invoke-direct {p0}, Lru/chanuni/autoseat/AutoSeatService;->persist()V

    invoke-direct {p0}, Lru/chanuni/autoseat/AutoSeatService;->publish()V

    return-void

    :manual_done
    return-void
.end method

'''
patch_path(ROOT / "AutoSeatService.smali",
'''.method public onStartCommand(Landroid/content/Intent;II)I''',
SERVICE_MANUAL + '''.method public onStartCommand(Landroid/content/Intent;II)I''')

patch_path(ROOT / "AutoSeatService.smali",
'''    const-string p2, "ru.chanuni.autoseat.RELOAD"

    invoke-virtual {p1}, Landroid/content/Intent;->getAction()Ljava/lang/String;''',
'''    const-string p2, "ru.chanuni.autoseat.MANUAL_ZONE"

    invoke-virtual {p1}, Landroid/content/Intent;->getAction()Ljava/lang/String;

    move-result-object v0

    invoke-virtual {p2, v0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z

    move-result v0

    if-eqz v0, :check_reload_action

    const-string p2, "zone"

    invoke-virtual {p1, p2}, Landroid/content/Intent;->getStringExtra(Ljava/lang/String;)Ljava/lang/String;

    move-result-object p1

    invoke-direct {p0, p1}, Lru/chanuni/autoseat/AutoSeatService;->toggleManualZone(Ljava/lang/String;)V

    goto :cond_1

    :check_reload_action
    const-string p2, "ru.chanuni.autoseat.RELOAD"

    invoke-virtual {p1}, Landroid/content/Intent;->getAction()Ljava/lang/String;''')
print("added tap-to-toggle manual zone control")
print("patched widget + credits removal")

print("\nALL PATCHES APPLIED")
