`timescale 1ns/1ps
module tb;
reg completed=0;
reg [8:0] Cur_PC;
reg [31:0] Imm;
reg JalrSel;
reg Branch;
reg [31:0] AluResult;
wire [31:0] PC_Imm_ref, PC_Imm_dut;
wire [31:0] PC_Four_ref, PC_Four_dut;
wire [31:0] BrPC_ref, BrPC_dut;
wire PcSel_ref, PcSel_dut;
RefModule oracle(.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult), .PC_Imm(PC_Imm_ref), .PC_Four(PC_Four_ref), .BrPC(BrPC_ref), .PcSel(PcSel_ref));
TopModule dut(.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult), .PC_Imm(PC_Imm_dut), .PC_Four(PC_Four_dut), .BrPC(BrPC_dut), .PcSel(PcSel_dut));
wire [96:0] expected = {PC_Imm_ref, PC_Four_ref, BrPC_ref, PcSel_ref};
wire [96:0] actual = {PC_Imm_dut, PC_Four_dut, BrPC_dut, PcSel_dut};
integer errors=0, samples=0, i,j,k,n;
reg checking=0;
reg [31:0] rng=32'h6384e2ab;
function automatic [31:0] rnd;
    begin rng = rng ^ (rng << 13); rng = rng ^ (rng >> 17); rng = rng ^ (rng << 5); rnd=rng; end
endfunction
// Only X bits in the oracle denote unspecified data (e.g. unread FIFO RAM).
// Z is an observable bus value and is checked exactly.
task check;
    integer bitno; reg bad;
    begin
      if(checking) begin
        bad=0;
        for(bitno=0;bitno<$bits(expected);bitno=bitno+1)
          if(expected[bitno] !== 1'bx && actual[bitno] !== expected[bitno]) bad=1;

        samples=samples+1;
        if(bad) begin
          if(errors<8) $display("Mismatch t=%0t expected=%h actual=%h",$time,expected,actual);
          errors=errors+1;
        end
      end
    end
endtask
task step; begin #2; check(); end endtask

initial begin
Cur_PC='0; Imm='0; JalrSel='0; Branch='0; AluResult='0;
#1; checking=1;

for(i=0;i<512;i=i+1) for(j=0;j<8;j=j+1) begin Cur_PC=i; {JalrSel,Branch}=j>>1; AluResult=(rnd()&32'hfffffffe)|(j&1); Imm=(i%3==0)?-32'd513:rnd(); step();end
#1; completed=1; $finish;
end
initial begin #10000000; $display("TIMEOUT"); $finish; end
final begin if(!completed)errors=errors+1; $display("Mismatches: %0d in %0d samples",errors,samples); end
endmodule
