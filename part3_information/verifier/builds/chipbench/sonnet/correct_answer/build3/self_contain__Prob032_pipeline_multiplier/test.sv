`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg rst_n;
  reg [3:0] mul_a, mul_b;
  wire [7:0] r_out, d_out;

  RefModule rm  (.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(r_out));
  TopModule dut (.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(d_out));

  integer errors = 0, samples = 0;
  reg chk_en = 1'b0;

  // The prompt only says that reset "resets the multiplier to 0": it does not say whether the in-flight stage-1 data
  // is cleared too. The only observable difference is the cycle right after the first clock edge following a reset
  // (a design that does not clear stage 1 shows the stale product there). That one cycle is not compared while
  // rst_n is high; mul_out while rst_n is low (asynchronously 0) and everything from the second edge on is compared.
  reg pend = 1'b0, mask = 1'b0;
  always @(negedge rst_n) pend = 1'b1;
  always @(posedge clk) begin
    if (rst_n === 1'b1 && pend) begin pend = 1'b0; mask = 1'b1; end
    else mask = 1'b0;
  end

  task automatic check;
    begin
      if (chk_en && !(mask && rst_n === 1'b1)) begin
        samples = samples + 1;
        if (r_out !== d_out) begin
          errors = errors + 1;
          if (errors <= 10)
            $display("ERR t=%0t a=%0d b=%0d rst_n=%b ref=%0d dut=%0d", $time, mul_a, mul_b, rst_n, r_out, d_out);
        end
      end
    end
  endtask

  always @(posedge clk) begin #4.5 check(); #5 check(); end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
  initial begin #20000000; $display("TIMEOUT"); $finish; end

  // all tasks start and end at posedge+1
  task automatic run(input integer n);
    begin repeat (n) @(posedge clk); #1; end
  endtask

  task automatic put(input [3:0] a, input [3:0] b);
    begin mul_a = a; mul_b = b; run(1); end
  endtask

  // asynchronous reset: assert at posedge+a, low for 'hold' edges (0 = glitch with no edge), release 'rel' ns after the last held edge
  task automatic do_reset(input integer a, input integer hold, input integer rel);
    begin
      #(a-1) rst_n = 1'b0;
      if (hold == 0) begin
        #((a + rel > 9) ? (9 - a) : rel) rst_n = 1'b1;
      end else begin
        repeat (hold) @(posedge clk);
        #(rel) rst_n = 1'b1;
      end
      @(posedge clk); #1;
    end
  endtask

  // random stream: operands random; pz = % of operands forced to zero, pm = % forced to 15
  task automatic stream(input integer n, input integer pz, input integer pm);
    integer i, ra, rb, x;
    begin
      for (i = 0; i < n; i = i + 1) begin
        ra = $urandom_range(0, 15); rb = $urandom_range(0, 15);
        x = $urandom_range(0, 99);
        if (x < pz) ra = 0; else if (x < pz + pm) ra = 15;
        x = $urandom_range(0, 99);
        if (x < pz) rb = 0; else if (x < pz + pm) rb = 15;
        put(ra, rb);
      end
    end
  endtask

  integer k, j, a, b, n, hold;
  initial begin
    rst_n = 1'b1; mul_a = 4'd0; mul_b = 4'd0;
    #2 rst_n = 1'b0;
    chk_en = 1'b1;
    mul_a = 4'd13; mul_b = 4'd11;           // non-zero operands during the initial reset: must be dropped
    #35;
    rst_n = 1'b1;
    @(posedge clk); #1;
    // ---- exhaustive: all 256 pairs back-to-back (a-major, b-major, and a permuted order), nothing in between
    for (a = 0; a < 16; a = a + 1) for (b = 0; b < 16; b = b + 1) put(a, b);
    run(3);
    for (b = 0; b < 16; b = b + 1) for (a = 0; a < 16; a = a + 1) put(a, b);
    run(3);
    for (k = 0; k < 256; k = k + 1) put((k * 7 + 3) & 15, (k * 11 + (k >> 4)) & 15);
    for (k = 0; k < 256; k = k + 1) put(k[7:4], k[3:0]);
    put(0, 0); put(0, 0); put(0, 0);
    // ---- isolated operations with idle (zero) gaps of 0..3 cycles: a single product in the pipeline
    for (k = 0; k < 64; k = k + 1) begin
      put((k * 5 + 1) & 15, (k * 3 + 7) & 15);
      for (j = 0; j < (k % 4); j = j + 1) put(0, 0);
    end
    // ---- operand held constant for several cycles, then changed (latency visible on every change)
    for (k = 0; k < 40; k = k + 1) begin
      mul_a = $urandom_range(1, 15); mul_b = $urandom_range(1, 15); run(1 + (k % 5));
    end
    // ---- alternating patterns
    for (k = 0; k < 64; k = k + 1) put(k[0] ? 4'hF : 4'h1, k[1] ? 4'hF : 4'h8);
    for (k = 0; k < 64; k = k + 1) put(k[0] ? 4'h5 : 4'hA, k[0] ? 4'hA : 4'h5);
    // ---- random streams with different operand distributions
    stream(1500, 0, 0);
    stream(500, 20, 20);
    stream(500, 50, 0);
    stream(500, 0, 50);
    // ---- resets mid-pipeline: nonzero operands applied every cycle (also during reset), reset at every phase.
    // Everything in flight (stage 1 and the registered output) is cleared; operands applied during reset are dropped;
    // the first operands applied on the edge after release show up two edges later.
    for (k = 0; k < 60; k = k + 1) begin
      stream(2 + (k % 5), 0, 0);
      mul_a = $urandom_range(1, 15); mul_b = $urandom_range(1, 15);
      hold = k % 4;
      do_reset(2 + (k % 7), hold, (hold == 0) ? 1 + (k % 3) : 1 + (k % 8));
      stream(4, 0, 0);
    end
    // reset glitches (no clock edge inside) with a full pipeline of nonzero data
    for (k = 0; k < 40; k = k + 1) begin
      mul_a = 4'd15; mul_b = 4'd15; run(3);
      do_reset(2 + (k % 6), 0, 1 + (k % 3));
      mul_a = $urandom_range(1, 15); mul_b = $urandom_range(1, 15);
      run(1);
      stream(3, 0, 0);
    end
    // reset held for many edges with changing operands, release between edges, then data immediately
    for (k = 0; k < 20; k = k + 1) begin
      mul_a = 4'd15; mul_b = 4'd15; run(2);
      #1 rst_n = 1'b0;  // posedge+2
      for (j = 0; j < 4 + (k % 3); j = j + 1) begin mul_a = $urandom_range(1, 15); mul_b = $urandom_range(1, 15); run(1); end
      #(k % 7) rst_n = 1'b1;
      mul_a = $urandom_range(1, 15); mul_b = $urandom_range(1, 15);
      run(1);
      stream(4, 0, 0);
    end
    // ---- random operation with random resets
    for (j = 0; j < 300; j = j + 1) begin
      stream($urandom_range(0, 12), $urandom_range(0, 20), $urandom_range(0, 20));
      mul_a = $urandom_range(0, 15); mul_b = $urandom_range(0, 15);
      hold = $urandom_range(0, 3);
      do_reset($urandom_range(2, 8), hold, (hold == 0) ? 1 : $urandom_range(1, 8));
      stream($urandom_range(0, 6), 0, 0);
    end
    stream(800, 5, 5);
    put(0, 0); run(3);
    $finish;
  end
endmodule
