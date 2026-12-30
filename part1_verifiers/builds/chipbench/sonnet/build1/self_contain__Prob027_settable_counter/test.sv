`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg rst_n = 1'b0;
  reg set = 1'b0;
  reg [3:0] set_num = 4'd0;
  wire zero_r, zero_d;
  wire [3:0] number_r, number_d;

  RefModule ref0 (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_r), .number(number_r));
  TopModule dut (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_d), .number(number_d));
  wire [4:0] rv = {zero_r, number_r};
  wire [4:0] dv = {zero_d, number_d};
  wire [4:0] cmask = {5{1'b1}};
  integer errors = 0, samples = 0;
  integer erra [0:0];
  integer ai_;
  initial for (ai_ = 0; ai_ < 0; ai_ = ai_ + 1) erra[ai_] = 0;
  reg chk_en = 1'b1;
  reg [4:0] rm, dm;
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
    ncyc(3); rst_n = 1; ncyc(40);
    set = 1; set_num = 4'd5; cyc; set = 0; ncyc(20);
    set = 1; set_num = 4'd0; cyc; set = 0; ncyc(5);
    set = 1; set_num = 4'd15; ncyc(3); set = 0; ncyc(20);
    for (i = 0; i < 5000; i = i + 1) begin
      if (i % 250 == 0) p = 3 + $urandom % 30;
      set = (($urandom % 100) < p); set_num = $urandom;
      if ($urandom % 5 == 0) set_num = 0;
      r = $urandom % 80;
      if (r == 0) begin cyc; rst_n = 0; cyc; rst_n = 1; end
      else if (r == 1) begin cyc; rst_n = 0; #2; rst_n = 1; #1; end
      else if (r == 2) begin cyc; rst_n = 0; ncyc(2 + $urandom % 3); rst_n = 1; end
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
