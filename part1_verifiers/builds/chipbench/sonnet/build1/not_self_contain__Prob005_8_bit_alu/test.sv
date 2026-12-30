`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg [7:0] in_A = 8'd0;
  reg [7:0] in_B = 8'd0;
  reg [1:0] in_operation = 2'd0;
  wire [7:0] out_c_r, out_c_d;

  RefModule ref0 (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_r));
  TopModule dut (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_d));
  wire [7:0] rv = {out_c_r};
  wire [7:0] dv = {out_c_d};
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

    integer i, j, op;
    // exhaustive over A for a spread of B values, all ops
    for (op = 0; op < 4; op = op + 1)
      for (i = 0; i < 256; i = i + 1) begin
        in_operation = op; in_A = i;
        in_B = 8'h00; cyc; in_B = 8'hFF; cyc; in_B = 8'h01; cyc; in_B = 8'h80; cyc; in_B = 8'h55; cyc; in_B = i; cyc; in_B = ~i; cyc;
      end
    for (i = 0; i < 20000; i = i + 1) begin
      in_operation = $urandom; in_A = $urandom; in_B = $urandom; cyc;
    end
    ncyc(3);
    $finish;
  end
  final begin
    $display("Simulation finished at %0t ns", $time);
    $display("Mismatches: %0d in %0d samples", best_err(0), samples);
  end
endmodule
