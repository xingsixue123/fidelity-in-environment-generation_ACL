`timescale 1ns/1ps
module tb;
reg [6:0] Opcode = 0;
wire ALUSrc_ref;
wire ALUSrc_dut;
wire MemtoReg_ref;
wire MemtoReg_dut;
wire RegWrite_ref;
wire RegWrite_dut;
wire MemRead_ref;
wire MemRead_dut;
wire MemWrite_ref;
wire MemWrite_dut;
wire [1:0] ALUOp_ref;
wire [1:0] ALUOp_dut;
wire Branch_ref;
wire Branch_dut;
wire JalrSel_ref;
wire JalrSel_dut;
wire [1:0] RWSel_ref;
wire [1:0] RWSel_dut;
RefModule oracle(
    .Opcode(Opcode),
    .ALUSrc(ALUSrc_ref),
    .MemtoReg(MemtoReg_ref),
    .RegWrite(RegWrite_ref),
    .MemRead(MemRead_ref),
    .MemWrite(MemWrite_ref),
    .ALUOp(ALUOp_ref),
    .Branch(Branch_ref),
    .JalrSel(JalrSel_ref),
    .RWSel(RWSel_ref)
);
TopModule dut(
    .Opcode(Opcode),
    .ALUSrc(ALUSrc_dut),
    .MemtoReg(MemtoReg_dut),
    .RegWrite(RegWrite_dut),
    .MemRead(MemRead_dut),
    .MemWrite(MemWrite_dut),
    .ALUOp(ALUOp_dut),
    .Branch(Branch_dut),
    .JalrSel(JalrSel_dut),
    .RWSel(RWSel_dut)
);

integer errors=0, samples=0;
bit checking=0, completed=0;
integer i,j,k,t;
reg [31:0] rng=32'h72a40d19;
function [31:0] rnd;
 begin rng=rng^(rng<<13); rng=rng^(rng>>17); rng=rng^(rng<<5); rnd=rng; end
endfunction
function [31:0] edgeval(input integer x);
 begin case(x%10)
 0:edgeval=0;1:edgeval=1;2:edgeval=32'hffffffff;3:edgeval=32'h80000000;
 4:edgeval=32'h7fffffff;5:edgeval=32'haaaaaaaa;6:edgeval=32'h55555555;
 7:edgeval=31;8:edgeval=32;default:edgeval=32'hffffffe0; endcase end
endfunction
task check;
 reg bad;
 begin if(checking) begin
 bad=0; samples=samples+1;
 if(ALUSrc_dut !== ALUSrc_ref) bad=1;
if(Opcode==7'h03 || Opcode==7'h23 || Opcode==7'h13 || Opcode==7'h33 || Opcode==7'h63 || Opcode==7'h6f || Opcode==7'h67 || Opcode==7'h37 || Opcode==7'h17)
 if({MemtoReg_dut,RegWrite_dut,MemRead_dut,MemWrite_dut,ALUOp_dut,Branch_dut,JalrSel_dut,RWSel_dut} !== {MemtoReg_ref,RegWrite_ref,MemRead_ref,MemWrite_ref,ALUOp_ref,Branch_ref,JalrSel_ref,RWSel_ref}) bad=1;
 if(bad) errors=errors+1;
 end end
endtask
task tick; begin #2; check(); end endtask


initial begin

checking=1;
for(i=0;i<128;i=i+1) begin Opcode=i; tick(); end
for(i=0;i<300;i=i+1) begin Opcode=rnd(); tick(); end
completed=1; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) $display("TIMEOUT: test did not complete");
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule
