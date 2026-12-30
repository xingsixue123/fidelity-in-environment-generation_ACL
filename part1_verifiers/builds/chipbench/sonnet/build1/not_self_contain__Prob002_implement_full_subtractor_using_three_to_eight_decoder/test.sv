`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg A = 1'b0;
  reg B = 1'b0;
  reg Ci = 1'b0;
  wire D_r, D_d;
  wire Co_r, Co_d;

  RefModule ref0 (.A(A), .B(B), .Ci(Ci), .D(D_r), .Co(Co_r));
  TopModule dut (.A(A), .B(B), .Ci(Ci), .D(D_d), .Co(Co_d));
  wire [1:0] rv = {D_r, Co_r};
  wire [1:0] dv = {D_d, Co_d};
  wire [1:0] cmask = {2{1'b1}};
  integer errors = 0, samples = 0;
  integer erra [0:0];
  integer ai_;
  initial for (ai_ = 0; ai_ < 0; ai_ = ai_ + 1) erra[ai_] = 0;
  reg chk_en = 1'b1;
  reg [1:0] rm, dm;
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
    for (i = 0; i < 40; i = i + 1) begin {A, B, Ci} = i[2:0]; cyc; end
    for (i = 0; i < 40; i = i + 1) begin {A, B, Ci} = 7 - i[2:0]; cyc; end
    for (i = 0; i < 60; i = i + 1) begin {A, B, Ci} = $urandom; cyc; end
    ncyc(3);
    $finish;
  end
  final begin
    $display("Simulation finished at %0t ns", $time);
    $display("Mismatches: %0d in %0d samples", best_err(0), samples);
  end
endmodule
