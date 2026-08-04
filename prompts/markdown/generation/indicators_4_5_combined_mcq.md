# Indicators 4 + 5 · Combined 5-field MCQ generation prompt


---

```text
【病例】
{case_text}

【证型】
A. {syn_opt_A}
B. {syn_opt_B}
C. {syn_opt_C}
D. {syn_opt_D}
E. {syn_opt_E}

【病因】
A. {cause_opt_A}
B. {cause_opt_B}
C. {cause_opt_C}
D. {cause_opt_D}
E. {cause_opt_E}

【病机】
A. {mech_opt_A}
B. {mech_opt_B}
C. {mech_opt_C}
D. {mech_opt_D}
E. {mech_opt_E}

【病性】
A. {nature_opt_A}
B. {nature_opt_B}
C. {nature_opt_C}
D. {nature_opt_D}
E. {nature_opt_E}

【病位】
A. {location_opt_A}
B. {location_opt_B}
C. {location_opt_C}
D. {location_opt_D}
E. {location_opt_E}

【输出格式】
{
  "证型": "X",
  "病因": "X",
  "病机": "X",
  "病性": "X",
  "病位": "X"
}
```
