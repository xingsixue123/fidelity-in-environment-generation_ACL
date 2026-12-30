`timescale 1ns/1ps
module tb;
reg [1:0] ALUOp=0;
reg [6:0] Funct7=0;
reg [2:0] Funct3=0;
wire [3:0] Operation_r,Operation_c;
integer errors=0,samples=0;
RefModule r(.ALUOp(ALUOp),.Funct7(Funct7),.Funct3(Funct3),.Operation(Operation_r));
TopModule dut(.ALUOp(ALUOp),.Funct7(Funct7),.Funct3(Funct3),.Operation(Operation_c));
task check;begin samples=samples+1;if((Operation_r !== Operation_c)) errors=errors+1;end endtask
reg testing=0;integer i;
initial begin
#2;
testing=1;
for(i=0;i<500;i=i+1) begin
#3;
ALUOp=$urandom;
Funct7=$urandom;
Funct3=$urandom;
ALUOp=i%4;Funct3=(i/4)%8;Funct7=(i/32)%3==0?0:(i/32)%3==1?7'b0100000:7'b1111111;
#1;check();
end
#2;
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
