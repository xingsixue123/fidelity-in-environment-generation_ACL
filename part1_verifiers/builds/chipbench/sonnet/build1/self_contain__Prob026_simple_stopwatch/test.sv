`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg rst_n = 1'b0;
  wire [5:0] second_r, second_d;
  wire [5:0] minute_r, minute_d;

  RefModule ref0 (.clk(clk), .rst_n(rst_n), .second(second_r), .minute(minute_r));
  TopModule dut (.clk(clk), .rst_n(rst_n), .second(second_d), .minute(minute_d));
  wire [11:0] rv = {second_r, minute_r};
  wire [11:0] dv = {second_d, minute_d};
  wire [11:0] cmask = {12{1'b1}};
  integer errors = 0, samples = 0;
  integer erra [0:0];
  integer ai_;
  initial for (ai_ = 0; ai_ < 0; ai_ = ai_ + 1) erra[ai_] = 0;
  reg chk_en = 1'b1;
  reg [11:0] rm, dm;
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

    integer i;
    ncyc(3); rst_n = 1; ncyc(200);
    rst_n = 0; #2; rst_n = 1; #1; ncyc(130);
    rst_n = 0; cyc; rst_n = 1; ncyc(61 * 3 + 5);
    rst_n = 0; ncyc(2); rst_n = 1;
    ncyc(61 * 60 + 100);          // runs into minute == 60, then paused
    ncyc(100);
    rst_n = 0; #3; rst_n = 1; #1; ncyc(70);
    rst_n = 0; ncyc(3); rst_n = 1; ncyc(61 * 60 + 20);
    ncyc(30);
    ncyc(3);
    $finish;
  end
  final begin
    $display("Simulation finished at %0t ns", $time);
    $display("Mismatches: %0d in %0d samples", best_err(0), samples);
  end
endmodule
