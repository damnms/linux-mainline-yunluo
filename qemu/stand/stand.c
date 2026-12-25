// SPDX-License-Identifier: GPL-2.0-only
/*
 * Nur fuer den PC: laesst xiaomi-yunluo-soc.h gegen eine nachgebildete Zelle laufen.
 * Zelle: Xiaomis Kurven in 80-mAh-Schritten (kurve.h, von stand-test.py), Innenwiderstand
 * nach Temperatur und Ladung, dazu ein traeger Anteil mit 20 min. Der Treiber sieht nur
 * verfaelschte Messwerte und die groben Kurven aus dem DTS.
 */
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "linux-ersatz.h"
#include "xiaomi-yunluo-soc.h"
#include "kurve.h"

#define LSB_NAH 105.9639

struct welt {
	double voll, q, traege, r_faktor, u_fehler, i_faktor, temp;	/* mAh, mV */
	double rest, zaehler;	/* Rest unter einem Zaehlerschritt */
	bool fertig, laden;
	double soll_ma;
	long t_ms, seit;
} w;
static struct ys s;
static unsigned long wuerfel = 1;
static int max_sprung, letzter; static double max_fehler, summe; static long n;
static bool zaehler_tot, laut;

static double zufall(void) { wuerfel = wuerfel * 6364136223846793005UL + 1442695040888963407UL; return (wuerfel >> 33) / (double)(1U << 31); }

static int tabelle(double temp) { int i, b = 0; for (i = 1; i < 5; i++) if (fabs(temp - kt[i]) < fabs(temp - kt[b])) b = i; return b; }
static double ocv(double q, double temp, double *r)
{
	int k = tabelle(temp); double x = (1 - q / w.voll) * KN; int i = x < 0 ? 0 : x > KN - 1 ? KN - 1 : x; double f = x < 0 ? 0 : x - i;
	*r = (kr[k][i] + f * (kr[k][i + 1] - kr[k][i])) * w.r_faktor;
	return ku[k][i] + f * (ku[k][i + 1] - ku[k][i]);
}
static double klemme(double ma) { double r, u = ocv(w.q, w.temp, &r); return u + w.traege + ma * r / 1000; }

/* Ladestrom: Konstantstrom, dann 4416 mV, Ende bei 448 mA */
static double strom(double last)
{
	double r, u, i;
	if (!w.laden || w.fertig) return w.laden ? 0 : last;
	u = ocv(w.q, w.temp, &r) + w.traege; i = (4416 - u) / r * 1000;
	if (i > w.soll_ma) i = w.soll_ma;
	if (i < 448 && u > 4300) { w.fertig = true; i = 0; }
	return i;
}
static double leer(void);
static double wahr(void)	/* nutzbarer Stand: 0 bei leer(), 100 beim Ende des Laders */
{
	double u, o = w.voll, r; int k = tabelle(25);
	(void)k;
	for (o = w.voll; o > 0; o -= 5) { u = ocv(o, 25, &r); if (u + .448 * r <= 4416) break; }
	return 100 * (w.q - leer()) / (o - leer());
}
static double leer(void) { double o, r; for (o = 0; o < w.voll; o += 5) if (ocv(o, w.temp, &r) - .5 * r >= 3400) break; return o; }

static void dts_kurve(struct ys_reading *r) { int k = tabelle(w.temp); r->table = grob[k]; r->table_len = GN; }
static int r_dts(double t) { static const int p[5][2] = { { 50, 80 }, { 25, 100 }, { 10, 138 }, { 0, 211 }, { -7, 427 } }; int i;
	if (t >= 50) return 82000 * 80 / 100; if (t <= -7) return 82000 * 427 / 100;
	for (i = 1; t < p[i][0]; i++) ;
	return 82000 * (p[i][1] + (t - p[i][0]) * (p[i - 1][1] - p[i][1]) / (p[i - 1][0] - p[i][0])) / 100; }

