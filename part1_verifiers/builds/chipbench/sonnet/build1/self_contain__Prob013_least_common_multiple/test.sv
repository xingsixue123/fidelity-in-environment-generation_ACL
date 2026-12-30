`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg rst_n = 1'b0;
  reg [7:0] A = 8'd0;
  reg [7:0] B = 8'd0;
  reg vld_in = 1'b0;
  wire [15:0] lcm_out_r, lcm_out_d;
  wire [7:0] mcd_out_r, mcd_out_d;
  wire vld_out_r, vld_out_d;

  task op(input [7:0] a, input [7:0] b, input integer rstmode);
    integer w;
    begin
      A = a; B = b; vld_in = 1; cyc; vld_in = 0;
      w = 0;
      if (rstmode == 1) begin ncyc(3 + $urandom % 10); rst_n = 0; ncyc(1 + $urandom % 2); rst_n = 1; ncyc(3); end
      else begin
        while (!vld_out_r && w < 700) begin cyc; w = w + 1; end
        cyc;        // vld_out high for this cycle
        ncyc(1 + $urandom % 3);
        A = $urandom; B = $urandom;
      end
    end
  endtask

  RefModule ref0 (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_out_r), .mcd_out(mcd_out_r), .vld_out(vld_out_r));
  TopModule dut (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_out_d), .mcd_out(mcd_out_d), .vld_out(vld_out_d));
  wire [24:0] rv = {lcm_out_r, mcd_out_r, vld_out_r};
  wire [24:0] dv = {lcm_out_d, mcd_out_d, vld_out_d};
  reg rseen = 1'b0;
  always @(posedge clk) rseen <= (rst_n == 1'b0);
  wire rst_pend = (rst_n == 1'b0) && !rseen;
  wire [24:0] cmask = rst_pend ? 25'b0 : ({ {24{vld_out_r}}, 1'b1 });
  integer errors = 0, samples = 0;
  integer erra [0:0];
  integer ai_;
  initial for (ai_ = 0; ai_ < 0; ai_ = ai_ + 1) erra[ai_] = 0;
  reg chk_en = 1'b1;
  reg [24:0] rm, dm;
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

    integer i, r;
    reg [7:0] x, y;
    ncyc(3); rst_n = 1; ncyc(2);
    op(1, 1, 0); op(255, 255, 0); op(255, 1, 0); op(1, 255, 0); op(2, 3, 0); op(12, 18, 0); op(18, 12, 0);
    op(250, 100, 0); op(17, 34, 0); op(251, 241, 0); op(240, 252, 0); op(7, 7, 0); op(200, 25, 0); op(13, 169, 0); op(255, 254, 0); op(128, 192, 0);
    for (i = 0; i < 260; i = i + 1) begin
      r = $urandom % 10;
      x = 1 + ($urandom % 255); y = 1 + ($urandom % 255);
      if (r == 0) begin y = x; end
      if (r == 1) begin x = 1 + ($urandom % 16); y = 1 + ($urandom % 16); end
      if (r == 2) begin y = x * (1 + ($urandom % 3)); if (y == 0) y = x; end
      if (r == 3) begin x = 1 + ($urandom % 15) * 17; y = 1 + ($urandom % 15) * 17; if (x == 0) x = 17; if (y == 0) y = 17; end
      op(x, y, (($urandom % 25) == 0) ? 1 : 0);
    end
    ncyc(3);
    ncyc(3);
    $finish;
  end
  final begin
    $display("Simulation finished at %0t ns", $time);
    $display("Mismatches: %0d in %0d samples", best_err(0), samples);
  end
endmodule
