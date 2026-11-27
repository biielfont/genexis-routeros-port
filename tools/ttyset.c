/*
 * ttyset - deja el puerto serie en raw, sin flow control, SIN esperar a que
 * se vacie la cola de salida.
 *
 * busybox stty usa TCSADRAIN: si RouterOS dejo CRTSCTS puesto y CTS no esta
 * alto, la cola de TX esta llena y tcsetattr() se queda esperando para
 * siempre.  Aqui se limpia la cola (tcflush), se cambia el termios con
 * TCSANOW y se escribe una marca con el fd en modo no bloqueante, para que
 * un TX atascado se vea como EAGAIN en vez de colgar el proceso.
 */
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <termios.h>
#include <unistd.h>

int main(int argc, char **argv)
{
    const char *dev = argc > 1 ? argv[1] : "/dev/ttyLTQ0";
    int fd = open(dev, O_RDWR | O_NONBLOCK | O_NOCTTY);
    if (fd < 0) {
        perror("open");
        return 1;
    }

    struct termios t;
    if (tcgetattr(fd, &t) != 0) {
        perror("tcgetattr");
        return 2;
    }

    /* Nada de esperar a que drene: si hay basura atascada, se tira. */
    tcflush(fd, TCOFLUSH);

    t.c_iflag &= ~(tcflag_t)(IXON | IXOFF | IXANY | ICRNL | INLCR | IGNCR);
    t.c_oflag &= ~(tcflag_t)OPOST;
    t.c_lflag &= ~(tcflag_t)(ICANON | ECHO | ECHOE | ISIG | IEXTEN);
    t.c_cflag &= ~(tcflag_t)(CRTSCTS | PARENB | CSTOPB | HUPCL);
    t.c_cflag |= (tcflag_t)(CLOCAL | CREAD | CS8);
    t.c_cc[VMIN] = 1;
    t.c_cc[VTIME] = 0;
    cfsetispeed(&t, B115200);
    cfsetospeed(&t, B115200);

    if (tcsetattr(fd, TCSANOW, &t) != 0) {
        perror("tcsetattr");
        return 3;
    }

    const char *m = "ttyset: ok\r\n";
    ssize_t n = write(fd, m, strlen(m));
    if (n < 0) {
        perror("write");
        return 4;
    }
    return 0;
}