static struct ys_reading lesen(double ma, int dt)
{
	struct ys_reading r = { .dt_ms = dt, .counted = !zaehler_tot, .temp = w.temp * 10, .full = w.fertig };
	double schritte = w.zaehler * w.i_faktor * 1e6 / LSB_NAH + w.rest; long g = lround(schritte);
	w.rest = schritte - g; w.zaehler = 0;
	r.dq_nah = lround(g * LSB_NAH);
	r.ua = zaehler_tot && ma <= 0 ? YS_BLIND_UA : ma * w.i_faktor * 1000;
	r.uv = (klemme(ma) + w.u_fehler + (zufall() - .5) * 8) * 1000; r.r_uohm = r_dts(w.temp); dts_kurve(&r);
	return r;
}
/* Zeit laufen lassen, der Treiber sieht nichts */
static void laufe(double ma, long ms)
{
	double r, h = ms / 3600000.; ocv(w.q, w.temp, &r);
	w.q += ma * h; w.zaehler += ma * h; if (w.q < 0) w.q = 0;
	w.traege += (ma * r * .35 / 1000 - w.traege) * (1 - exp(-ms / 1200000.)); w.t_ms += ms;
}
static void sieh(double ma, int dt)
{
	struct ys_reading r = lesen(ma, dt); double f;
	ys_update(&s, &r);
	f = s.shown - wahr();
	if (abs(s.shown - letzter) > max_sprung && dt < 60000) max_sprung = abs(s.shown - letzter);
	letzter = s.shown;
	if (w.t_ms > w.seit) { if (fabs(f) > fabs(max_fehler)) max_fehler = f; summe += fabs(f); n++; }
}
static void zeig(const char *was) { if (laut) printf("%-22s %7.1f h  Anzeige %3d  Stand %6.2f  wahr %6.2f  Fenster %5.1f-%5.1f  U %.0f  voll %.0f\n", was, w.t_ms / 3.6e6, s.shown, ys_soc(&s) / 1000., wahr(), s.lo / 1000., s.hi / 1000., klemme(-200), s.full_nah / 1e6); }
/* last < 0: mittlerer Strom in mA; springt: Lastspruenge 0,2- bis 2,2-fach */
static void wach(double last, double minuten, bool springt)
{
	long t; double f = 1;
	for (t = 0; t < minuten * 60000; t += 5000) {
		if (springt && zufall() < .15) f = .2 + 2 * zufall();
		double i = strom(last * f);
		laufe(i, 5000); sieh(i, 5000);
	}
}
/* Schlaf mit kurzem Aufwachen alle 2 min wie am Tablet gemessen */
static void schlaf(double ma, double minuten) { double m; w.fertig = false; for (m = 0; m < minuten; m += 2) { laufe(ma, 120000); sieh(-250, 120000); laufe(-250, 5000); sieh(-250, 5000); } }
static void tief(double ma, double minuten) { laufe(ma, minuten * 60000); sieh(-250, minuten * 60000); }
static void laden(double ma, double minuten) { w.laden = true; w.soll_ma = ma; wach(-300, minuten, false); }
static void ab(void) { w.laden = w.fertig = false; }

static void neu(double q, int gemerkt)
{
	struct ys_reading r;
	memset(&s, 0, sizeof(s)); s.top = ys_curve(grob[1], GN, 4416000 - 448 * 82); s.design_nah = 8000000LL * 1000 * s.top / YS_100; s.full_nah = s.design_nah;
	if (q >= 0) w.q = q * w.voll;
	r = lesen(-400, 0); ys_start(&s, &r, gemerkt); letzter = s.shown;
	max_sprung = 0; max_fehler = 0; summe = 0; n = 0; w.seit = w.t_ms;
}
static void grund(void) { w = (struct welt){ .voll = 7924, .r_faktor = 1, .i_faktor = 1, .temp = 25 }; zaehler_tot = false; }
static void aus(const char *name) { printf("%s anzeige=%d wahr=%.1f max_fehler=%.1f mittel=%.2f sprung=%d voll=%.0f stand=%.1f zyklen=%d\n", name, s.shown, wahr(), max_fehler, n ? summe / n : 0, max_sprung, s.full_nah / 1e6, ys_soc(&s) / 1000., ys_cycles(&s)); }

