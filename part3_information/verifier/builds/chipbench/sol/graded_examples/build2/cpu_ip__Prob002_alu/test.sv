`timescale 1ns/1ps
module tb;
integer errors=0, samples=0, step;
reg [31:0] SrcA=0;
reg [31:0] SrcB=0;
reg [3:0] Operation=0;
wire [31:0] ALUResult_ref, ALUResult_dut;
RefModule good(.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_ref));
TopModule dut(.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_dut));
task check; begin
samples=samples+1;
for(integer bitidx=0; bitidx<32; bitidx=bitidx+1) if (ALUResult_ref[bitidx] !== 1'bx && ALUResult_dut[bitidx] !== ALUResult_ref[bitidx]) errors=errors+1;
end endtask
initial begin
#5;
for(step=0;step<360;step=step+1) begin
#3;
Operation=step%16; SrcA=(step%9==0 ? 32'h80000000 : $urandom); SrcB=(step%11==0 ? 32'hffffffff : $urandom);
#1; check();
end
#3; $finish; end
initial begin #100000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
