`timescale 1ns/1ps
module tb;
  reg [8:0] Cur_PC=0;
  reg [31:0] Imm=0;
  reg JalrSel=0;
  reg Branch=0;
  reg [31:0] AluResult=0;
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
  reg [31:0] seed=32'h58ab1e37;
  function automatic [31:0] rng;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  // Only X bits in the reference are wildcards; Z must match exactly.
  function automatic same(input [255:0] a,b, input integer n);
    integer bitno;
    begin same=1; for(bitno=0;bitno<n;bitno=bitno+1)
      if(a[bitno] !== 1'bx && a[bitno] !== b[bitno]) same=0;
    end
  endfunction

  RefModule ref_inst(.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult), .PC_Imm(PC_Imm_ref), .PC_Four(PC_Four_ref), .BrPC(BrPC_ref), .PcSel(PcSel_ref));
  TopModule dut_inst(.Cur_PC(Cur_PC), .Imm(Imm), .JalrSel(JalrSel), .Branch(Branch), .AluResult(AluResult), .PC_Imm(PC_Imm_dut), .PC_Four(PC_Four_dut), .BrPC(BrPC_dut), .PcSel(PcSel_dut));


  task check;
    begin
      samples=samples+1;
      if (!same(PC_Imm_ref, PC_Imm_dut, 32) ||
          !same(PC_Four_ref, PC_Four_dut, 32) ||
          !same(BrPC_ref, BrPC_dut, 32) ||
          !same(PcSel_ref, PcSel_dut, 1)) begin
        errors=errors+1;
        if(errors<=8) $display("Mismatch at %0t", $time);
      end
      
    end
  endtask


  initial begin


for(i=0;i<512;i=i+1) for(j=0;j<8;j=j+1) begin
 Cur_PC=i; {JalrSel,Branch,AluResult[0]}=j;
 AluResult[31:1]=rng(); Imm=(i%2)?32'hfffffff0:32'h7fffffff; #2; check;
end
repeat(1200) begin Cur_PC=rng(); Imm=rng(); JalrSel=rng(); Branch=rng(); AluResult=rng(); #2; check; end

    #12; $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
