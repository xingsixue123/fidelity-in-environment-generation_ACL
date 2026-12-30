`timescale 1ns/1ps
// Testbench: 24-bit -> 128-bit converter (16-input modulo cycle, outputs after the 6th/11th/16th input), async active-low reset.
module tb;
  localparam W = 24;

  reg clk = 0;
  always #5 clk = ~clk;                       // posedges at 5,15,25,...

  reg           rst_n    = 1'b1;
  reg           valid_in = 1'b0;
  reg  [W-1:0]  data_in  = {W{1'b0}};

  wire         vo_r, vo_d;
  wire [127:0] do_r, do_d;

  RefModule ref0 (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in),
                  .valid_out(vo_r), .data_out(do_r));
  TopModule dut0 (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in),
                  .valid_out(vo_d), .data_out(do_d));

  integer errors  = 0;
  integer samples = 0;
  reg     chk_en  = 1'b0;

  task automatic check(input integer ph);
    begin
      if (chk_en) begin
        samples = samples + 1;
        if ({vo_r, do_r} !== {vo_d, do_d}) begin
          errors = errors + 1;
          if (errors <= 10)
            $display("ERR t=%0t ph=%0d rst_n=%b vin=%b din=%h : ref vo=%b do=%h dut vo=%b do=%h",
                     $time, ph, rst_n, valid_in, data_in, vo_r, do_r, vo_d, do_d);
        end
      end
    end
  endtask

  // four compare points per clock period: just after the edge, before and after the
  // falling edge, and just before the next rising edge.
  always @(posedge clk) begin
    #0.5 check(0);
    #3.5 check(1);
    #1.5 check(2);
    #3.5 check(3);
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);

  // ---------------------------------------------------------------- stimulus helpers
  // Inputs presented in a step are changed at posedge+1 and are sampled by the next posedge.
  task automatic step(input v, input [W-1:0] d);
    begin @(posedge clk); #1; valid_in = v; data_in = d; end
  endtask
  task automatic idle(input integer n);
    integer i;
    begin
      for (i = 0; i < n; i = i + 1) begin
        @(posedge clk); #1; valid_in = 1'b0; data_in = $urandom;   // garbage while invalid
      end
    end
  endtask

  // asynchronous reset pulse generator: pulse starts rst_ta ns after the edge at which it was requested
  real  rst_ta, rst_len;
  event rst_go;
  always @(rst_go) begin : rst_thread
    real a, l;
    a = rst_ta; l = rst_len;
    #(a);
    rst_n = 1'b0;
    #(l);
    rst_n = 1'b1;
  end
  // like step(), but also requests an async reset pulse (relative to the sampling edge of the previous step)
  task automatic stepR(input v, input [W-1:0] d, input real ta, input real len);
    begin
      @(posedge clk);
      rst_ta = ta; rst_len = len; -> rst_go;
      #1; valid_in = v; data_in = d;
    end
  endtask

  // ---------------------------------------------------------------- random reset thread
  reg     auto_en = 1'b0;
  integer auto_mean = 40;
  integer rcyc, k;
  real    ta, tl;
  initial begin
    forever begin
      @(posedge clk);
      if (auto_en) begin
        rcyc = 1 + ($urandom % (2 * auto_mean));
        repeat (rcyc) @(posedge clk);
        if (auto_en) begin
          k  = $urandom % 18;
          ta = 1.25 + 0.5 * k;                   // 1.25 .. 9.75 after the edge
          case ($urandom % 4)
            0: tl = 0.5 * (1 + $urandom % 6);    // short glitch, usually no clock edge inside
            1: tl = 0.5 * (1 + $urandom % 20);
            2: tl = 10.0 * (1 + $urandom % 3) + 0.5 * ($urandom % 10);
            default: tl = 0.5 * (1 + $urandom % 60);
          endcase
          #(ta);
          rst_n = 1'b0;
          #(tl);
          rst_n = 1'b1;
        end
      end
    end
  end

  // ---------------------------------------------------------------- random traffic
  function automatic [W-1:0] rdata(input integer dummy);
    begin
      case ($urandom % 8)
        0: rdata = {W{1'b0}};
        1: rdata = {W{1'b1}};
        default: rdata = $urandom;
      endcase
    end
  endfunction
  task automatic traffic(input integer ncyc, input integer dens);
    integer i;
    begin
      for (i = 0; i < ncyc; i = i + 1) begin
        @(posedge clk); #1;
        valid_in = (($urandom % 100) < dens);
        data_in  = rdata(0);
      end
    end
  endtask
  task automatic bursts(input integer nb);
    integer i, n;
    begin
      for (i = 0; i < nb; i = i + 1) begin
        n = 1 + $urandom % 9;
        repeat (n) step(1'b1, rdata(0));
        idle(1 + $urandom % 6);
      end
    end
  endtask

  integer j, kk;
  initial begin
    // initial asynchronous reset (rst_n falls at t=2, between clock edges)
    #2; rst_n = 1'b0; chk_en = 1'b1;
    @(posedge clk); @(posedge clk); #1.25; rst_n = 1'b1;     // released between edges
    idle(2);

    // --- directed: 40 back-to-back inputs (two and a half modulo cycles) with distinct random data ---
    for (j = 0; j < 40; j = j + 1) step(1, $urandom);
    idle(3);
    // single inputs with long gaps (modulo-16 cycle spread out in time)
    for (j = 0; j < 20; j = j + 1) begin step(1, $urandom); idle(1 + (j % 4)); end
    idle(3);
    // inputs with a gap after every 3rd one
    for (j = 0; j < 36; j = j + 1) begin step(1, $urandom); if (j % 3 == 2) idle(2); end
    idle(3);
    // extremes: all ones, all zeros, alternating patterns, one-hot
    for (j = 0; j < 16; j = j + 1) step(1, 24'hFFFFFF);
    for (j = 0; j < 16; j = j + 1) step(1, 24'h000000);
    for (j = 0; j < 16; j = j + 1) step(1, (j % 2) ? 24'hAAAAAA : 24'h555555);
    for (j = 0; j < 24; j = j + 1) step(1, 24'h000001 << j);
    for (j = 0; j < 24; j = j + 1) step(1, ~(24'h000001 << j));
    idle(4);

    // --- directed reset tests ---
    // reset (glitch without any clock edge) after k received inputs, k = 0..18: counter and
    // accumulated bits must restart; then 20 inputs show the new 6th/11th/16th outputs
    for (kk = 0; kk <= 18; kk = kk + 1) begin
      for (j = 0; j < kk; j = j + 1) step(1, $urandom);
      stepR(0, $urandom, 3.25 + 0.5 * (kk % 4), 2.0 + 0.5 * (kk % 3));
      for (j = 0; j < 20; j = j + 1) step(1, $urandom);
      idle(2);
    end
    // reset held over several edges (valid_in high) after k inputs, released between edges
    for (kk = 0; kk <= 17; kk = kk + 1) begin
      for (j = 0; j < kk; j = j + 1) step(1, $urandom);
      stepR(1, $urandom, 1.5 + 0.5 * (kk % 5), 10.0 * (1 + kk % 3) + 0.5 * (kk % 7));
      for (j = 0; j < 21; j = j + 1) step(1, $urandom);
      idle(2);
    end
    // reset with valid_out high (right after the sampling edge of the 6th, 11th, 16th input)
    for (kk = 6; kk <= 16; kk = kk + 5) begin
      for (j = 0; j < kk; j = j + 1) step(1, $urandom);
      stepR(0, $urandom, 3.25, 3.0);
      for (j = 0; j < 17; j = j + 1) step(1, $urandom);
      idle(2);
    end
    // reset just before the edge that samples the 6th input (the input is then the first one)
    for (j = 0; j < 5; j = j + 1) step(1, $urandom);
    stepR(1, $urandom, 5.25, 2.0);
    for (j = 0; j < 20; j = j + 1) step(1, $urandom);
    idle(2);
    // reset low across the edge that samples the 16th input
    for (j = 0; j < 15; j = j + 1) step(1, $urandom);
    stepR(1, $urandom, 7.25, 5.5);
    for (j = 0; j < 20; j = j + 1) step(1, $urandom);
    idle(2);
    // release a hair before an edge that samples a valid input
    for (j = 0; j < 7; j = j + 1) step(1, $urandom);
    stepR(1, $urandom, 1.5, 7.75);
    for (j = 0; j < 20; j = j + 1) step(1, $urandom);
    idle(3);

    // --- random traffic, no random resets ---
    traffic(600, 100);
    traffic(600, 50);
    traffic(600, 10);
    traffic(400, 90);
    traffic(600, 70);
    bursts(200);
    // --- random traffic with random asynchronous resets ---
    auto_en = 1'b1; auto_mean = 30;
    traffic(1500, 100);
    traffic(1500, 70);
    traffic(1500, 50);
    auto_mean = 10;
    traffic(1500, 90);
    traffic(1500, 30);
    traffic(1000, 100);
    auto_mean = 4;
    traffic(1500, 60);
    for (j = 0; j < 100; j = j + 1) begin
      bursts(1);
    end
    auto_mean = 60;
    traffic(1500, 100);
    auto_en = 1'b0;
    #50;
    traffic(300, 100);
    idle(10);
    #20;
    $finish;
  end

  initial begin
    #1000000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
