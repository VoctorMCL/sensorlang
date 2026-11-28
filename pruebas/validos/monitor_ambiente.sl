// Caso válido 2: monitoreo ambiental con expresiones y condicional anidado
pin led = 5;
pin sensor_luz = A0;
pin sensor_gas = A3;

luz = leer_analogo(sensor_luz);
gas = leer_analogo(sensor_gas);
promedio = (luz + gas) / 2;

mostrar(promedio);

si (promedio >= 400) {
    encender(led);
    alerta("Nivel ambiental elevado");

    si (gas > 800) {
        alerta("Gas detectado");
    }
} sino {
    apagar(led);
    mostrar(promedio - 10);
}

esperar(250);
