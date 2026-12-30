`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg clk_fast = 1'b0;
  reg clk_slow = 1'b0;
  reg rst_n = 1'b0;
  reg data_in = 1'b0;
  wire data_out_r, data_out_d;

  // clk_fast follows clk (period 10 ns); clk_slow has period 100 ns, its edges lie 3 ns after fast edges: never simultaneous
  always @(clk) clk_fast = clk;
  integer shift_req = 0, pm = 3, sh, dly;
  initial begin #8; forever begin dly = 50 + shift_req; shift_req = 0; #(dly); clk_slow = ~clk_slow; end end
  // move the slow clock phase relative to the fast clock (never onto a fast edge: edge offset mod 5 stays non-zero)
  task rephase;
    begin
      sh = 1 + $urandom % 9;
      if (((pm + sh) % 5) == 0) sh = sh + 1;
      pm = (pm + sh) % 5;
      shift_req = sh;
    end
  endtask
  task pulse; begin data_in = 1; cyc; data_in = 0; end endtask

  RefModule ref0 (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_r));
  TopModule dut (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(data_out_d));
  wire [0:0] rv = {data_out_r};
  wire [0:0] dv = {data_out_d};
  wire [0:0] cmask = {1{1'b1}};
  integer errors = 0, samples = 0;
  integer erra [0:0];
  integer ai_;
  initial for (ai_ = 0; ai_ < 0; ai_ = ai_ + 1) erra[ai_] = 0;
  reg chk_en = 1'b1;
  reg [0:0] rm, dm;
  task do_check;
    begin
      if (chk_en) begin
        samples = samples + 1;
        rm = rv | ~cmask; dm = dv | ~cmask;
        if (rm !== (rm ^ dm ^ rm)) begin
          errors = errors + 1;
          if (errors <= 8) $display("MISMATCH t=%0t ref=%h dut=%h mask=%h", $time, rv, dv, cmask);
        end
      end
    end
  endtask
  always @(posedge clk) begin
    #1.5 do_check;
    #2.0 do_check;
    #3.0 do_check;
    #2.0 do_check;
  end
  function integer best_err(input integer dummy);
    integer b, q;
    begin
      b = errors;
      for (q = 0; q < 0; q = q + 1) if (erra[q] < b) b = erra[q];
      best_err = b;
    end
  endfunction
  task cyc; begin @(posedge clk); #2; end endtask
  task ncyc(input integer n); begin repeat (n) cyc; end endtask
  initial begin

    integer i, r;
    ncyc(5); rst_n = 1; ncyc(30);
    for (i = 0; i < 250; i = i + 1) begin
      if ($urandom % 2) rephase;
      ncyc(6 + $urandom % 4);
      pulse;
      ncyc(45 + $urandom % 60);
      r = $urandom % 10;
      if (r == 0) begin rst_n = 0; #2; rst_n = 1; #1; ncyc(2); end
      else if (r == 1) begin ncyc($urandom % 25); rst_n = 0; ncyc(2 + $urandom % 3); rst_n = 1; ncyc(50); end
      else if (r == 2) begin ncyc($urandom % 40); rst_n = 0; #2; rst_n = 1; #1; ncyc(1); end
    end
    ncyc(3);
    $finish;
  end
  final begin
    $display("Simulation finished at %0t ns", $time);
    $display("Mismatches: %0d in %0d samples", best_err(0), samples);
  end
endmodule
