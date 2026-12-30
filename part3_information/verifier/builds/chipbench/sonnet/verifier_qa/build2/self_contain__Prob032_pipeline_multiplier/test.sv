`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial forever #5 clk = ~clk;           // posedges at 5,15,..  negedges at 10,20,..

  reg        rst_n;
  reg  [3:0] mul_a, mul_b;
  wire [7:0] o_ref, o_dut;

  RefModule ref_i (.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(o_ref));
  TopModule dut_i (.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(o_dut));

  // reference X (and only reference X) is "don't care" per bit (wildcard equality, vectorised)
  function automatic bit eqx(input [255:0] r, input [255:0] d);
    eqx = ((d ==? r) === 1'b1);
  endfunction

  integer errors = 0, samples = 0;
  // sample 1 ns before every clock edge (t = 4, 9, 14, ...)
  initial begin
    #4;
    forever begin
      samples = samples + 1;
      if (!eqx({248'b0, o_ref}, {248'b0, o_dut})) errors = errors + 1;
      #5;
    end
  end

  // one clock slot: new operands 2 ns after the posedge
  task op(input [3:0] a, input [3:0] b);
    begin
      @(posedge clk); #2;
      mul_a = a; mul_b = b;
    end
  endtask

  // mid-run asynchronous reset, called on the 2 ns-after-posedge grid.  mul_a = mul_b = 0 from the
  // moment reset is asserted until it is released, and at least one clock edge lies inside reset.
  //   kind 1: asserted at +3, spans ncy posedges, released 2 ns after the last one (returns on the grid)
  //   kind 2: asserted at +3, spans ncy posedges, released 7 ns after the last one, returns on the next grid
  //   kind 3: asserted at +6 (after the negedge), spans ncy posedges, released 2 ns after the last one
  //   kind 4: like 1, but new (non-zero) operands are applied together with the release
  task rst_event(input integer kd, input integer ncy);
    integer j;
    begin
      if (kd == 3) #4; else #1;
      rst_n = 1'b0; mul_a = 4'd0; mul_b = 4'd0;
      if (kd == 2) begin
        for (j = 0; j < ncy; j = j + 1) begin @(posedge clk); end
        #7; rst_n = 1'b1;
        @(posedge clk); #2;
      end else begin
        for (j = 0; j < ncy; j = j + 1) begin @(posedge clk); #2; end
        rst_n = 1'b1;
        if (kd == 4) begin mul_a = $urandom; mul_b = $urandom; end
      end
    end
  endtask

  integer n, m, kind, i, j;
  reg [7:0] pr;
  initial begin
    rst_n <= 1'b0; mul_a <= 4'd0; mul_b <= 4'd0;     // reset from t = 0, operands 0 throughout reset
    @(posedge clk); @(posedge clk); #2;              // two edges inside reset, release at t = 17
    rst_n = 1'b1;

    // 1. latency: isolated products between zeros
    for (n = 0; n < 8; n = n + 1) begin
      op(n * 2 + 1, 15 - n);
      op(0, 0); op(0, 0); op(0, 0);
    end
    op(15, 15); op(0, 0); op(0, 0); op(0, 0);
    op(1, 1); op(0, 0); op(0, 0);
    op(2, 3); op(0, 0);
    op(5, 7); op(0, 0);
    // back-to-back with a gap of one cycle
    op(3, 3); op(0, 0); op(4, 4); op(0, 0); op(5, 5); op(6, 6); op(0, 0); op(0, 0);

    // 2. exhaustive, one new pair every cycle (continuous throughput): a-major, b-major, permuted
    for (i = 0; i < 16; i = i + 1) for (j = 0; j < 16; j = j + 1) op(i, j);
    for (j = 0; j < 16; j = j + 1) for (i = 0; i < 16; i = i + 1) op(i, j);
    for (n = 0; n < 256; n = n + 1) begin pr = (n * 37 + 11) & 255; op(pr[7:4], pr[3:0]); end
    for (n = 0; n < 256; n = n + 1) begin pr = (n * 91 + 200) & 255; op(pr[3:0], pr[7:4]); end

    // 3. same operands held for several cycles, extreme operands
    for (n = 0; n < 6; n = n + 1) begin
      repeat (4) op(15, 15);
      repeat (3) op(0, 15);
      repeat (3) op(15, 0);
      repeat (2) op(1, 15);
      repeat (2) op(15, 1);
      repeat (3) op(8, 8);
      op(0, 0);
      op(15, 15); op(0, 0); op(15, 15); op(0, 0);
    end

    // 4. directed mid-run resets with products in flight (operands 0 while in reset)
    for (kind = 1; kind <= 4; kind = kind + 1) begin
      for (n = 1; n <= 3; n = n + 1) begin
        op(7 + n, 9 + kind); op(13, 11);            // pipeline full of non-zero products
        rst_event(kind, n);
        op(6, 14); op(15, 15); op(9, 5); op(0, 0); op(12, 12); op(0, 0); op(0, 0);
      end
    end
    // reset in every phase relative to a stream
    for (n = 0; n < 12; n = n + 1) begin
      for (m = 0; m <= n % 4; m = m + 1) op(15 - m, 14 - n);
      rst_event(1 + (n % 4), 1 + (n % 3));
      for (m = 0; m < 5; m = m + 1) op(3 + m + n, 15 - m);
    end

    // 5. random operands every cycle, several operand distributions, random mid-run resets
    for (m = 0; m < 20; m = m + 1) begin
      for (n = 0; n < 200; n = n + 1) begin
        case (m % 5)
          0: op($urandom, $urandom);
          1: op(($urandom % 4 == 0) ? 4'd0 : $urandom, ($urandom % 4 == 0) ? 4'd0 : $urandom);
          2: op(($urandom % 2) ? 4'd15 : $urandom, ($urandom % 2) ? 4'd15 : $urandom);
          3: begin if ($urandom % 5 == 0) op($urandom, $urandom); else op(mul_a, mul_b); end
          default: op($urandom % 4, $urandom);
        endcase
        if (($urandom % 70) == 0) rst_event(1 + ($urandom % 4), 1 + ($urandom % 3));
      end
    end
    repeat (4) op(0, 0);
    @(posedge clk); #2;
    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
