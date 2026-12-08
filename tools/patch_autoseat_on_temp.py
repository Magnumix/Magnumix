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

print("\nALL PATCHES APPLIED")
