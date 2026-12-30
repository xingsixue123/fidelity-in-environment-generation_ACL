`timescale 1ns/1ps
module tb;
logic [8:0] Cur_PC = 0;
logic [31:0] Imm = 0;
logic JalrSel = 0;
logic Branch = 0;
logic [31:0] AluResult = 0;
wire [31:0] PC_Imm_ref;
wire [31:0] PC_Imm_dut;
wire [31:0] PC_Four_ref;
wire [31:0] PC_Four_dut;
wire [31:0] BrPC_ref;
wire [31:0] BrPC_dut;
wire PcSel_ref;
wire PcSel_dut;
integer errors=0, samples=0;
integer i,j,k;
reg [31:0] rng=32'h6d2b79f5;
function automatic [31:0] random_word;
    begin
        rng=rng^(rng<<13); rng=rng^(rng>>17); rng=rng^(rng<<5);
        random_word=rng;
    end
endfunction
// Reference X bits are unconstrained; known bits (including Z) must match.
function automatic same(input integer width, input [255:0] expected, actual);
    integer b;
    begin
        same=1;
        for(b=0;b<width;b=b+1)
            if(expected[b] !== 1'bx && expected[b] !== actual[b]) same=0;
    end
endfunction
RefModule reference(.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult), .PC_Imm(PC_Imm_ref), .PC_Four(PC_Four_ref), .BrPC(BrPC_ref), .PcSel(PcSel_ref));
TopModule dut(.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult), .PC_Imm(PC_Imm_dut), .PC_Four(PC_Four_dut), .BrPC(BrPC_dut), .PcSel(PcSel_dut));



task check;
    begin
        samples=samples+1;
        if ((!same(32, PC_Imm_ref, PC_Imm_dut)) || (!same(32, PC_Four_ref, PC_Four_dut)) || (!same(32, BrPC_ref, BrPC_dut)) || (!same(1, PcSel_ref, PcSel_dut))) begin
            errors=errors+1;
            if(errors<=5) $display("Mismatch at %0t",$time);
        end
    end
endtask

task step; begin #2; check; end endtask

initial begin
    
    
    
for(i=0;i<512;i=i+1) for(j=0;j<8;j=j+1) begin
 Cur_PC=i; {JalrSel,Branch}=j>>1; AluResult=(random_word()&32'hfffffffe)|(j&1);
 Imm=(i%3==0)?32'hffffffff:random_word(); step;
end

    $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule

