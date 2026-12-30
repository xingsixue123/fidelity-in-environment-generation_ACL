`timescale 1ns/1ps
module tb;
reg [8:0] Cur_PC = 0;
reg [31:0] Imm = 0;
reg JalrSel = 0;
reg Branch = 0;
reg [31:0] AluResult = 0;
wire [31:0] PC_Imm_ref;
wire [31:0] PC_Imm_dut;
wire [31:0] PC_Four_ref;
wire [31:0] PC_Four_dut;
wire [31:0] BrPC_ref;
wire [31:0] BrPC_dut;
wire PcSel_ref;
wire PcSel_dut;
RefModule oracle(
    .Cur_PC(Cur_PC),
    .Imm(Imm),
    .JalrSel(JalrSel),
    .Branch(Branch),
    .AluResult(AluResult),
    .PC_Imm(PC_Imm_ref),
    .PC_Four(PC_Four_ref),
    .BrPC(BrPC_ref),
    .PcSel(PcSel_ref)
);
TopModule dut(
    .Cur_PC(Cur_PC),
    .Imm(Imm),
    .JalrSel(JalrSel),
    .Branch(Branch),
    .AluResult(AluResult),
    .PC_Imm(PC_Imm_dut),
    .PC_Four(PC_Four_dut),
    .BrPC(BrPC_dut),
    .PcSel(PcSel_dut)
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
 if (PC_Imm_dut !== PC_Imm_ref) begin bad=1; if(errors<8) $display("PC_Imm: expected %h got %h at %0t", PC_Imm_ref,PC_Imm_dut,$time); end
if (PC_Four_dut !== PC_Four_ref) begin bad=1; if(errors<8) $display("PC_Four: expected %h got %h at %0t", PC_Four_ref,PC_Four_dut,$time); end
if (BrPC_dut !== BrPC_ref) begin bad=1; if(errors<8) $display("BrPC: expected %h got %h at %0t", BrPC_ref,BrPC_dut,$time); end
if (PcSel_dut !== PcSel_ref) begin bad=1; if(errors<8) $display("PcSel: expected %h got %h at %0t", PcSel_ref,PcSel_dut,$time); end
 if(bad) errors=errors+1;
 end end
endtask
task tick; begin #2; check(); end endtask


initial begin

checking=1;
for(i=0;i<512;i=i+1) for(j=0;j<8;j=j+1) begin
Cur_PC=i; Imm=(i%3==0)?32'hfffffffc:rnd(); {JalrSel,Branch}=j>>1; AluResult=(rnd()&32'hfffffffe)|(j&1); tick(); end
completed=1; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) $display("TIMEOUT: test did not complete");
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule
