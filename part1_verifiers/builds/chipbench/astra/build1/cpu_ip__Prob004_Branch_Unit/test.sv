`timescale 1ns/1ps
module tb;
reg [9-1:0] Cur_PC = '0;
reg [32-1:0] Imm = '0;
reg JalrSel = '0;
reg Branch = '0;
reg [32-1:0] AluResult = '0;
wire [32-1:0] PC_Imm_ref, PC_Imm_dut;
wire [32-1:0] PC_Four_ref, PC_Four_dut;
wire [32-1:0] BrPC_ref, BrPC_dut;
wire PcSel_ref, PcSel_dut;
RefModule reference (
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
TopModule candidate (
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
reg enabled=0, done=0;
integer i,j,k;
reg [31:0] rng=32'hc0ffee31;
function [31:0] rnd;
    input dummy;
    begin
        rng=rng^(rng<<13); rng=rng^(rng>>17); rng=rng^(rng<<5);
        rnd=rng;
    end
endfunction
// Compare after delta-cycle and nonblocking updates have settled.
task check;
    begin
        if(enabled) begin
            samples=samples+1;
if ({PC_Imm_ref,PC_Four_ref,BrPC_ref,PcSel_ref} !== {PC_Imm_dut,PC_Four_dut,BrPC_dut,PcSel_dut}) begin
                errors=errors+1;
                if(errors<=8) $display("Mismatch at %0t: expected %h, got %h", $time, {PC_Imm_ref,PC_Four_ref,BrPC_ref,PcSel_ref}, {PC_Imm_dut,PC_Four_dut,BrPC_dut,PcSel_dut});
            end
        end
    end
endtask

initial begin
enabled=1;
for(i=0;i<512;i=i+1) for(j=0;j<8;j=j+1) begin
 Cur_PC=i; {JalrSel,Branch}=j>>1; AluResult=(rnd(0)&32'hfffffffe)|(j&1); Imm=rnd(0); #1; check();
end
Imm=32'hffffffff; Cur_PC=0; #1; check();
Cur_PC=511; Imm=32'h7fffffff; #1; check();
done=1; $finish;
end
initial begin
    #100000000; $display("TIMEOUT"); $finish;
end
final begin
    if(!done) errors=errors+1;
    $display("Mismatches: %0d in %0d samples", errors, samples);
end
endmodule