int main(int c, char **v)
{
	int i, k; laut = c > 1;
	/* Lastspruenge bei 70 % */
	grund(); neu(.7, -1); wach(-900, 60, true); aus("lastsprung"); zeig("Last");
	/* Ganze Entladung bis zum Ausschalten, Fuehler 6 mV daneben, Zelle 10 % staerkerer Widerstand */
	for (i = 0; i < 3; i++) { grund(); w.u_fehler = (i - 1) * 6; w.r_faktor = 1 + .15 * i; w.i_faktor = 1 + .02 * (i - 1); neu(.9, -1); while (s.shown && w.t_ms < 40 * 3600000L) { wach(-800, 10, true); if (w.t_ms % 7200000 < 600000) zeig("Entladen"); } printf("entladen%d_rest %.0f mV %.2f\n", i, klemme(-500), wahr()); aus(i == 0 ? "entladen-" : i == 1 ? "entladen0" : "entladen+"); }
	/* Langer Schlaf: 5 Tage */
	grund(); neu(.95, -1); wach(-500, 5, true); schlaf(-50, 5 * 1440); zeig("5 Tage Schlaf"); aus("schlaf"); wach(-500, 5, true); aus("schlaf_danach");
	/* Ein Stueck Schlaf ohne Aufwachen, sofort danach */
	grund(); neu(.8, -1); wach(-500, 20, true); tief(-50, 24 * 60); aus("tief");
	/* Neustart: gemerkter Stand passt */
	grund(); neu(.63, -1); wach(-700, 120, true); k = s.shown; w.traege -= 20; neu(-1, k); printf("neustart_vorher %d\n", k); aus("neustart"); wach(-700, 30, true); aus("neustart_danach");
	/* Neustart nach Wochen in der Schublade: gemerkter Stand ist falsch */
	grund(); neu(.2, 71); aus("schublade");
	grund(); neu(.62, 64); aus("gemerkt_nah");
	/* Lernen: 12 % weniger Ladung in der Zelle, 12 Zyklen mit Nachtruhe */
	grund(); w.voll = 7000; w.i_faktor = 1.01; neu(.5, -1);
	for (i = 0; i < 12; i++) { for (k = 0; k < 6 && w.q > .2 * w.voll; k++) { wach(-900, 80, true); schlaf(-50, 80); } schlaf(-50, 60); zeig("vor dem Laden"); if (i == 8) { w.seit = w.t_ms; max_fehler = summe = n = 0; } laden(1984, 420); zeig("geladen"); ab(); wach(-300, 5, true); zeig("ab"); schlaf(-50, 120); }
	aus("lernen");
	/* Voll, Kabel dran, ab */
	grund(); neu(.5, -1); laden(1984, 420); aus("voll"); wach(-300, 600, false); aus("voll_steht"); ab(); wach(-600, 60, true); aus("voll_ab");
	/* Kalt: 0 Grad, dann -7 */
	grund(); w.temp = 0; neu(.8, -1); wach(-600, 120, true); aus("kalt0"); w.temp = -7; wach(-600, 60, true); aus("kalt-7"); w.temp = 25; wach(-600, 60, true); aus("kalt_wieder_warm");
	/* Ohne Zaehler */
	grund(); zaehler_tot = true; neu(.8, -1); wach(-800, 300, true); aus("ohne_zaehler"); tief(-50, 24 * 60); aus("ohne_zaehler_tief");
	/* Zaehler faellt mittendrin aus und kommt wieder */
	grund(); neu(.8, -1); wach(-800, 60, true); zaehler_tot = true; wach(-800, 30, true); zaehler_tot = false; w.zaehler = 0; wach(-800, 60, true); aus("zaehler_weg_und_da");
	return 0;
}
