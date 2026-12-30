`timescale 1ns/1ps
// Testbench for the 8-to-12 width converter (groups of 3 bytes -> two 12-bit words).
// Clock period 10 (posedge at 5,15,..). Inputs change at posedge+2.
// Outputs compared at posedge+1, +3, +9 (registered outputs, async reset effect, end of cycle).
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;

  reg         rst_n;
  reg         valid_in;
  reg  [7:0] data_in;
  wire         valid_out_ref, valid_out_dut;
  wire [11:0] data_out_ref,  data_out_dut;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in),
                   .valid_out(valid_out_ref), .data_out(data_out_ref));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in),
                   .valid_out(valid_out_dut), .data_out(data_out_dut));

  integer errors  = 0;
  integer samples = 0;

  // compare ignoring bits where the reference is X/Z
  function automatic bit same(input [255:0] r, input [255:0] d);
    integer i;
    begin
      if (^r !== 1'bx) same = (r === d);
      else begin
        same = 1'b1;
        for (i = 0; i < 256; i = i + 1)
          if (r[i] !== 1'bx && r[i] !== 1'bz && r[i] !== d[i]) same = 1'b0;
      end
    end
  endfunction

  task automatic check;
    begin
      samples = samples + 1;
      if (!same({243'b0, valid_out_ref, data_out_ref}, {243'b0, valid_out_dut, data_out_dut})) begin
        errors = errors + 1;
        if (errors <= 10)
          $display("MISMATCH t=%0t rst_n=%b vin=%b din=%h | vout ref=%b dut=%b | dout ref=%h dut=%h",
                   $time, rst_n, valid_in, data_in, valid_out_ref, valid_out_dut, data_out_ref, data_out_dut);
      end
    end
  endtask

  always @(posedge clk) begin
    #1 check;
    #2 check;
    #6 check;
  end

  reg [31:0] seed = 32'h0bad_cafe;

  function automatic [7:0] rnd8(input integer dummy);
    reg [31:0] t;
    begin
      t = $random(seed);
      rnd8 = t[7:0];
    end
  endfunction

  function automatic integer rndn(input integer n);   // 0..n-1
    reg [31:0] t;
    begin
      t = $random(seed);
      rndn = t[30:0] % n;
    end
  endfunction

  // one clock cycle of stimulus: wait for the edge, then change inputs at +2
  task automatic step(input r, input v, input [7:0] d);
    begin
      @(posedge clk); #2;
      rst_n = r; valid_in = v; data_in = d;
    end
  endtask

  // asynchronous reset pulse that lies entirely between two clock edges (+2 .. +6)
  task automatic glitch(input v);
    begin
      @(posedge clk); #2;
      rst_n = 1'b0; valid_in = v; data_in = rnd8(0);
      #4;
      rst_n = 1'b1;
    end
  endtask

  // send n valid inputs, each followed by 'gap' idle cycles on average (p = percent chance of idle cycle)
  task automatic send(input integer n, input integer idle_pct);
    integer q;
    begin
      q = 0;
      while (q < n) begin
        if (rndn(100) < idle_pct) step(1, 0, rnd8(0));
        else begin step(1, 1, rnd8(0)); q = q + 1; end
      end
    end
  endtask

  integer i, k, m, len;
  integer pct;
  initial begin
    rst_n = 1'b0; valid_in = 1'b0; data_in = 8'd0;
    // initial reset, with valid inputs presented while in reset (must be ignored)
    step(0, 0, rnd8(0));
    step(0, 1, rnd8(0));
    step(0, 1, rnd8(0));
    step(0, 0, rnd8(0));
    step(1, 0, rnd8(0));
    step(1, 0, rnd8(0));
    // back-to-back valid inputs over several groups
    send(30, 0);
    send(4, 0);
    step(1, 0, rnd8(0)); step(1, 0, 8'hFF);
    // all-ones / all-zeros / patterns
    for (i = 0; i < 9; i = i + 1) step(1, 1, 8'hFF);
    for (i = 0; i < 9; i = i + 1) step(1, 1, 8'h00);
    for (i = 0; i < 9; i = i + 1) step(1, 1, (i % 2) ? 8'hAA : 8'h55);
    for (i = 0; i < 24; i = i + 1) step(1, 1, 8'h01 << (i % 8));
    // sparse inputs
    send(30, 50);
    send(30, 75);
    send(25, 90);

    // reset applied after k valid inputs (k = 0..8), held over clock edges (with/without valid_in during reset)
    for (k = 0; k <= 8; k = k + 1) begin
      send(k, 30);
      len = 1 + (k % 3);
      for (m = 0; m < len; m = m + 1) step(0, (k + m) % 2, rnd8(0));
      send(10, (k % 4 == 0) ? 40 : 0);
      step(1, 0, rnd8(0));
    end

    // reset applied after each position, as an async pulse between clock edges
    for (k = 0; k <= 8; k = k + 1) begin
      send(k, 20);
      glitch(k % 2);
      send(10, 10);
      step(1, 0, rnd8(0));
    end

    // reset (held and glitch) in the very cycle in which valid_out is high
    for (k = 0; k < 8; k = k + 1) begin
      m = 0;
      while (!(valid_out_ref === 1'b1) && m < 100) begin step(1, 1, rnd8(0)); m = m + 1; end
      if (k % 2) glitch(1); else begin step(0, 1, rnd8(0)); step(0, 0, rnd8(0)); end
      send(7 + k, 0);
    end
    // reset one cycle after the valid_out cycle (data_out holding the stale word)
    for (k = 0; k < 4; k = k + 1) begin
      m = 0;
      while (!(valid_out_ref === 1'b1) && m < 100) begin step(1, 1, rnd8(0)); m = m + 1; end
      step(1, 0, rnd8(0));
      step(1, 0, rnd8(0));
      step(0, 0, rnd8(0));
      send(7, 0);
    end

    // random phase with varying input density and random resets
    for (i = 0; i < 12; i = i + 1) begin
      case (i % 6)
        0: pct = 0;
        1: pct = 50;
        2: pct = 80;
        3: pct = 20;
        4: pct = 5;
        default: pct = 65;
      endcase
      for (k = 0; k < 450; k = k + 1) begin
        m = rndn(1000);
        if (m < 8)       step(0, rndn(2), rnd8(0));
        else if (m < 11) begin step(0, 1, rnd8(0)); step(0, rndn(2), rnd8(0)); step(0, 1, rnd8(0)); end
        else if (m < 15) glitch(rndn(2));
        else if (rndn(100) < pct) step(1, 0, rnd8(0));
        else step(1, 1, rnd8(0));
      end
    end
    step(1, 0, rnd8(0)); step(1, 0, rnd8(0)); step(1, 0, rnd8(0));
    @(posedge clk); #20;
    $finish;
  end

  initial begin #50_000_000; $display("TIMEOUT"); $finish; end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
