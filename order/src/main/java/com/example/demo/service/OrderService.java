package com.example.demo.service;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.client.RestClient;

import com.example.demo.dto.CreateOrderRequest;
import com.example.demo.dto.InventoryItemResponse;
import com.example.demo.dto.OrderEvent;
import com.example.demo.dto.OrderResponse;
import com.example.demo.dto.ReserveStockRequest;
import com.example.demo.exception.OrderNotFoundException;
import com.example.demo.model.Order;
import com.example.demo.repository.OrderRepository;

@Service
public class OrderService {

	private static final Logger log = LoggerFactory.getLogger(OrderService.class);

	private final OrderRepository orderRepository;

	private final RestClient restClient;

	
	private final ApplicationEventPublisher eventPublisher;

	public OrderService(OrderRepository orderRepository, RestClient.Builder builder,
			ApplicationEventPublisher eventPublisher) {
		this.orderRepository = orderRepository;
		this.eventPublisher = eventPublisher;
		this.restClient = builder
		              .baseUrl("http://localhost:8082")
					  .build();
	}

	@Transactional
	public OrderResponse createOrder(CreateOrderRequest request) {

		// Reserve stock in the inventory service; a failure here aborts the order.
		InventoryItemResponse inventory = reserveStock(request.productId(), request.quantity());
		log.atInfo()
				.addKeyValue("productId", inventory.productId())
				.addKeyValue("remainingQuantity", inventory.availableQuantity())
				.log("Stock reserved");

		Order order = new Order(
				request.customerId(),
				request.productId(),
				request.quantity(),
				request.unitPrice());
		Order saved = orderRepository.save(order);

		// Delivered to OrderProducer only after this transaction commits.
		eventPublisher.publishEvent(new OrderEvent(
				String.valueOf(saved.getId()),
				saved.getProductId(),
				saved.getQuantity(),
				saved.getTotalAmount()));

		// Key-value pairs become separate JSON fields in structured logs.
		log.atInfo()
				.addKeyValue("orderId", saved.getId())
				.addKeyValue("customerId", saved.getCustomerId())
				.addKeyValue("totalAmount", saved.getTotalAmount())
				.log("Order created");

		return OrderResponse.from(saved);
	}

	private InventoryItemResponse reserveStock(String productId, Integer quantity) {
		return restClient.post()
				.uri("/api/inventory/{productId}/reserve", productId)
				.contentType(MediaType.APPLICATION_JSON)
				.body(new ReserveStockRequest(quantity))
				.retrieve()
				.body(InventoryItemResponse.class);
	}

	@Transactional(readOnly = true)
	public OrderResponse getOrder(Long id) {
		return orderRepository.findById(id)
				.map(OrderResponse::from)
				.orElseThrow(() -> new OrderNotFoundException(id));
	}
}
