`timescale 1ns/1ps
module tb;
reg [8:0] Cur_PC;
reg [31:0] Imm;
reg JalrSel;
reg Branch;
reg [31:0] AluResult;
wire [31:0] PC_Imm_ref, PC_Imm_dut;
wire [31:0] PC_Four_ref, PC_Four_dut;
wire [31:0] BrPC_ref, BrPC_dut;
wire PcSel_ref, PcSel_dut;
RefModule reference(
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
TopModule candidate(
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
reg checking=1;
reg [31:0] rng=32'hc0ffee37;
function automatic [31:0] rnd;
  begin
    rng=rng^(rng<<13); rng=rng^(rng>>17); rng=rng^(rng<<5); rnd=rng;
  end
endfunction
task check;
  begin
    if(checking) begin
    samples=samples+1;
    if ((PC_Imm_dut !== PC_Imm_ref) ||
        (PC_Four_dut !== PC_Four_ref) ||
        (BrPC_dut !== BrPC_ref) ||
        (PcSel_dut !== PcSel_ref)) begin
      errors=errors+1;
      if (errors<=6) $display("Mismatch at t=%0t, sample=%0d", $time, samples);
    end
    end
  end
endtask

integer i,j,k;
initial begin
  #1;
  Cur_PC=0; Imm=0; JalrSel=0; Branch=0; AluResult=0;
 #1;

for(i=0;i<512;i=i+1) for(j=0;j<8;j=j+1) begin
 Cur_PC=i; {JalrSel,Branch}=j[2:1]; AluResult={rnd(),j[0]};
 Imm=(i%3==0)?32'hffffffff:((i%3==1)?32'h80000000:rnd()); #2; check();
end
  #2; check(); $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin $display("Mismatches: %0d in %0d samples", errors, samples); end
endmodule
