`timescale 1ns/1ps
// Testbench: 8-bit -> 16-bit converter (pairs of inputs -> one 16-bit output), async active-low reset.
module tb;
  localparam W = 8;

  reg clk = 0;
  always #5 clk = ~clk;                       // posedges at 5,15,25,...

  reg           rst_n    = 1'b1;
  reg           valid_in = 1'b0;
  reg  [W-1:0]  data_in  = {W{1'b0}};

  wire         vo_r, vo_d;
  wire [15:0]  do_r, do_d;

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

  integer j;
  initial begin
    // initial asynchronous reset (rst_n falls at t=2, between clock edges)
    #2; rst_n = 1'b0; chk_en = 1'b1;
    @(posedge clk); @(posedge clk); #1.25; rst_n = 1'b1;     // released between edges
    idle(2);

    // --- directed: a lone input waits, the second one completes the pair ---
    step(1, 8'hA5); idle(6);
    step(1, 8'h3C); idle(5);       // {A5,3C}
    // back-to-back pairs, then a lone input that pairs with the next one
    step(1, 8'h01); step(1, 8'h02); step(1, 8'h03); step(1, 8'h04); step(1, 8'h05); idle(5);
    step(1, 8'h80); idle(1); step(1, 8'h7F); idle(3);                 // {05,80} then 7F waits ...
    step(1, 8'hF0); idle(9); step(1, 8'h0F); idle(3);                 // long gap inside a pair (garbage on data_in)
    step(1, 8'h11); idle(1); step(1, 8'h22); idle(1); step(1, 8'h33); idle(1); step(1, 8'h44); idle(2);
    // extremes
    step(1, 8'hFF); step(1, 8'hFF); step(1, 8'h00); step(1, 8'h00); step(1, 8'hFF); step(1, 8'h00);
    step(1, 8'h00); step(1, 8'hFF); step(1, 8'hAA); step(1, 8'h55); step(1, 8'h55); step(1, 8'hAA); idle(3);

    // --- directed reset tests ---
    // (a) glitch with no clock edge while a first byte is pending: it is discarded
    step(1, 8'hC3); stepR(0, 8'h00, 3.25, 3.0);
    step(1, 8'h11); idle(4);            // lone 0x11 : no output may appear
    step(1, 8'h22); idle(4);            // now {11,22}
    // (b) glitch while valid_out is high: outputs clear at once, a following lone byte is first of a pair
    step(1, 8'hDE); step(1, 8'hAD); stepR(0, 8'h00, 3.25, 3.0);
    step(1, 8'h5A); idle(3); step(1, 8'hA5); idle(4);
    // (c) glitch just before the edge that samples what would be the second byte -> it becomes the first
    step(1, 8'h31); stepR(1, 8'h41, 5.25, 2.0);
    step(1, 8'h59); step(1, 8'h26); idle(4);
    // (d) reset low across the edge that samples a valid input -> ignored
    step(1, 8'h6C); stepR(1, 8'h6D, 7.25, 5.5);
    step(1, 8'hD1); step(1, 8'hD2); step(1, 8'hD3); idle(4);
    // (e) reset held over several edges while valid_in is high
    step(1, 8'hE0); stepR(1, 8'hE1, 2.5, 35.0);
    step(1, 8'hE2); step(1, 8'hE3); step(1, 8'hE4); step(1, 8'hE5); step(1, 8'hE6); idle(5);
    // (f) release a hair before an edge that samples a valid input -> it is the first of a new pair
    step(1, 8'hB0); stepR(1, 8'hB1, 1.5, 7.75);
    step(1, 8'hB2); step(1, 8'hB3); idle(5);
    // (g) reset right after a pair, then lone input
    step(1, 8'h91); step(1, 8'h92); stepR(0, 8'h00, 1.25, 2.0);
    step(1, 8'hF1); idle(4); step(1, 8'hF2); idle(4);
    // (h) reset during idle, pair afterwards
    stepR(0, 8'h00, 4.25, 3.0); idle(3);
    step(1, 8'hC1); step(1, 8'hC2); idle(2);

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
