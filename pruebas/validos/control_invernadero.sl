// Caso válido 1: control de temperatura y activación de bomba
pin led_alerta = 2;
pin bomba = 4;
pin sensor_temp = A1;

temperatura = leer_analogo(sensor_temp);
humedad = leer_analogo(A2);
mostrar(temperatura + humedad);

si (temperatura > 700) {
    encender(led_alerta);
    alerta("Temperatura alta");
} sino {
    apagar(led_alerta);
}

si (humedad < 300) {
    encender(bomba);
    esperar(2000);
    apagar(bomba);
}

esperar(500);
