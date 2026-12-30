`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg rst = 1'b0;
  reg data = 1'b0;
  wire flag_r, flag_d;

  RefModule ref0 (.clk(clk), .rst(rst), .data(data), .flag(flag_r));
  TopModule dut (.clk(clk), .rst(rst), .data(data), .flag(flag_d));
  wire [0:0] rv = {flag_r};
  wire [0:0] dv = {flag_d};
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
    #1 do_check;
    #2 do_check;
    #3 do_check;
    #3 do_check;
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

    integer i, r, p;
    ncyc(3); rst = 1; ncyc(1);
    data = 1; ncyc(6); data = 0; ncyc(3); data = 1; ncyc(3); data = 0; ncyc(2);
    for (i = 0; i < 6000; i = i + 1) begin
      if (i % 200 == 0) p = 20 + $urandom % 70;
      data = (($urandom % 100) < p);
      r = $urandom % 60;
      if (r == 0) begin cyc; rst = 0; cyc; rst = 1; end
      else if (r == 1) begin cyc; rst = 0; #2; rst = 1; #1; end
      else if (r == 2) begin data = 1; ncyc(4); rst = 0; #1; rst = 1; #1; end    // reset while in S4 (flag high)
      else cyc;
    end
    ncyc(3);
    $finish;
  end
  final begin
    $display("Simulation finished at %0t ns", $time);
    $display("Mismatches: %0d in %0d samples", best_err(0), samples);
  end
endmodule
