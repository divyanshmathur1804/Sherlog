package com.example.demo.service;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.example.demo.dto.CreateOrderRequest;
import com.example.demo.dto.OrderResponse;
import com.example.demo.exception.OrderNotFoundException;
import com.example.demo.model.Order;
import com.example.demo.repository.OrderRepository;

@Service
public class OrderService {

	private static final Logger log = LoggerFactory.getLogger(OrderService.class);

	private final OrderRepository orderRepository;

	public OrderService(OrderRepository orderRepository) {
		this.orderRepository = orderRepository;
	}

	@Transactional
	public OrderResponse createOrder(CreateOrderRequest request) {
		Order order = new Order(
				request.customerId(),
				request.productId(),
				request.quantity(),
				request.unitPrice());
		Order saved = orderRepository.save(order);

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
