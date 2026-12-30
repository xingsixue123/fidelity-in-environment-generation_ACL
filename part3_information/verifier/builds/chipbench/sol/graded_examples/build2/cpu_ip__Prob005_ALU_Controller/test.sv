`timescale 1ns/1ps
module tb;
integer errors=0, samples=0, step;
reg [1:0] ALUOp=0;
reg [6:0] Funct7=0;
reg [2:0] Funct3=0;
wire [3:0] Operation_ref, Operation_dut;
RefModule good(.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Operation_ref));
TopModule dut(.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(Operation_dut));
task check; begin
samples=samples+1;
for(integer bitidx=0; bitidx<4; bitidx=bitidx+1) if (Operation_ref[bitidx] !== 1'bx && Operation_dut[bitidx] !== Operation_ref[bitidx]) errors=errors+1;
end endtask
initial begin
#5;
for(step=0;step<256;step=step+1) begin
#3;
ALUOp=step[1:0]; Funct3=step[4:2]; Funct7=(step[5] ? 7'b0100000 : 7'b0000000);
#1; check();
end
#3; $finish; end
initial begin #100000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
