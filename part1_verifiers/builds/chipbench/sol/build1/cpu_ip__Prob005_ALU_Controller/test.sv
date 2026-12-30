`timescale 1ns/1ps
module tb;
reg tb_clk=0; initial forever #5 tb_clk=~tb_clk;
reg [1:0] ALUOp;
reg [6:0] Funct7;
reg [2:0] Funct3;
wire [3:0] Operation_ref, Operation_dut;
RefModule ref_inst(.ALUOp(ALUOp),.Funct7(Funct7),.Funct3(Funct3),.Operation(Operation_ref));
TopModule dut_inst(.ALUOp(ALUOp),.Funct7(Funct7),.Funct3(Funct3),.Operation(Operation_dut));
integer errors=0,samples=0;
always @(posedge tb_clk or negedge tb_clk) begin
 #1; if($time>20 && (1'b1)) begin samples=samples+1; if({Operation_ref} !== {Operation_dut}) begin errors=errors+1; if(errors<12) $display("Mismatch at %0t ref=%h dut=%h",$time,{Operation_ref},{Operation_dut}); end end
end
integer step;
initial begin
 ALUOp=0;
 Funct7=0;
 Funct3=0;
 #17;
 for(step=0;step<1200;step=step+1) begin
 @(negedge tb_clk);
 ALUOp=$urandom;
 Funct7=(step%4==0)?0:(step%4==1)?7'b0100000:$urandom;
 Funct3=$urandom;
 end
 #3;$finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
