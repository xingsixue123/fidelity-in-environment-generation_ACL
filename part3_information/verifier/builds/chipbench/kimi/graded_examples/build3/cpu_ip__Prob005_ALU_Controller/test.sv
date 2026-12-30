`timescale 1ns/1ps
module tb;
reg [1:0] ALUOp; reg [6:0] Funct7; reg [2:0] Funct3;
wire [3:0] Operation_ref,Operation_dut;
reg clk=0; always #5 clk=~clk;
integer errors=0,samples=0,i;
RefModule ref_i(.ALUOp(ALUOp),.Funct7(Funct7),.Funct3(Funct3),.Operation(Operation_ref));
TopModule dut(.ALUOp(ALUOp),.Funct7(Funct7),.Funct3(Funct3),.Operation(Operation_dut));
task sample;begin #1;samples=samples+1;if({Operation_ref} !== {Operation_dut}) errors=errors+1;end endtask
initial begin
  for(i=0;i<1000;i=i+1) begin ALUOp=$urandom; Funct7=$urandom; Funct3=$urandom; sample; end
  $finish;
end
initial begin #200000 $display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
