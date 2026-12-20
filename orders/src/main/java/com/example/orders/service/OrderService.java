package com.example.orders.service;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.example.orders.dto.CreateOrderRequest;
import com.example.orders.dto.InventoryItemResponse;
import com.example.orders.dto.OrderEvent;
import com.example.orders.dto.OrderResponse;
import com.example.orders.exception.DependencyFailureException;
import com.example.orders.exception.OrderNotFoundException;
import com.example.orders.model.Order;
import com.example.orders.repository.OrderRepository;

@Service
public class OrderService {

	private static final Logger log = LoggerFactory.getLogger(OrderService.class);

	private final OrderRepository orderRepository;

	private final InventoryClient inventoryClient;

	private final ApplicationEventPublisher eventPublisher;

	public OrderService(OrderRepository orderRepository, InventoryClient inventoryClient,
			ApplicationEventPublisher eventPublisher) {
		this.orderRepository = orderRepository;
		this.inventoryClient = inventoryClient;
		this.eventPublisher = eventPublisher;
	}

	@Transactional
	public OrderResponse createOrder(CreateOrderRequest request) {

		// Reserve stock in the inventory service; a failure here aborts the order.
		InventoryItemResponse inventory;
		try {
			inventory = inventoryClient.reserveStock(request.productId(), request.quantity());
		}
		catch (DependencyFailureException ex) {
			throw ex.forCustomer(request.customerId());
		}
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

	@Transactional(readOnly = true)
	public OrderResponse getOrder(Long id) {
		return orderRepository.findById(id)
				.map(OrderResponse::from)
				.orElseThrow(() -> new OrderNotFoundException(id));
	}
}
