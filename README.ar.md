# mcp-zatca-sa 🇸🇦

[English](README.md) | [العربية](README.ar.md)

<!-- mcp-name: io.github.cmendezs/mcp-zatca-sa -->

[![PyPI version](https://badge.fury.io/py/mcp-zatca-sa.svg)](https://badge.fury.io/py/mcp-zatca-sa)
[![Python](https://img.shields.io/pypi/pyversions/mcp-zatca-sa.svg)](https://pypi.org/project/mcp-zatca-sa/)
[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](https://opensource.org/licenses/Apache-2.0)

## المقدمة

خادم MCP بلغة Python للفوترة الإلكترونية في المملكة العربية السعودية (**فاتورة، هيئة الزكاة
والضريبة والجمارك ZATCA**، بصيغة UBL 2.1 وهي ملف تعريف سعودي للمعيار EN 16931)، ومبني على
[**mcp-einvoicing-core**](https://github.com/cmendezs/mcp-einvoicing-core)، المكتبة الأساسية
المشتركة.

**نطاق الإصدارات 0.1.x:** ينشئ الفواتير ويتحقق منها ويحسب تجزئتها ويختمها ويولّد رمز
الاستجابة السريعة دون اتصال. لا يقوم بالتسجيل أو الاعتماد أو الإبلاغ لدى الهيئة. الختم
تجريبي: لم يُتحقق منه عبر فحوصات الامتثال الخاصة بالهيئة.

## التثبيت

### المتطلبات

- Python ≥ 3.11
- [`mcp-einvoicing-core`](https://github.com/cmendezs/mcp-einvoicing-core) (يُثبَّت تلقائيًا
  بوصفه تبعية)

### باستخدام `uvx` (موصى به)

```bash
uvx mcp-zatca-sa
```

### باستخدام `uv`

```bash
uv add mcp-zatca-sa
```

### من المصدر

```bash
git clone https://github.com/cmendezs/mcp-zatca-sa.git
cd mcp-zatca-sa
uv sync --all-extras
```

## الإعدادات

كل المتغيرات اختيارية. راجع `.env.example`.

| المتغير | يستخدمه | المعنى |
|---|---|---|
| `ZATCA_SDK_PATH` | التحقق | مجلد نسختك من حزمة SDK الخاصة بالهيئة، لمرحلتي مخطط UBL وSchematron الرسمي |
| `ZATCA_PRIVATE_KEY_PATH` | `sa__stamp_invoice` | ملف PEM للمفتاح الخاص secp256k1 |
| `ZATCA_CERTIFICATE_PATH` | `sa__stamp_invoice` | ملف PEM للشهادة (CSID) |
| `ZATCA_PRIVATE_KEY_PASSWORD` | `sa__stamp_invoice` | كلمة مرور المفتاح إن كان مشفرًا |

لا تُوزَّع حزمة SDK الخاصة بالهيئة مع هذه الحزمة. بدونها تُعرض المراحل التي تحتاجها بالحالة
`unavailable` ولا تُعدّ أي فاتورة صالحة: أفضل حالة ممكنة هي `not_verified`.

استخدم الإصدار 3.4.9 من SDK. إذا كان Schematron الخاص بالهيئة يفتقد أيًّا من معرّفات قواعد هذا
الإصدار فإنه يُعرض بالحالة `stale`: تُذكر ملاحظاته لكنها لا تُفشل الفاتورة، وتكون النتيجة `not_verified`.

## التكامل مع Claude Desktop

أضف إلى `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "zatca-sa": {
      "command": "uvx",
      "args": [
        "mcp-zatca-sa"
      ]
    }
  }
}
```

## التكامل مع Cursor

أضف الكتلة نفسها إلى أحد الملفين ثم أعد تحميل Cursor:

- عام: `~/.cursor/mcp.json`
- المشروع: `.cursor/mcp.json`

```json
{
  "mcpServers": {
    "zatca-sa": {
      "command": "uvx",
      "args": [
        "mcp-zatca-sa"
      ]
    }
  }
}
```

## التكامل مع Kiro

أضف إلى أحد الملفين. يعيد Kiro تحميل إعدادات MCP عند الحفظ.

- عام: `~/.kiro/settings/mcp.json`
- مساحة العمل: `.kiro/settings/mcp.json`

```json
{
  "mcpServers": {
    "zatca-sa": {
      "command": "uvx",
      "args": [
        "mcp-zatca-sa"
      ],
      "disabled": false,
      "autoApprove": []
    }
  }
}
```

تنبيه أمني: متغيرات المفاتيح تحمل مسارات ملفات. احفظ ملفات PEM خارج أي مستودع، وبصلاحية
قراءة لمستخدمك فقط.

## الأدوات المتاحة

| الأداة | وظيفتها |
|---|---|
| `sa__build_invoice` | ملف XML غير موقَّع بصيغة UBL 2.1 لفاتورة ضريبية أو مبسطة أو إشعار دائن أو مدين |
| `sa__validate_invoice` | تقرير تحقق على مراحل |
| `sa__parse_invoice` | قراءة XML وإرجاع الحقول |
| `sa__compute_invoice_hash` | تجزئة الفاتورة، وهي تجزئة الفاتورة السابقة للمستند التالي |
| `sa__verify_invoice_chain` | التحقق من سلسلة التجزئة وعداد الفواتير |
| `sa__generate_qr` | محتوى رمز الاستجابة السريعة وصورة PNG |
| `sa__decode_qr` | تحويل محتوى الرمز إلى وسومه |
| `sa__stamp_invoice` | الختم التشفيري ورمز الاستجابة السريعة (تجريبي) |
| `sa__get_scope` | ما يغطيه الخادم وما لا يغطيه |

المعاملات مذكورة في [`docs/TOOLS.md`](docs/TOOLS.md).

### سير العمل المعتاد

1. `sa__build_invoice` بحقول فاتورتك. نسب ضريبة القيمة المضافة من إدخالك. للمستند الأول في
   السلسلة خذ `initial_previous_invoice_hash` من `sa__get_scope`.
2. الفاتورة المبسطة: `sa__stamp_invoice` ثم أبلغ الهيئة بأدواتك. الفاتورة الضريبية: أرسلها
   للاعتماد، والهيئة تضع الختم ورمز الاستجابة السريعة.
3. احتفظ بقيمة `invoice_hash` لتكون تجزئة الفاتورة السابقة للمستند التالي.

### عدّاد الفواتير وسلسلة التجزئة

نظامك هو المسؤول عن العدّاد والسلسلة، ولا يحفظ هذا الخادم أيًّا منهما.

- لا تُعِد استخدام قيمة `invoice_counter_value` ولا تُصفّر العدّاد. يزيد العدّاد مع كل مستند:
  الفواتير والإشعارات الدائنة والمدينة، الضريبية والمبسطة.
- أدرج المستندات المرفوضة في السلسلة أيضًا. المستند الذي ترفضه الهيئة يحتفظ بقيمة عدّاده، ويأخذ
  المستند التالي قيمة جديدة وتجزئة المستند المرفوض.

### فحص المدخلات

يرفض `sa__build_invoice` المدخلات مع ذكر اسم الحقل في الحالتين التاليتين:

- اسم حقل غير معروف، مثل `line_charges` (رسوم السطر تُمرَّر في `line_allowances` مع
  `is_charge` بقيمة `true`)؛
- مبلغ أو نسبة ضريبة بأكثر من منزلتين عشريتين. سعر الوحدة والكمية قد يحملان منازل أكثر؛
- إجماليات تقدّمها ولا تتطابق (`BR-CO-10` إلى `BR-CO-17` وإجماليات الفئات و`BR-KSA-80`).
  اتركها لتُحسب تلقائيًا؛
- قيمة لا يمكن كتابتها في XML: ‏`payment_means.creditor_id`، أو
  `vat_accounting_currency_code` غير `SAR`، أو إجمالي ضريبة ثانٍ يختلف عن المكتوب، أو مخطط معرّف
  دون المعرّف، أو تاريخ فاتورة سابقة دون مرجعها، أو نسبة ضريبة على خصم أو رسم من الفئة `O`، أو
  إعفاء غير مستخدم، أو وقت إصدار بأجزاء من الثانية أو بمنطقة زمنية غير UTC.

لكل من البائع والمشتري معرّف آخر واحد: `other_id` أو عنصر واحد من `identifiers`. ويُرفض المعرّف
الثاني (`BR-KSA-08` للبائع).

تُكتب جميع الحقول المقبولة الأخرى في XML. بعضها غير مدرج في قاموس بيانات الهيئة، مثل تاريخ
الاستحقاق ومرجع المشتري وبيانات الاتصال ووصف الصنف، فتُكتب عناصر UBL 2.1 إضافية يجيزها معيار XML.

### مراحل التحقق

| المرحلة | المصدر | مانعة | تحتاج SDK |
|---|---|---|---|
| `xsd` | مخطط UBL 2.1 | نعم | نعم |
| `en16931` | Schematron للمعيار EN 16931 من الهيئة | نعم | نعم |
| `en16931_rules` | قواعد الحقول الإلزامية والإجماليات وفئات الضريبة المكتوبة في هذه الحزمة | نعم | لا |
| `ksa_rules` | قواعد الأعمال السعودية المكتوبة في هذه الحزمة | نعم | لا |
| `zatca_schematron` | Schematron السعودي من الهيئة | نعم | نعم |
| `integrity` | التجزئة والختم ورمز الاستجابة السريعة وتجزئة الفاتورة السابقة | نعم | لا |

المرحلة المانعة تجعل الفاتورة `invalid` عند وجود ملاحظة بدرجة `error`. التحذيرات تُذكر ولا تمنع.

يحمل التقرير حالة واحدة `status`:

| `status` | المعنى | `valid` |
|---|---|---|
| `valid` | لا خطأ، ونُفِّذت المراحل `xsd` و`en16931` و`zatca_schematron` ونجحت | `true` |
| `invalid` | فشلت إحدى المراحل | `false` |
| `not_verified` | لم يُعثر على خطأ، لكن إحدى تلك المراحل الثلاث لم تُنفَّذ | `false` |

تغطي `en16931_rules` و`ksa_rules` جزءًا من قواعد الهيئة. أما البقية، ومعظمها حدود أطوال الحقول
والمنازل العشرية وقوائم الرموز، فلا تُنفَّذ إلا في `en16931` و`zatca_schematron`.

يجب أن يحمل رمز الاستجابة السريعة اسم البائع ورقمه الضريبي والوقت والإجمالي والضريبة للفاتورة
نفسها (الوسوم من 1 إلى 5). الوسم 4 هو المبلغ المستحق، كما تتحقق منه حزمة SDK الخاصة بالهيئة.

## البنية

`ZatcaInvoice` صنف مشتق من `EN16931Invoice` في `mcp_einvoicing_core.en16931`، لأن معيار
تنفيذ XML الصادر عن الهيئة مبني على EN 16931. اجتياز EN 16931 وحده لا يعني المطابقة
للمتطلبات السعودية.

## الحياد تجاه المورّدين

ينفّذ هذا الخادم المعيار بنفسه: تُنشأ المستندات ويُتحقق منها محليًا، وتبقى مفاتيح التوقيع في
بنيتك التحتية. ليس عميلًا لمنصة فوترة تجارية. في نموذج الهيئة تتبادل المستندات مع منصة
الجهة نفسها، وهذه الحزمة لا تقوم بذلك بعد.

## المعايير المدعومة

- معيار تنفيذ XML للفاتورة الإلكترونية 1.2 (2023-05-19)
- معايير تنفيذ الخصائص الأمنية 1.2 (2023-05-19)
- معرفات القواعد ودرجاتها وفق حزمة SDK الإصدار 3.4.9

المصادر والأسئلة المفتوحة مذكورة في [`specs/README.md`](specs/README.md).

## الاختبارات

```bash
uv run pytest
```

## المساهمة

راجع [CONTRIBUTING.md](CONTRIBUTING.md).

## Other e-invoicing MCP servers

| Country | Server |
|---------|--------|
| 🌍 Global | [mcp-einvoicing-core](https://github.com/cmendezs/mcp-einvoicing-core) |
| 🇧🇪 Belgium | [mcp-einvoicing-be](https://github.com/cmendezs/mcp-einvoicing-be) |
| 🇧🇷 Brazil | [mcp-nfe-br](https://github.com/cmendezs/mcp-nfe-br) |
| 🇭🇷 Croatia | [mcp-eracun-hr](https://github.com/cmendezs/mcp-eracun-hr) |
| 🇫🇷 France | [mcp-facture-electronique-fr](https://github.com/cmendezs/mcp-facture-electronique-fr) |
| 🇩🇪 Germany | [mcp-einvoicing-de](https://github.com/cmendezs/mcp-einvoicing-de) |
| 🇬🇷 Greece | [mcp-mydata-gr](https://github.com/cmendezs/mcp-mydata-gr) |
| 🇮🇳 India | [mcp-einvoicing-in](https://github.com/cmendezs/mcp-einvoicing-in) |
| 🇮🇹 Italy | [mcp-fattura-elettronica-it](https://github.com/cmendezs/mcp-fattura-elettronica-it) |
| 🇲🇽 Mexico | [mcp-cfdi-mx](https://github.com/cmendezs/mcp-cfdi-mx) |
| 🇴🇲 Oman | [mcp-fawtara-om](https://github.com/cmendezs/mcp-fawtara-om) |
| 🇵🇱 Poland | [mcp-ksef-pl](https://github.com/cmendezs/mcp-ksef-pl) |
| 🇷🇴 Romania | [mcp-efactura-ro](https://github.com/cmendezs/mcp-efactura-ro) |
| 🇸🇦 Saudi Arabia | [mcp-zatca-sa](https://github.com/cmendezs/mcp-zatca-sa) |
| 🇸🇬 Singapore | [mcp-invoicenow-sg](https://github.com/cmendezs/mcp-invoicenow-sg) |
| 🇸🇰 Slovakia | [mcp-elektronicka-faktura-sk](https://github.com/cmendezs/mcp-elektronicka-faktura-sk) |
| 🇪🇸 Spain | [mcp-facturacion-electronica-es](https://github.com/cmendezs/mcp-facturacion-electronica-es) |
| 🇦🇪 United Arab Emirates | [mcp-einvoicing-ae](https://github.com/cmendezs/mcp-einvoicing-ae) |

## الترخيص

هذا المشروع مرخص بموجب **Apache 2.0**: التفاصيل في [LICENSE](LICENSE).
سجل الإصدارات الكامل في [CHANGELOG.md](CHANGELOG.md).
