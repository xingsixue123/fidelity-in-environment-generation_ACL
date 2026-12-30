`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg [1:0] ALUOp = 2'd0;
  reg [6:0] Funct7 = 7'd0;
  reg [2:0] Funct3 = 3'd0;
  wire [3:0] Operation_r, Operation_d;

  RefModule ref0 (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Operation_r));
  TopModule dut (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Operation_d));
  wire [3:0] rv = {Operation_r};
  wire [3:0] dv = {Operation_d};
  wire [3:0] cmask = {4{1'b1}};
  integer errors = 0, samples = 0;
  integer erra [0:0];
  integer ai_;
  initial for (ai_ = 0; ai_ < 0; ai_ = ai_ + 1) erra[ai_] = 0;
  reg chk_en = 1'b1;
  reg [3:0] rm, dm;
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

    integer a, f3, f7;
    for (a = 0; a < 4; a = a + 1)
      for (f3 = 0; f3 < 8; f3 = f3 + 1)
        for (f7 = 0; f7 < 128; f7 = f7 + 1) begin
          ALUOp = a; Funct3 = f3; Funct7 = f7; cyc;
        end
    for (a = 0; a < 500; a = a + 1) begin
      ALUOp = $urandom; Funct3 = $urandom; Funct7 = ($urandom % 2) ? 7'b0100000 : ($urandom % 2 ? 7'b0 : $urandom); cyc;
    end
    ncyc(3);
    $finish;
  end
  final begin
    $display("Simulation finished at %0t ns", $time);
    $display("Mismatches: %0d in %0d samples", best_err(0), samples);
  end
endmodule
