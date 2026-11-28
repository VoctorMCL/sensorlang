// Caso conductor de la entrega final: monitor ambiental con umbral calculado
pin led = 5;
pin sensor_luz = A0;
pin sensor_gas = A3;

luz = leer_analogo(sensor_luz);
gas = leer_analogo(sensor_gas);
promedio = (luz + gas) / 2;
umbral = 400 + 200;

mostrar(promedio);

si (promedio >= umbral) {
    encender(led);
    alerta("Nivel ambiental elevado");

    si (gas > 800) {
        alerta("Gas detectado");
    }
} sino {
    apagar(led);
    mostrar(promedio - 10);
}

esperar(100 + 150);
