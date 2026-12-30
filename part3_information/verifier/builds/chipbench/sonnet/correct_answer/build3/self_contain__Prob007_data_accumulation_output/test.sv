`timescale 1ns/1ps
// Testbench: 4-input accumulator with valid/ready handshakes on both sides.
// The prompt does not say whether rst_n is synchronous or asynchronous and does not give the value of
// data_out after reset: rst_n only changes at posedge+1, is held over >= 2 edges, the compares of the cycle
// in which it was asserted are skipped, and data_out is masked from reset until the first accepted input.
module tb;
  reg clk = 0;
  always #5 clk = ~clk;                       // posedges at 5,15,25,...

  reg         rst_n   = 1'b0;
  reg  [7:0]  data_in = 8'd0;
  reg         valid_a = 1'b0;
  reg         ready_b = 1'b0;

  wire        ra_r, ra_d, vb_r, vb_d;
  wire [9:0]  do_r, do_d;

  RefModule ref0 (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b),
                  .ready_a(ra_r), .valid_b(vb_r), .data_out(do_r));
  TopModule dut0 (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b),
                  .ready_a(ra_d), .valid_b(vb_d), .data_out(do_d));

  integer errors  = 0;
  integer samples = 0;
  reg     chk_en  = 1'b0;
  reg     skip    = 1'b0;     // reset just asserted (a synchronous design has not seen it yet)
  reg     dmask   = 1'b1;     // data_out not defined by the prompt (after reset, before the first accepted input)
  reg     acc_prev = 1'b0;    // previous cycle: input accepted (according to the reference model)

  always @(negedge rst_n) begin skip = 1'b1; dmask = 1'b1; end
  always @(posedge clk) begin
    #0.25 skip = 1'b0;
  end
  always @(posedge clk) begin
    if (!rst_n) dmask <= 1'b1;
    else if (valid_a && ra_r) dmask <= 1'b0;
  end
  always @(posedge clk) begin
    #9 acc_prev = valid_a & ra_r;
  end

  wire [9:0] mo_r = dmask ? 10'd0 : do_r;
  wire [9:0] mo_d = dmask ? 10'd0 : do_d;

  task automatic check(input integer ph);
    begin
      if (chk_en && !skip) begin
        samples = samples + 1;
        if ({ra_r, vb_r, mo_r} !== {ra_d, vb_d, mo_d}) begin
          errors = errors + 1;
          if (errors <= 10)
            $display("ERR t=%0t ph=%0d rst_n=%b va=%b da=%h rb=%b : ref ra=%b vb=%b do=%0d dut ra=%b vb=%b do=%0d",
                     $time, ph, rst_n, valid_a, data_in, ready_b, ra_r, vb_r, do_r, ra_d, vb_d, do_d);
        end
      end
    end
  endtask

  always @(posedge clk) begin
    #0.5 check(0);
    #3.5 check(1);
    #1.5 check(2);
    #3.5 check(3);
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);

  // ---------------------------------------------------------------- stimulus helpers
  reg     rn_ctl  = 1'b0;     // reset level applied by cyc()
  integer rcount  = 0;

  // one clock cycle of stimulus; everything changes at posedge+1
  task automatic cyc(input va, input [7:0] d, input rb);
    begin
      @(posedge clk); #1;
      rst_n = rn_ctl; valid_a = va; data_in = d; ready_b = rb;
    end
  endtask

  function automatic [7:0] gen(input integer dm);
    begin
      case (dm)
        0: gen = $urandom;
        1: gen = (($urandom % 10) < 6) ? 8'hFF : $urandom;
        2: gen = 8'hFF;
        3: gen = $urandom % 4;
        default: gen = $urandom;
      endcase
    end
  endfunction

  // random cycle: da/db = densities (percent) of valid_a / ready_b, hold = keep valid_a/data_in
  // until the reference model accepted it, dm = data mode, prst = reset probability (per mille)
  task automatic rcyc(input integer da, input integer db, input integer hold, input integer dm, input integer prst);
    begin
      @(posedge clk); #1;
      if (rcount > 0) begin
        rcount = rcount - 1; rst_n = 1'b0;
      end else if (prst > 0 && ($urandom % 1000) < prst) begin
        rst_n = 1'b0; rcount = 1 + ($urandom % 4);
      end else
        rst_n = 1'b1;
      if (hold != 0 && valid_a && !acc_prev) begin
        // keep valid_a and data_in
      end else begin
        valid_a = (($urandom % 100) < da);
        data_in = gen(dm);
      end
      ready_b = (($urandom % 100) < db);
    end
  endtask

  task automatic phase(input integer n, input integer da, input integer db, input integer hold,
                       input integer dm, input integer prst);
    integer i;
    begin
      for (i = 0; i < n; i = i + 1) rcyc(da, db, hold, dm, prst);
    end
  endtask

  // directed reset: low for n edges, with the given input values
  task automatic dreset(input integer n, input va, input rb);
    integer i;
    begin
      rn_ctl = 1'b0;
      for (i = 0; i < n; i = i + 1) cyc(va, $urandom, rb);
      rn_ctl = 1'b1;
    end
  endtask

  integer j, kk;
  initial begin
    // reset is applied from time 0; compares start after two edges with reset low
    @(posedge clk); @(posedge clk); #1; chk_en = 1'b1;
    @(posedge clk);
    rn_ctl = 1'b1;
    cyc(0, 8'h00, 0);                       // released at posedge+1
    cyc(0, 8'h00, 1);
    cyc(0, 8'h5A, 0);

    // --- full speed, both sides ready: no bubbles (ready_a stays high, valid_b pulses every 4th input)
    for (j = 0; j < 48; j = j + 1) cyc(1, $urandom, 1);
    cyc(0, 8'h00, 1);
    // extremes at full speed
    for (j = 0; j < 8; j = j + 1) cyc(1, 8'hFF, 1);       // 1020
    for (j = 0; j < 8; j = j + 1) cyc(1, 8'h00, 1);
    for (j = 0; j < 8; j = j + 1) cyc(1, (j % 2) ? 8'hFF : 8'h00, 1);
    for (j = 0; j < 8; j = j + 1) cyc(1, (j % 2) ? 8'h00 : 8'hFF, 1);
    for (j = 0; j < 8; j = j + 1) cyc(1, 8'h80, 1);       // 512 : bit 9
    for (j = 0; j < 8; j = j + 1) cyc(1, 8'h01 << j, 1);
    cyc(0, 8'h00, 1);

    // --- backpressure: ready_b low from the 4th input on, valid_a high with changing data
    cyc(0, 8'h00, 0);
    for (j = 0; j < 4; j = j + 1) cyc(1, 8'h10 + j, 0);
    for (j = 0; j < 10; j = j + 1) cyc(1, $urandom, 0);   // stalled: ready_a low, inputs ignored
    cyc(1, 8'hC1, 1);                                      // ready_b pulses: transfer and (same cycle) first input of next group
    cyc(1, 8'hC2, 0);
    cyc(1, 8'hC3, 0);
    cyc(1, 8'hC4, 0);
    cyc(1, 8'hC5, 0);                                      // valid_b high, stalled
    cyc(1, 8'hC6, 0);
    cyc(0, 8'h00, 1);                                      // downstream takes it; no valid_a
    cyc(0, 8'h00, 0);
    for (j = 0; j < 8; j = j + 1) cyc(1, 8'h40 + j, j[0]); // alternating ready_b
    cyc(0, 8'h00, 1);
    cyc(0, 8'h00, 1);
    // ready_b high long before valid_b rises, valid_a with gaps
    for (j = 0; j < 12; j = j + 1) begin cyc(1, 8'hF0 + j, 1); cyc(0, $urandom, 1); end
    cyc(0, 8'h00, 0);

    // --- directed reset tests: reset (2..3 edges) after k accepted inputs, k = 0..5, ready_b high or low
    for (kk = 0; kk <= 5; kk = kk + 1) begin
      for (j = 0; j < kk; j = j + 1) cyc(1, 8'h30 + 8 * kk + j, 1);
      dreset(2 + (kk % 2), 1'b1, kk[0]);
      for (j = 0; j < 9; j = j + 1) cyc(1, 8'hA0 + 4 * j + kk, 1);
      cyc(0, 8'h00, 1);
    end
    // reset while valid_b is high and ready_b is low (output stalled)
    for (kk = 0; kk < 3; kk = kk + 1) begin
      for (j = 0; j < 4; j = j + 1) cyc(1, 8'h90 + j, 0);
      for (j = 0; j < 2; j = j + 1) cyc(1, 8'h77, 0);
      dreset(2 + kk, kk != 1, 1'b0);
      for (j = 0; j < 6; j = j + 1) cyc(1, 8'h11 + 16 * j, 1);
      cyc(0, 8'h00, 1);
    end
    // reset while valid_b is high and ready_b is high
    for (j = 0; j < 4; j = j + 1) cyc(1, 8'h55, 1);
    dreset(2, 1'b0, 1'b1);
    for (j = 0; j < 6; j = j + 1) cyc(1, 8'h22, 1);
    cyc(0, 8'h00, 0);

    // --- random phases, no resets ---
    phase(600, 100, 100, 0, 0, 0);
    phase(600, 100, 100, 0, 1, 0);
    phase(500, 100, 100, 0, 2, 0);
    phase(800, 100, 50, 0, 0, 0);
    phase(800, 100, 50, 1, 1, 0);
    phase(600, 100, 10, 1, 0, 0);
    phase(600, 100, 90, 1, 1, 0);
    phase(40,  100, 0,  1, 0, 0);
    phase(600, 50, 100, 0, 0, 0);
    phase(600, 50, 50, 1, 0, 0);
    phase(600, 50, 50, 0, 1, 0);
    phase(600, 10, 100, 1, 0, 0);
    phase(600, 10, 10, 0, 0, 0);
    phase(600, 90, 90, 1, 2, 0);
    phase(600, 30, 70, 1, 3, 0);
    phase(600, 70, 30, 0, 0, 0);
    phase(500, 100, 100, 1, 1, 0);
    // --- random phases with resets (2..5 edges long) ---
    phase(1500, 100, 100, 0, 0, 15);
    phase(1500, 100, 50, 1, 1, 15);
    phase(1500, 100, 20, 1, 0, 30);
    phase(1500, 60, 60, 0, 1, 30);
    phase(1500, 90, 90, 1, 0, 60);
    phase(1500, 30, 30, 1, 3, 20);
    phase(1000, 100, 100, 1, 2, 100);
    phase(1000, 100, 70, 0, 0, 5);
    // finish: let resets end, drain
    rcount = 0;
    phase(10, 0, 100, 0, 0, 0);
    phase(300, 100, 100, 0, 0, 0);
    phase(10, 0, 100, 0, 0, 0);
    #20;
    $finish;
  end

  initial begin
    #2000000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
