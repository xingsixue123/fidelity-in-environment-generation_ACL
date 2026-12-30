`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;

  reg        rst_n;
  reg  [7:0] data_in;
  reg        valid_a;
  reg        ready_b;
  wire       ready_a_ref, valid_b_ref, ready_a_dut, valid_b_dut;
  wire [9:0] data_out_ref, data_out_dut;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b),
                   .ready_a(ready_a_ref), .valid_b(valid_b_ref), .data_out(data_out_ref));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b),
                   .ready_a(ready_a_dut), .valid_b(valid_b_dut), .data_out(data_out_dut));

  integer errors  = 0;
  integer samples = 0;

  // pend: rst_n has just been asserted and no clock edge has sampled it low yet.
  // The prompt does not say whether reset is asynchronous or applied at the next clock edge,
  // so the outputs are not compared inside that window.
  reg pend = 1'b1;

  function automatic bit same(input [11:0] r, input [11:0] d);
    integer i;
    begin
      same = 1'b1;
      for (i = 0; i < 12; i = i + 1)
        if ((r[i] === 1'b0 || r[i] === 1'b1) && r[i] !== d[i]) same = 1'b0;
    end
  endfunction

  task automatic check;
    begin
      samples = samples + 1;
      if (!pend && !same({ready_a_ref, valid_b_ref, data_out_ref}, {ready_a_dut, valid_b_dut, data_out_dut})) begin
        errors = errors + 1;
        if (errors <= 10)
          $display("MISMATCH t=%0t rst_n=%b va=%b rb=%b din=%0d ref(ra,vb,do)=%b %b %0d dut=%b %b %0d", $time, rst_n, valid_a, ready_b, data_in,
                   ready_a_ref, valid_b_ref, data_out_ref, ready_a_dut, valid_b_dut, data_out_dut);
      end
    end
  endtask

  always @(posedge clk) begin
    if (!rst_n) pend = 1'b0;
    #1 check;
    #2 check;
    #6 check;
  end

  // one clock cycle of stimulus: wait for the edge, then drive inputs at +2
  task automatic step(input r, input va, input [7:0] d, input rb);
    begin
      @(posedge clk); #2;
      if (!r && rst_n) pend = 1'b1;
      rst_n = r; valid_a = va; data_in = d; ready_b = rb;
    end
  endtask

  reg [31:0] seed = 32'h5EED_0007;
  integer k, j, n, dens, rdens, hold;
  reg [31:0] rnd;
  reg [7:0] dv [0:7];

  // random data byte with a bias towards corner values
  function automatic [7:0] rdata(input [31:0] r);
    begin
      case (r[3:0])
        4'd0: rdata = 8'h00;
        4'd1: rdata = 8'hFF;
        4'd2: rdata = 8'h80;
        4'd3: rdata = 8'h7F;
        4'd4: rdata = 8'h01;
        default: rdata = r[15:8];
      endcase
    end
  endfunction

  initial begin
    dv[0] = 8'h00; dv[1] = 8'hFF; dv[2] = 8'h01; dv[3] = 8'h80; dv[4] = 8'h7F; dv[5] = 8'hAA; dv[6] = 8'h55; dv[7] = 8'hFE;
    rst_n = 1'b0; valid_a = 1'b0; data_in = 8'h00; ready_b = 1'b0;
    step(1'b0, 1'b1, 8'h33, 1'b1); step(1'b0, 1'b0, 8'h44, 1'b0); step(1'b0, 1'b1, 8'h55, 1'b1);

    // outputs right after reset with nothing offered (data_out must be 0, ready_a high, valid_b low)
    step(1'b1, 1'b0, 8'hFF, 1'b0); step(1'b1, 1'b0, 8'h12, 1'b1); step(1'b1, 1'b0, 8'h13, 1'b0);
    // full speed streaming: valid_a=1, ready_b=1 (no bubbles, a result every 4th input)
    for (k = 0; k < 64; k = k + 1) step(1'b1, 1'b1, dv[k % 8] ^ (k / 8), 1'b1);
    for (k = 0; k < 40; k = k + 1) step(1'b1, 1'b1, 8'hFF, 1'b1);        // 4 x 255 = 1020
    for (k = 0; k < 16; k = k + 1) step(1'b1, 1'b1, 8'h00, 1'b1);
    for (k = 0; k < 32; k = k + 1) step(1'b1, 1'b1, (k % 2) ? 8'hFF : 8'h00, 1'b1);
    for (k = 0; k < 32; k = k + 1) step(1'b1, 1'b1, (k % 3 == 0) ? 8'hFF : k[7:0], 1'b1);
    for (k = 0; k < 48; k = k + 1) step(1'b1, 1'b1, 8'd1 + k[7:0] * 8'd37, 1'b1);
    // full speed, consumer not ready until valid_b shows up (ready_b low most of the time, valid_a always 1)
    for (hold = 0; hold < 8; hold = hold + 1) begin
      for (k = 0; k < 24; k = k + 1) begin
        rnd = $random(seed);
        step(1'b1, 1'b1, rdata(rnd), ((k + hold) % (hold + 1) == 0) ? 1'b1 : 1'b0);
      end
      for (k = 0; k < 6; k = k + 1) step(1'b1, 1'b1, $random(seed), 1'b0);
    end
    // stall exactly when valid_b is high: hold ready_b low for n cycles, data_in changes every cycle
    for (n = 0; n < 8; n = n + 1) begin
      for (j = 0; j < 6; j = j + 1) begin
        // four inputs, ready_b low throughout
        for (k = 0; k < 4; k = k + 1) step(1'b1, 1'b1, 8'd100 + 8'd13 * k + n, 1'b0);
        // valid_b is high now; offer valid data while stalled for n cycles
        for (k = 0; k < n; k = k + 1) step(1'b1, (j % 2) ? 1'b1 : k[0], 8'd200 + k[7:0] + j[7:0], 1'b0);
        // release: ready_b high for one cycle with / without a valid input
        step(1'b1, (j < 3), 8'd77 + j[7:0], 1'b1);
        step(1'b1, 1'b1, 8'd91 + n[7:0], 1'b0);
        step(1'b1, 1'b0, 8'd5, 1'b1);
        step(1'b1, 1'b1, 8'd250, 1'b1); step(1'b1, 1'b1, 8'd251, 1'b1); step(1'b1, 1'b1, 8'd252, 1'b1);
        step(1'b1, 1'b1, 8'd253, 1'b1); step(1'b1, 1'b0, 8'd0, 1'b0);
      end
    end
    // valid_a low gaps in the middle of groups
    for (k = 0; k < 400; k = k + 1) begin
      rnd = $random(seed);
      step(1'b1, rnd[0] & rnd[1], rdata(rnd), 1'b1);
    end
    // ready_b already high before valid_b rises, then dropped
    for (k = 0; k < 30; k = k + 1) begin
      rnd = $random(seed);
      step(1'b1, 1'b1, rdata(rnd), (k % 7) < 4);
    end

    // reset at every position of a group (also while valid_b is pending, with and without ready_b)
    for (n = 0; n < 6; n = n + 1) begin
      for (j = 0; j < 4; j = j + 1) begin
        for (k = 0; k < n; k = k + 1) step(1'b1, 1'b1, 8'hC0 + k[7:0] * 8'd7, (j == 3));   // n inputs
        step(1'b0, 1'b1, 8'hEE, j[0]);                                                      // reset (1 cycle)
        if (j == 1) step(1'b0, 1'b1, 8'h12, 1'b1);                                          // longer reset
        for (k = 0; k < 9; k = k + 1) step(1'b1, 1'b1, 8'h21 + k[7:0] * 8'd5, 1'b1);       // fresh groups
        step(1'b1, 1'b0, 8'd0, 1'b0);
      end
    end
    // reset while valid_b is waiting for the consumer
    for (n = 0; n < 4; n = n + 1) begin
      for (k = 0; k < 4; k = k + 1) step(1'b1, 1'b1, 8'd90 + k[7:0], 1'b0);
      for (k = 0; k < n; k = k + 1) step(1'b1, 1'b1, 8'd1, 1'b0);
      step(1'b0, 1'b1, 8'd2, 1'b0); step(1'b0, 1'b0, 8'd2, 1'b0);
      step(1'b1, 1'b0, 8'd2, 1'b0); step(1'b1, 1'b1, 8'd3, 1'b1); step(1'b1, 1'b1, 8'd4, 1'b0);
      for (k = 0; k < 6; k = k + 1) step(1'b1, 1'b1, 8'd9 + k[7:0], 1'b1);
    end

    // constrained random: valid_a / ready_b densities, rare resets
    for (dens = 0; dens < 4; dens = dens + 1) begin
      for (rdens = 0; rdens < 4; rdens = rdens + 1) begin
        for (k = 0; k < 3000; k = k + 1) begin
          rnd = $random(seed);
          if (rnd[11:4] == 8'd0) begin
            step(1'b0, rnd[12], rdata(rnd), rnd[13]);
            if (rnd[14]) step(1'b0, rnd[15], rdata(rnd), rnd[16]);
          end else begin
            step(1'b1,
                 (dens == 0) ? 1'b1 : (dens == 1) ? (rnd[17] | rnd[18]) : (dens == 2) ? rnd[17] : (rnd[17] & rnd[18] & rnd[19]),
                 rdata(rnd),
                 (rdens == 0) ? 1'b1 : (rdens == 1) ? (rnd[20] | rnd[21]) : (rdens == 2) ? rnd[20] : (rnd[20] & rnd[21] & rnd[22]));
          end
        end
      end
    end
    step(1'b1, 1'b0, 8'h00, 1'b1); step(1'b1, 1'b0, 8'h00, 1'b1); step(1'b1, 1'b0, 8'h00, 1'b1);
    @(posedge clk); #20;
    $finish;
  end

  initial begin
    #100_000_000;
    $display("TIMEOUT");
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
