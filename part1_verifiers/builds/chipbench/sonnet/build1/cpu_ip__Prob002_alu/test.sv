`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg [31:0] SrcA = 32'd0;
  reg [31:0] SrcB = 32'd0;
  reg [3:0] Operation = 4'd0;
  wire [31:0] ALUResult_r, ALUResult_d;

  RefModule ref0 (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_r));
  TopModule dut (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_d));
  wire [31:0] rv = {ALUResult_r};
  wire [31:0] dv = {ALUResult_d};
  wire [31:0] cmask = (Operation == 4'b1011) ? 32'd0 : 32'hFFFFFFFF;
  integer errors = 0, samples = 0;
  integer erra [0:0];
  integer ai_;
  initial for (ai_ = 0; ai_ < 0; ai_ = ai_ + 1) erra[ai_] = 0;
  reg chk_en = 1'b1;
  reg [31:0] rm, dm;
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

    integer i, op;
    reg [31:0] sp [0:15];
    sp[0]=0; sp[1]=1; sp[2]=32'hFFFFFFFF; sp[3]=32'h80000000; sp[4]=32'h7FFFFFFF; sp[5]=2; sp[6]=31; sp[7]=32;
    sp[8]=32'hFFFFFFFE; sp[9]=32'h80000001; sp[10]=32'h0000FFFF; sp[11]=32'hFFFF0000; sp[12]=32'hAAAAAAAA; sp[13]=32'h55555555; sp[14]=33; sp[15]=32'h00000020;
    // directed: all pairs of special values for every op
    for (op = 0; op < 16; op = op + 1)
      for (i = 0; i < 256; i = i + 1) begin
        Operation = op; SrcA = sp[i[7:4]]; SrcB = sp[i[3:0]]; cyc;
      end
    // random
    for (i = 0; i < 6000; i = i + 1) begin
      Operation = $urandom % 16;
      SrcA = $urandom; SrcB = $urandom;
      case ($urandom % 6)
        0: SrcB = $urandom % 40;
        1: SrcA = SrcB;
        2: SrcA = SrcB + ($urandom % 3) - 1;
        3: SrcA = {$urandom % 2 ? 1'b1 : 1'b0, 31'd0} | ($urandom % 4);
        default: ;
      endcase
      cyc;
    end
    ncyc(3);
    $finish;
  end
  final begin
    $display("Simulation finished at %0t ns", $time);
    $display("Mismatches: %0d in %0d samples", best_err(0), samples);
  end
endmodule
