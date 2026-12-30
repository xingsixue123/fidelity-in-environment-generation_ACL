`timescale 1ns/1ps
module tb;
reg tb_clk=0; initial forever #5 tb_clk=~tb_clk;
reg [31:0] SrcA;
reg [31:0] SrcB;
reg [3:0] Operation;
wire [31:0] ALUResult_ref, ALUResult_dut;
RefModule ref_inst(.SrcA(SrcA),.SrcB(SrcB),.Operation(Operation),.ALUResult(ALUResult_ref));
TopModule dut_inst(.SrcA(SrcA),.SrcB(SrcB),.Operation(Operation),.ALUResult(ALUResult_dut));
integer errors=0,samples=0;
always @(posedge tb_clk or negedge tb_clk) begin
 #1; if($time>20 && (Operation!=4'd11)) begin samples=samples+1; if({ALUResult_ref} !== {ALUResult_dut}) begin errors=errors+1; if(errors<12) $display("Mismatch at %0t ref=%h dut=%h",$time,{ALUResult_ref},{ALUResult_dut}); end end
end
integer step;
initial begin
 SrcA=0;
 SrcB=0;
 Operation=0;
 #17;
 for(step=0;step<1200;step=step+1) begin
 @(negedge tb_clk);
 SrcA=$urandom;
 SrcB=$urandom;
 Operation=$urandom;
 end
 #3;$finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
