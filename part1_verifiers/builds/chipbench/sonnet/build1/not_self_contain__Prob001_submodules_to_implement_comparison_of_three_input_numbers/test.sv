`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg rst_n = 1'b0;
  reg [7:0] a = 8'd0;
  reg [7:0] b = 8'd0;
  reg [7:0] c = 8'd0;
  wire [7:0] d_r, d_d;

  RefModule ref0 (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_r));
  TopModule dut (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_d));
  wire [7:0] rv = {d_r};
  wire [7:0] dv = {d_d};
  wire [7:0] cmask = {8{1'b1}};
  integer errors = 0, samples = 0;
  integer erra [0:0];
  integer ai_;
  initial for (ai_ = 0; ai_ < 0; ai_ = ai_ + 1) erra[ai_] = 0;
  reg chk_en = 1'b1;
  reg [7:0] rm, dm;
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
    ncyc(3); rst_n = 1; a = 8'd77; b = 8'd5; c = 8'd200; ncyc(4);
    a = 8'd1; b = 8'd2; c = 8'd3; cyc; a = 8'd9; b = 8'd8; c = 8'd7; cyc; a = 8'd255; b = 8'd255; c = 8'd255; cyc; a = 0; b = 0; c = 0; cyc;
    for (i = 0; i < 4000; i = i + 1) begin
      a = $urandom; b = $urandom; c = $urandom;
      r = $urandom % 8;
      if (r == 0) begin b = a; end
      if (r == 1) begin c = b; end
      if (r == 2) begin a = c; end
      if (r == 3) begin a = $urandom % 4; b = $urandom % 4; c = $urandom % 4; end
      // asynchronous reset: pulses that cross a clock edge, and glitch pulses between edges
      r = $urandom % 70;
      if (r == 0) begin rst_n = 0; cyc; rst_n = 1; end
      else if (r == 1) begin rst_n = 0; cyc; cyc; rst_n = 1; end
      else if (r == 2) begin rst_n = 0; #2; rst_n = 1; #1; end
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
