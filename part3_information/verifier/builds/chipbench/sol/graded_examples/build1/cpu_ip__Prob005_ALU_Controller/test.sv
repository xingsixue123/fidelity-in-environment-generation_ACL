`timescale 1ns/1ps
module tb;
integer errors=0, samples=0;
reg [1:0] ALUOp;
reg [6:0] Funct7;
reg [2:0] Funct3;
wire [3:0] Operation_ref, Operation_dut;
RefModule u_ref (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Operation_ref));
TopModule u_dut (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Operation_dut));
task check; begin
samples=samples+1;
if ((Operation_dut !== Operation_ref)) begin
errors=errors+1;
if (errors<=8) $display("mismatch at %0t sample %0d",$time,samples);
end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #5000000; $display("TIMEOUT"); $finish; end
integer i;
initial begin
ALUOp=0;
Funct7=0;
Funct3=0;
#2;
for(i=0;i<300;i=i+1) begin
#10;
ALUOp=i%4;
Funct7=(i%3==0)?7'b0100000:((i%3==1)?7'b0000000:7'b1111111);
Funct3=(i/4)%8;
#1; check();
end
#10; $finish;
end
endmodule
