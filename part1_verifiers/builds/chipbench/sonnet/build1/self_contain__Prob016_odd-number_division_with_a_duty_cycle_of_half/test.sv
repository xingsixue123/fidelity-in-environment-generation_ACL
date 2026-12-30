`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg rst = 1'b0;
  wire clk_out7_r, clk_out7_d;

  // reset type is not specified: outputs are not compared until both clock edges have been seen after reset assertion
  reg [1:0] rcnt = 2'd0;
  always @(posedge rst) rcnt <= 2'd0;
  always @(clk) if (!rst && rcnt != 2'd3) rcnt <= rcnt + 2'd1;
  wire mk = !(!rst && rcnt < 2'd2);

  RefModule ref0 (.clk_in(clk), .rst(rst), .clk_out7(clk_out7_r));
  TopModule dut (.clk_in(clk), .rst(rst), .clk_out7(clk_out7_d));
  wire [0:0] rv = {clk_out7_r};
  wire [0:0] dv = {clk_out7_d};
  wire [0:0] cmask = mk;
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
    #1 do_check;
    #1 do_check;
    #1 do_check;
    #2 do_check;
    #1 do_check;
    #1 do_check;
    #1 do_check;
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
    ncyc(3); rst = 1; ncyc(30);
    for (i = 0; i < 120; i = i + 1) begin
      ncyc(1 + $urandom % 40);
      r = $urandom % 4;
      if (r == 0) begin rst = 0; ncyc(2 + $urandom % 3); rst = 1; end
      else if (r == 1) begin rst = 0; ncyc(2); rst = 1; end
    end
    ncyc(30);
    ncyc(3);
    $finish;
  end
  final begin
    $display("Simulation finished at %0t ns", $time);
    $display("Mismatches: %0d in %0d samples", best_err(0), samples);
  end
endmodule
