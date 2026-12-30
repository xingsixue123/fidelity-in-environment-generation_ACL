`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg [3:0] A_in = 4'd0;
  reg [3:0] B_in = 4'd0;
  reg C_1 = 1'b0;
  wire [3:0] S_r, S_d;
  wire CO_r, CO_d;

  RefModule ref0 (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_r), .CO(CO_r));
  TopModule dut (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_d), .CO(CO_d));
  wire [4:0] rv = {S_r, CO_r};
  wire [4:0] dv = {S_d, CO_d};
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

    integer i;
    for (i = 0; i < 512; i = i + 1) begin {C_1, A_in, B_in} = i[8:0]; cyc; end
    for (i = 0; i < 512; i = i + 1) begin {C_1, A_in, B_in} = 511 - i; cyc; end
    for (i = 0; i < 300; i = i + 1) begin {C_1, A_in, B_in} = $urandom; cyc; end
    ncyc(3);
    $finish;
  end
  final begin
    $display("Simulation finished at %0t ns", $time);
    $display("Mismatches: %0d in %0d samples", best_err(0), samples);
  end
endmodule
