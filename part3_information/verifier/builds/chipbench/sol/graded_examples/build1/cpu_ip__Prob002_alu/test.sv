`timescale 1ns/1ps
module tb;
integer errors=0, samples=0;
reg [31:0] SrcA;
reg [31:0] SrcB;
reg [3:0] Operation;
wire [31:0] ALUResult_ref, ALUResult_dut;
RefModule u_ref (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_ref));
TopModule u_dut (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_dut));
task check; begin
samples=samples+1;
if ((ALUResult_dut !== ALUResult_ref)) begin
errors=errors+1;
if (errors<=8) $display("mismatch at %0t sample %0d",$time,samples);
end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #5000000; $display("TIMEOUT"); $finish; end
integer i;
initial begin
SrcA=0;
SrcB=0;
Operation=0;
#2;
for(i=0;i<300;i=i+1) begin
#10;
SrcA=(i/16==0)?32'h00000000:(i/16==1)?32'hffffffff:(i/16==2)?32'h80000000:(i/16==3)?32'h7fffffff:(i/16==4)?32'h00000001:(i/16==5)?32'h12345678:$urandom;
SrcB=(i/16<2)?SrcA:(i/16==2)?32'h00000001:(i/16==3)?32'hffffffff:(i/16==4)?32'h0000001f:(i/16==5)?32'h00000000:$urandom;
Operation=i%16;
#1; check();
end
#10; $finish;
end
endmodule
