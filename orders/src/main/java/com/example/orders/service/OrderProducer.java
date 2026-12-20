package com.example.orders.service;

import java.util.concurrent.CompletableFuture;

import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.support.SendResult;
import org.springframework.stereotype.Service;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

import com.example.orders.dto.OrderEvent;

@Service
public class OrderProducer {
    private final KafkaTemplate<String, OrderEvent> kafkaTemplate;

    public OrderProducer(KafkaTemplate<String, OrderEvent> kafkaTemplate){
        this.kafkaTemplate = kafkaTemplate;

    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void publishOrder(OrderEvent event){
        CompletableFuture<SendResult<String, OrderEvent>> future = kafkaTemplate.send("orders-topic", event.orderId(),event);
        future.whenComplete((result, ex) -> {
           if (ex == null) {
                System.out.println("Sent to offset: " + result.getRecordMetadata().offset());
            } else {
                System.err.println("Failed to send: " + ex.getMessage());
            }
        });
    }
}
