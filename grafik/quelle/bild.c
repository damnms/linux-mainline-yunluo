// SPDX-License-Identifier: GPL-2.0-only
/*
 * bild: rechnet mit Mesa/GLES auf der GPU und prueft das Ergebnis.
 * 1. Rechenbild: jeder Bildpunkt wird auf der CPU nachgerechnet.
 * 2. Schaubild: drehendes Dreieck, wird in /dev/fb0 kopiert.
 * 3. Mit --last SEK statt des Schaubilds: schweres Rechenbild ohne Kopie, misst die reine GPU-Zeit
 *    und prueft jedes 20. und das letzte Bild auf der CPU.
 * Aufruf: bild [--software] [--bilder N | --last SEK]
 */
#include <EGL/egl.h>
#include <EGL/eglext.h>
#include <GLES3/gl3.h>
#include <fcntl.h>
#include <linux/fb.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <time.h>
#include <unistd.h>

#define B 1200
#define H 1200

static const char *vs_voll = "#version 300 es\nvoid main(){vec2 p=vec2((gl_VertexID&1)*4-1,(gl_VertexID&2)*2-1);gl_Position=vec4(p,0.,1.);}";
static const char *fs_rechnen = "#version 300 es\nprecision highp float;precision highp int;out vec4 f;"
	"uniform uint n;void main(){uvec2 p=uvec2(gl_FragCoord.xy);uint a=p.x*73u+p.y*151u;"
	"for(uint i=0u;i<n;i++)a=(a^(a>>7))*2654435u+i;"
	"f=vec4(uvec4(a>>24,(a>>16)&255u,(a>>8)&255u,255u))/255.;}";
static const char *vs_dreieck = "#version 300 es\nuniform float w;out vec3 c;void main(){float t=w+float(gl_VertexID)*2.0943951;"
	"gl_Position=vec4(cos(t)*.85,sin(t)*.85,0.,1.);c=vec3(gl_VertexID==0,gl_VertexID==1,gl_VertexID==2);}";
static const char *fs_dreieck = "#version 300 es\nprecision highp float;in vec3 c;out vec4 f;void main(){f=vec4(c,1.);}";

static uint32_t erwartet(uint32_t x, uint32_t y, uint32_t n)
{
	uint32_t a = x * 73u + y * 151u;
	for (uint32_t i = 0; i < n; i++)
		a = (a ^ (a >> 7)) * 2654435u + i;
	return a >> 24 | (a >> 16 & 255) << 8 | (a >> 8 & 255) << 16 | 0xff000000u;
}

static GLuint programm(const char *v, const char *f)
{
	GLuint p = glCreateProgram();
	const char *q[2] = { v, f };
	for (int i = 0; i < 2; i++) {
		GLuint s = glCreateShader(i ? GL_FRAGMENT_SHADER : GL_VERTEX_SHADER);
		GLint ok;
		glShaderSource(s, 1, &q[i], NULL);
		glCompileShader(s);
		glGetShaderiv(s, GL_COMPILE_STATUS, &ok);
		if (!ok) {
			char l[1024];
			glGetShaderInfoLog(s, sizeof(l), NULL, l);
			printf("FEHLER: Shader: %s\n", l);
			exit(1);
		}
		glAttachShader(p, s);
	}
	glLinkProgram(p);
	return p;
}

static double jetzt(void)
{
	struct timespec t;
	clock_gettime(CLOCK_MONOTONIC, &t);
	return t.tv_sec + t.tv_nsec * 1e-9;
}

/* Rechenbild lesen und auf der CPU nachrechnen, liefert die Zahl falscher Bildpunkte */
static long nachrechnen(uint32_t *px, uint32_t n)
{
	long falsch = 0;

	memset(px, 0, B * H * 4);
	glReadPixels(0, 0, B, H, GL_RGBA, GL_UNSIGNED_BYTE, px);
	for (uint32_t y = 0; y < H; y++)
		for (uint32_t x = 0; x < B; x++)
			falsch += px[y * B + x] != erwartet(x, y, n);
	return falsch;
}

static void zeigen(const uint32_t *px)
{
	struct fb_var_screeninfo v;
	struct fb_fix_screeninfo x;
	int fd = open("/dev/fb0", O_RDWR);
	if (fd < 0 || ioctl(fd, FBIOGET_VSCREENINFO, &v) || ioctl(fd, FBIOGET_FSCREENINFO, &x) ||
	    v.bits_per_pixel != 32) {
		if (fd >= 0)
			close(fd);
		return;
	}
	uint32_t b = v.xres < B ? v.xres : B, h = v.yres < H ? v.yres : H, z[B];
	uint32_t oben = (v.yres - h) / 2;
	for (uint32_t y = 0; y < h; y++) {
		for (uint32_t i = 0; i < b; i++) {
			uint32_t c = px[(H - 1 - y) * B + i];
			z[i] = (c & 0xff) << 16 | (c & 0xff00) | (c >> 16 & 0xff);
		}
		if (pwrite(fd, z, b * 4, (off_t)(oben + y) * x.line_length) < 0)
			break;
	}
	close(fd);
}

