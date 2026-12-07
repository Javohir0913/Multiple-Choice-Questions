import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiClient, apiErrorMessage } from "../../api/client";

const CARDS = [
  { to: "/admin/faculties", title: "Fakultet / Guruh", desc: "Fakultet va guruhlarni boshqarish" },
  { to: "/admin/categories", title: "Bo'limlar", desc: "Bo'lim, sub-bo'lim va savollarni boshqarish" },
  { to: "/admin/users", title: "Foydalanuvchilar", desc: "Ro'yxatdan o'tganlar va ularning natijalari" },
  { to: "/admin/analytics", title: "Analitika", desc: "Statistika va grafiklar" },
];

const CARD_CLASS =
  "rounded-[20px] bg-white/80 dark:bg-navy-800/70 backdrop-blur-xl shadow-apple dark:shadow-none ring-1 ring-black/[0.04] dark:ring-white/[0.08] p-5";

export default function AdminDashboard() {
  const [registrationOpen, setRegistrationOpen] = useState<boolean | null>(null);
  const [toggling, setToggling] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiClient
      .get("/admin/settings/registration")
      .then((res) => setRegistrationOpen(res.data.registration_open))
      .catch((err) => setError(apiErrorMessage(err)));
  }, []);

  async function toggleRegistration() {
    if (registrationOpen === null) return;
    const next = !registrationOpen;
    const question = next
      ? "Ro'yxatdan o'tishni ochasizmi?"
      : "Ro'yxatdan o'tishni yopasizmi? Yangi foydalanuvchilar ro'yxatdan o'ta olmaydi.";
    if (!window.confirm(question)) return;
    setToggling(true);
    setError(null);
    try {
      const res = await apiClient.put("/admin/settings/registration", { registration_open: next });
      setRegistrationOpen(res.data.registration_open);
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setToggling(false);
    }
  }

  async function downloadExcel() {
    setExporting(true);
    setError(null);
    try {
      const res = await apiClient.get("/admin/export/results.xlsx", { responseType: "blob" });
      const disposition: string = res.headers["content-disposition"] || "";
      const match = disposition.match(/filename="?([^"]+)"?/);
      const url = URL.createObjectURL(res.data);
      const a = document.createElement("a");
      a.href = url;
      a.download = match ? match[1] : "natijalar.xlsx";
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(apiErrorMessage(err, "Excel faylni yuklab bo'lmadi"));
    } finally {
      setExporting(false);
    }
  }

  return (
    <div>
      <h1 className="text-2xl font-semibold mb-6">Boshqaruv paneli</h1>

      <div className="grid sm:grid-cols-2 gap-4 mb-6">
        <div className={CARD_CLASS}>
          <h2 className="font-medium">Ro'yxatdan o'tish</h2>
          <p className="text-sm text-gray-500 mt-1">
            Holat:{" "}
            {registrationOpen === null ? (
              "yuklanmoqda..."
            ) : registrationOpen ? (
              <span className="text-green-600 dark:text-green-400 font-medium">Ochiq</span>
            ) : (
              <span className="text-red-500 font-medium">Yopiq</span>
            )}
          </p>
          <button
            onClick={toggleRegistration}
            disabled={registrationOpen === null || toggling}
            className={`mt-4 rounded-full px-5 py-2 text-sm font-medium text-white transition-colors disabled:opacity-60 ${
              registrationOpen ? "bg-red-500 hover:bg-red-600" : "bg-green-600 hover:bg-green-700"
            }`}
          >
            {toggling
              ? "Saqlanmoqda..."
              : registrationOpen
              ? "Ro'yxatdan o'tishni to'xtatish"
              : "Ro'yxatdan o'tishni ishga tushirish"}
          </button>
        </div>

        <div className={CARD_CLASS}>
          <h2 className="font-medium">Natijalarni yuklab olish</h2>
          <p className="text-sm text-gray-500 mt-1">
            Ro'yxatdan o'tgan barcha foydalanuvchilar va ularning test natijalari (Excel)
          </p>
          <button
            onClick={downloadExcel}
            disabled={exporting}
            className="mt-4 rounded-full bg-primary-600 hover:bg-primary-700 px-5 py-2 text-sm font-medium text-white transition-colors disabled:opacity-60"
          >
            {exporting ? "Tayyorlanmoqda..." : "Excel yuklab olish"}
          </button>
        </div>
      </div>

      {error && <p className="text-sm text-red-500 mb-4">{error}</p>}

      <div className="grid sm:grid-cols-2 gap-4">
        {CARDS.map((c) => (
          <Link
            key={c.to}
            to={c.to}
            className={`${CARD_CLASS} hover:ring-primary-400/60 hover:shadow-apple-lg transition-colors`}
          >
            <h2 className="font-medium">{c.title}</h2>
            <p className="text-sm text-gray-500 mt-1">{c.desc}</p>
          </Link>
        ))}
      </div>
    </div>
  );
}
