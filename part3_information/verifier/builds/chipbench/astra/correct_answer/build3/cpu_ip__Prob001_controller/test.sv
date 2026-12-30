`timescale 1ns/1ps
module tb;

integer errors=0, samples=0;
integer i,j,k;
reg [31:0] random_state=32'h91e10da5;
function [31:0] rnd;
 begin
 random_state=random_state^(random_state<<13);
 random_state=random_state^(random_state>>17);
 random_state=random_state^(random_state<<5);
 rnd=random_state;
 end
endfunction
function [31:0] edge32(input integer n);
 begin case(n)
 0:edge32=0; 1:edge32=1; 2:edge32=32'hffffffff; 3:edge32=32'h80000000;
 4:edge32=32'h7fffffff; 5:edge32=32'h80000001; 6:edge32=32'hfffffffe;
 7:edge32=31; 8:edge32=32; 9:edge32=33; 10:edge32=32'haaaaaaaa; default:edge32=32'h55555555;
 endcase end
endfunction
reg [7-1:0] Opcode=0;
wire ALUSrc_ref, ALUSrc_dut;
wire MemtoReg_ref, MemtoReg_dut;
wire RegWrite_ref, RegWrite_dut;
wire MemRead_ref, MemRead_dut;
wire MemWrite_ref, MemWrite_dut;
wire [2-1:0] ALUOp_ref, ALUOp_dut;
wire Branch_ref, Branch_dut;
wire JalrSel_ref, JalrSel_dut;
wire [2-1:0] RWSel_ref, RWSel_dut;
RefModule  reference(.Opcode(Opcode),.ALUSrc(ALUSrc_ref),.MemtoReg(MemtoReg_ref),.RegWrite(RegWrite_ref),.MemRead(MemRead_ref),.MemWrite(MemWrite_ref),.ALUOp(ALUOp_ref),.Branch(Branch_ref),.JalrSel(JalrSel_ref),.RWSel(RWSel_ref));
TopModule  dut(.Opcode(Opcode),.ALUSrc(ALUSrc_dut),.MemtoReg(MemtoReg_dut),.RegWrite(RegWrite_dut),.MemRead(MemRead_dut),.MemWrite(MemWrite_dut),.ALUOp(ALUOp_dut),.Branch(Branch_dut),.JalrSel(JalrSel_dut),.RWSel(RWSel_dut));

task check; reg bad; begin bad=0; samples=samples+1;
if((1) && ((^(ALUSrc_ref) === 1'bx) || (ALUSrc_dut !== ALUSrc_ref))) begin bad=1; if(errors<8) $display("t=%0t ALUSrc: got=%h expected=%h",$time,ALUSrc_dut,ALUSrc_ref); end
if(((Opcode==7'h33 || Opcode==7'h13 || Opcode==7'h03 || Opcode==7'h23 || Opcode==7'h63 || Opcode==7'h6f || Opcode==7'h67 || Opcode==7'h37 || Opcode==7'h17)) && ((^(MemtoReg_ref) === 1'bx) || (MemtoReg_dut !== MemtoReg_ref))) begin bad=1; if(errors<8) $display("t=%0t MemtoReg: got=%h expected=%h",$time,MemtoReg_dut,MemtoReg_ref); end
if(((Opcode==7'h33 || Opcode==7'h13 || Opcode==7'h03 || Opcode==7'h23 || Opcode==7'h63 || Opcode==7'h6f || Opcode==7'h67 || Opcode==7'h37 || Opcode==7'h17)) && ((^(RegWrite_ref) === 1'bx) || (RegWrite_dut !== RegWrite_ref))) begin bad=1; if(errors<8) $display("t=%0t RegWrite: got=%h expected=%h",$time,RegWrite_dut,RegWrite_ref); end
if(((Opcode==7'h33 || Opcode==7'h13 || Opcode==7'h03 || Opcode==7'h23 || Opcode==7'h63 || Opcode==7'h6f || Opcode==7'h67 || Opcode==7'h37 || Opcode==7'h17)) && ((^(MemRead_ref) === 1'bx) || (MemRead_dut !== MemRead_ref))) begin bad=1; if(errors<8) $display("t=%0t MemRead: got=%h expected=%h",$time,MemRead_dut,MemRead_ref); end
if(((Opcode==7'h33 || Opcode==7'h13 || Opcode==7'h03 || Opcode==7'h23 || Opcode==7'h63 || Opcode==7'h6f || Opcode==7'h67 || Opcode==7'h37 || Opcode==7'h17)) && ((^(MemWrite_ref) === 1'bx) || (MemWrite_dut !== MemWrite_ref))) begin bad=1; if(errors<8) $display("t=%0t MemWrite: got=%h expected=%h",$time,MemWrite_dut,MemWrite_ref); end
if(((Opcode==7'h33 || Opcode==7'h13 || Opcode==7'h03 || Opcode==7'h23 || Opcode==7'h63 || Opcode==7'h6f || Opcode==7'h67 || Opcode==7'h37 || Opcode==7'h17)) && ((^(ALUOp_ref) === 1'bx) || (ALUOp_dut !== ALUOp_ref))) begin bad=1; if(errors<8) $display("t=%0t ALUOp: got=%h expected=%h",$time,ALUOp_dut,ALUOp_ref); end
if(((Opcode==7'h33 || Opcode==7'h13 || Opcode==7'h03 || Opcode==7'h23 || Opcode==7'h63 || Opcode==7'h6f || Opcode==7'h67 || Opcode==7'h37 || Opcode==7'h17)) && ((^(Branch_ref) === 1'bx) || (Branch_dut !== Branch_ref))) begin bad=1; if(errors<8) $display("t=%0t Branch: got=%h expected=%h",$time,Branch_dut,Branch_ref); end
if(((Opcode==7'h33 || Opcode==7'h13 || Opcode==7'h03 || Opcode==7'h23 || Opcode==7'h63 || Opcode==7'h6f || Opcode==7'h67 || Opcode==7'h37 || Opcode==7'h17)) && ((^(JalrSel_ref) === 1'bx) || (JalrSel_dut !== JalrSel_ref))) begin bad=1; if(errors<8) $display("t=%0t JalrSel: got=%h expected=%h",$time,JalrSel_dut,JalrSel_ref); end
if(((Opcode==7'h33 || Opcode==7'h13 || Opcode==7'h03 || Opcode==7'h23 || Opcode==7'h63 || Opcode==7'h6f || Opcode==7'h67 || Opcode==7'h37 || Opcode==7'h17)) && ((^(RWSel_ref) === 1'bx) || (RWSel_dut !== RWSel_ref))) begin bad=1; if(errors<8) $display("t=%0t RWSel: got=%h expected=%h",$time,RWSel_dut,RWSel_ref); end
if(bad) errors=errors+1; end endtask
task sample; begin #2; check; end endtask
initial begin
#1; Opcode='1; #1; Opcode=0; #1; 
for(i=0;i<128;i=i+1) begin Opcode=i; sample; end
repeat(512) begin Opcode=rnd(); sample; end

#2; $finish; end

final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #10000000; $display("TIMEOUT"); $finish; end
endmodule
