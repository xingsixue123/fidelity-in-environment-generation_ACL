`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg rst = 1'b0;
  reg d1 = 1'b0;
  reg d2 = 1'b0;
  reg sel = 1'b0;
  wire out1_r, out1_d;
  wire out2_r, out2_d;
  wire out3_r, out3_d;

  RefModule ref0 (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(out1_r), .out2(out2_r), .out3(out3_r));
  TopModule dut (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(out1_d), .out2(out2_d), .out3(out3_d));
  wire [2:0] rv = {out1_r, out2_r, out3_r};
  wire [2:0] dv = {out1_d, out2_d, out3_d};
  wire [2:0] cmask = {3{1'b1}};
  integer errors = 0, samples = 0;
  integer erra [0:0];
  integer ai_;
  initial for (ai_ = 0; ai_ < 0; ai_ = ai_ + 1) erra[ai_] = 0;
  reg chk_en = 1'b1;
  reg [2:0] rm, dm;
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

    integer i, r, k, p1, p2, ps;
    ncyc(3); rst = 1; ncyc(2);
    // directed: 0.5+0.5+0.5 -> beverage 1 ; 1+1 -> beverage 1 + change ; etc
    sel = 0; d1 = 1; ncyc(3); d1 = 0; ncyc(2);
    d2 = 1; ncyc(2); d2 = 0; ncyc(2);
    d1 = 1; ncyc(1); d1 = 0; d2 = 1; cyc; d2 = 0; ncyc(3);
    sel = 1; d2 = 1; ncyc(3); d2 = 0; ncyc(3);
    d1 = 1; d2 = 1; ncyc(4); d1 = 0; d2 = 0; ncyc(3);
    sel = 1; d1 = 1; ncyc(5); d1 = 0; ncyc(3);
    sel = 1; d2 = 1; cyc; cyc; sel = 0; ncyc(2); d2 = 0; ncyc(3);
    for (k = 0; k < 150; k = k + 1) begin
      p1 = 5 + $urandom % 60; p2 = 5 + $urandom % 60; ps = 5 + $urandom % 90;
      for (i = 0; i < 40; i = i + 1) begin
        d1 = (($urandom % 100) < p1); d2 = (($urandom % 100) < p2);
        if (($urandom % 100) < 15) sel = ~sel;
        cyc;
      end
      r = $urandom % 6;
      if (r == 0) begin rst = 0; cyc; rst = 1; end
      else if (r == 1) begin rst = 0; #2; rst = 1; #1; end      // asynchronous clear between clock edges
      else if (r == 2) begin sel = $urandom; d1 = 1; d2 = 0; ncyc(3); rst = 0; #1; rst = 1; #1; end
    end
    ncyc(3);
    $finish;
  end
  final begin
    $display("Simulation finished at %0t ns", $time);
    $display("Mismatches: %0d in %0d samples", best_err(0), samples);
  end
endmodule