int main(int argc, char **argv)
{
	int software = 0, bilder = 120, last = 0, fehler = 0;
	for (int i = 1; i < argc; i++) {
		if (!strcmp(argv[i], "--software"))
			software = 1;
		else if (!strcmp(argv[i], "--bilder") && i + 1 < argc)
			bilder = atoi(argv[++i]);
		else if (!strcmp(argv[i], "--last") && i + 1 < argc)
			last = atoi(argv[++i]);
	}
	if (software)
		setenv("LIBGL_ALWAYS_SOFTWARE", "1", 1);
	EGLDisplay d = eglGetPlatformDisplay(EGL_PLATFORM_SURFACELESS_MESA, EGL_DEFAULT_DISPLAY, NULL);
	const EGLint ka[] = { EGL_SURFACE_TYPE, EGL_PBUFFER_BIT, EGL_RENDERABLE_TYPE, EGL_OPENGL_ES3_BIT, EGL_NONE };
	const EGLint xa[] = { EGL_CONTEXT_MAJOR_VERSION, 3, EGL_NONE };
	EGLConfig k = NULL;
	EGLint n = 0;
	if (!eglInitialize(d, NULL, NULL) || !eglBindAPI(EGL_OPENGL_ES_API) ||
	    !eglChooseConfig(d, ka, &k, 1, &n)) {
		printf("FEHLER: EGL 0x%x\n", eglGetError());
		return 1;
	}
	EGLContext c = eglCreateContext(d, n ? k : EGL_NO_CONFIG_KHR, EGL_NO_CONTEXT, xa);
	if (!c || !eglMakeCurrent(d, EGL_NO_SURFACE, EGL_NO_SURFACE, c)) {
		printf("FEHLER: EGL-Kontext 0x%x\n", eglGetError());
		return 1;
	}
	const char *r = (const char *)glGetString(GL_RENDERER);
	printf("Rechner       %s\nVersion       %s\n", r, glGetString(GL_VERSION));
	if (!software && !strstr(r, "Mali-G57")) {
		puts("FEHLER: nicht die Mali-GPU");
		fehler = 1;
	}
	GLuint fb, tex, va;
	glGenTextures(1, &tex);
	glBindTexture(GL_TEXTURE_2D, tex);
	glTexStorage2D(GL_TEXTURE_2D, 1, GL_RGBA8, B, H);
	glGenFramebuffers(1, &fb);
	glBindFramebuffer(GL_FRAMEBUFFER, fb);
	glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, tex, 0);
	glGenVertexArrays(1, &va);
	glBindVertexArray(va);
	glViewport(0, 0, B, H);
	uint32_t *px = malloc(B * H * 4);

	GLuint pr = programm(vs_voll, fs_rechnen);
	GLint un = glGetUniformLocation(pr, "n");
	glUseProgram(pr);
	glUniform1ui(un, 16);
	long falsch = 0;
	for (int lauf = 0; lauf < 5; lauf++) {
		glClear(GL_COLOR_BUFFER_BIT);
		glDrawArrays(GL_TRIANGLES, 0, 3);
		falsch += nachrechnen(px, 16);
	}
	printf("Rechenbild    %ld von %ld Bildpunkten falsch (5 Laeufe)\n", falsch, 5l * B * H);
	if (falsch)
		fehler = 1;

	if (last) {
		double rechnen = 0, ende = jetzt() + last;
		int m = 0, geprueft = 0;

		glUniform1ui(un, 200);
		falsch = 0;
		do {
			double t = jetzt();
			glDrawArrays(GL_TRIANGLES, 0, 3);
			glFinish();
			rechnen += jetzt() - t;
			if (++m % 20 == 0 || jetzt() >= ende) {
				falsch += nachrechnen(px, 200);
				geprueft++;
			}
		} while (jetzt() < ende);
		printf("Last          %d Bilder, %.2f Bilder/s, %d geprueft, %ld Bildpunkte falsch\n", m, m / rechnen, geprueft, falsch);
		if (falsch || glGetError() != GL_NO_ERROR)
			fehler = 1;
		puts(fehler ? "LAST-TEST NICHT BESTANDEN" : "LAST-TEST BESTANDEN");
		return fehler;
	}

	GLuint p = programm(vs_dreieck, fs_dreieck);
	GLint w = glGetUniformLocation(p, "w");
	glUseProgram(p);
	glClearColor(0.05f, 0.05f, 0.2f, 1);
	double t0 = jetzt();
	for (int i = 0; i < bilder; i++) {
		glUniform1f(w, 1.5707963f + i * 0.0523599f);
		glClear(GL_COLOR_BUFFER_BIT);
		glDrawArrays(GL_TRIANGLES, 0, 3);
		glReadPixels(0, 0, B, H, GL_RGBA, GL_UNSIGNED_BYTE, px);
		zeigen(px);
	}
	double dt = jetzt() - t0;
	uint32_t mitte = px[H / 2 * B + B / 2], rand_ = px[5 * B + 5];
	int rm = mitte & 255, gm = mitte >> 8 & 255, bm = mitte >> 16 & 255;
	int gut = abs(rm - 85) < 4 && abs(gm - 85) < 4 && abs(bm - 85) < 4 && (rand_ & 0xffffff) == 0x330d0d;
	printf("Schaubild     Mitte %d/%d/%d, Rand %06x: %s\n", rm, gm, bm, rand_ & 0xffffff, gut ? "richtig" : "FALSCH");
	printf("Tempo         %d Bilder in %.2f s\n", bilder, dt);
	if (!gut || glGetError() != GL_NO_ERROR)
		fehler = 1;
	puts(fehler ? "BILD-TEST NICHT BESTANDEN" : "BILD-TEST BESTANDEN");
	return fehler;
}
