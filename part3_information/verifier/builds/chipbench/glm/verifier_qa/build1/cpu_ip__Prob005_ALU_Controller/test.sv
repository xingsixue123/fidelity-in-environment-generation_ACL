`timescale 1ps/1ps
module tb;
  reg clk=0; reg [1:0] ALUOp; reg [6:0] Funct7; reg [2:0] Funct3; logic [3:0] Operation_ref,Operation_dut;
  integer errors=0,samples=0,i;
  always #5 clk=~clk;
  RefModule u_ref(.ALUOp(ALUOp),.Funct7(Funct7),.Funct3(Funct3),.Operation(Operation_ref)); TopModule dut(.ALUOp(ALUOp),.Funct7(Funct7),.Funct3(Funct3),.Operation(Operation_dut));
  always @(posedge clk) begin #1; samples++; if(Operation_dut!==Operation_ref) errors++; end
  initial begin
    for(i=0;i<3000;i++) begin @(negedge clk); ALUOp=i[1:0]; Funct7=i[8:2]; Funct3=i[11:9]; end
    #2 $finish;
  end
  initial begin #100000 $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
