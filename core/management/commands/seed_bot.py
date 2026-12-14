from django.core.management.base import BaseCommand

from core.models import BotAnswer

ANSWERS = [
    (
        "Greeting",
        "hello, السلام, سلام, سلام علبكم, سلام عليكم, السلام عليكم, اهلا, مرحبا, هلا, شلونك, كيف الحال, شخبارك, الله يسلمك",
        "all",
        "وعليكم السلام والرحمة، يا هلا والله! بخير الله يسلمك، حاضرين نساعدك في الأدوية، الجرعات، والمواعيد (appointments).",
    ),
    (
        "Bot identity",
        "whats your name, what is your name, who are you, شسمك, اسمك, منو انت, من انت",
        "all",
        "و اذا عندك ملاحظات  ,أنا دكتورك الشخصي، أساعدك في متابعة أدويتك، جرعات اليوم، ومواعيدك, .",
    ),
    (
        "Sign up",
        "sign up, signup, register, create account, تسجيل, حساب جديد",
        "guest",
        "اضغط على Sign up واختر اسم مستخدم وكلمة مرور وتاريخ الميلاد، وعقبها تقدر تضيف أدويتك.",
    ),
    (
        "Login",
        "log in, login, sign in, دخول, تسجيل دخول",
        "guest",
        "ادخل على Login من القائمة العلوية بحسابك وكلمة المرور.",
    ),
    (
        "Add medicine",
        "add medicine, new medicine, add a medicine, اضيف دوا, ابي اضيف دوا, ادويه, أدوية, اضافة دواء",
        "all",
        "افتح قائمة الأدوية واضغط Add، وعبي اسم الدوا والجرعة والكمية وكم مرة في اليوم وراح ينبني الجدول تلقائياً.",
    ),
    (
        "Today doses",
        "today, doses today, next dose, اليوم, شنسوي اليوم, جرعة, جرعات, كم الجرعة",
        "all",
        "جيك صفحة Today تشوف جرعاتك لليوم، وإذا خذيت جرعة اضغط Taken؛ وتأكد دايماً من الجرعة حسب وصفة الدكتور أو النشرة.",
    ),
    (
        "Taken dose",
        "taken, mark as taken, took my, خذيت, اخذت, تم الاخذ",
        "all",
        "كفو عليك، عساه بالعافية! في صفحة Today اضغط Taken يم الجرعة عشان تنحفظ في السجل وتنحسب الكمية صح.",
    ),
    (
        "History",
        "history, past doses, سجل, فاتت",
        "all",
        "صفحة History تعرض جرعاتك السابقة وهل خذيتها في وقتها أو فاتتك.",
    ),
    (
        "Running out",
        "running out, days left, quantity, refill, باقي, تخلص",
        "all",
        "كل دوا يبين جم يوم باقي فيه على حسب الكمية وعدد الجرعات اليومية؛ حدّث الكمية إذا جددت الدوا.",
    ),
    (
        "Appointments",
        "appointment, appointments, visit, موعد, مواعيد, متى موعدي, اضيف موعد, اعدل موعد, الغي موعد",
        "all",
        "افتح المواعيد (Appointments) واضغط Add وحدد الدكتور والتاريخ والوقت والمكان، وأقرب موعد يبين لك في الصفحة الرئيسية.",
    ),
    (
        "Doctors",
        "doctor, doctors, دكتور, دكاترة, طبيب",
        "all",
        "من قسم Doctors تقدر تضيف الدكتور وتخصصه ومعلومات التواصل، وبعدين تختاره وقت حجز الموعد.",
    ),
    (
        "Edit or delete",
        "edit, delete, remove, change, تعديل, حذف, ابي اعدل الوقت, ابي احذف دوا",
        "all",
        "افتح العنصر من قائمته واستخدم Edit أو Delete لتعديل الوقت أو حذفه إذا وقف لك الدكتور الدوا.",
    ),
    (
        "Missed dose",
        "forgot, missed a dose, نسيت, نسيت اخذ الدوا, اخذ جرعتين",
        "all",
        "لا تحاتي طال عمرك، شقالك الدكتور؟ راجع نشرة الدوا أو اسأل الدكتور أو الصيدلي في زيارتك الجاية، ولا تدبل الجرعة من نفسك بدون استشارة.",
    ),
    (
        "Food timing",
        "قبل الاكل, بعد الاكل, معدة, فاضية, خالية",
        "all",
        "يعتمد على نوع الدوا؛ بعض الأدوية تنأخذ قبل الأكل على معدة خالية وبعضها عقب الأكل، تأكد من النشرة أو الصيدلي.",
    ),
    (
        "Medical advice",
        "side effect, symptoms, dangerous, overdose, اعراض جانبية, جرعة زائدة, دوخة, لوعة",
        "all",
        "إذا حسيت بأعراض جانبية أو دوخة أو لوعة، اسأل الدكتور أو الصيدلي بأسرع وقت؛ وفي الحالات الطارئة اتصل بالطوارئ فوراً.",
    ),
    (
        "Thanks",
        "thanks, thank you, شكرا, مشكور, يعطيك العافية",
        "all",
        "العفو ولو، حاضرين للطيبين وماتشوف شر!",
    ),
]


class Command(BaseCommand):
    help = "تعبئة وتحديث ردود الشات بوت باللهجة البحرينية لتطبيق MED-Reminder"

    def handle(self, *args, **options):
        created_count = 0
        updated_count = 0

        for topic, keywords, audience, content in ANSWERS:
            object, created = BotAnswer.objects.get_or_create(
                topic=topic,
                owner=None,
                defaults={
                    "keywords": keywords,
                    "audience": audience,
                    "content": content,
                    "approved": True,
                },
            )
            if created:
                created_count += 1
            else:
                object.keywords = keywords
                object.audience = audience
                object.content = content
                object.approved = True
                object.save(update_fields=["keywords", "audience", "content", "approved"])
                updated_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"تمت العملية بنجاح: {created_count} جديد و {updated_count} محدّث."
            )
        )