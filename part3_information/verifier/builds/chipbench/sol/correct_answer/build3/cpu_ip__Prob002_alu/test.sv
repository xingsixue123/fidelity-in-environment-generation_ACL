`timescale 1ns/1ps
module tb;
  reg tb_clk=0;
  always #5 tb_clk=~tb_clk;
  reg [31:0] SrcA;
  reg [31:0] SrcB;
  reg [3:0] Operation;
  wire [31:0] ALUResult_ref;
  wire [31:0] ALUResult_dut;
  RefModule good(.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_ref));
  TopModule dut(.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_dut));
  integer errors=0, samples=0;
  task automatic check;
    begin
      samples=samples+1;
      if ((^ALUResult_ref !== 1'bx) && (ALUResult_ref !== ALUResult_dut)) begin errors=errors+1; if (errors<8) $display("mismatch ALUResult t=%0t ref=%h dut=%h",$time,ALUResult_ref,ALUResult_dut); end
    end
  endtask
  always @(posedge tb_clk or negedge tb_clk) begin #1; check(); end
  integer i;
  initial begin
    SrcA='0;
    SrcB='0;
    Operation='0;
    repeat(3) @(negedge tb_clk);
    #1; check();
    #1; check();
    for(i=0;i<410;i=i+1) begin
      @(negedge tb_clk);
      SrcA=(i%13==0) ? 32'h80000000 : ((i%17==0) ? 32'hffffffff : $urandom);
      SrcB=(i%13==0) ? 32'h80000000 : ((i%17==0) ? 32'hffffffff : $urandom);
      Operation=i%16;
      #2; check();
    end
    repeat(5) @(posedge tb_clk);
    #2; $finish;
  end
  initial begin #1000000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
