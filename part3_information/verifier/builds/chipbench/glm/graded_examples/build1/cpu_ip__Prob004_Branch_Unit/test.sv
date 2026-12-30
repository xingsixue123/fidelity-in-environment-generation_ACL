`timescale 1ns/1ns
module tb;
  reg clk = 0;
  integer clocks = 0;
  integer errors = 0;
  integer i;
  reg [8:0] in_Cur_PC;
  reg [31:0] in_Imm;
  reg in_JalrSel;
  reg in_Branch;
  reg [31:0] in_AluResult;
  wire [31:0] out_PC_Imm_ref;
  wire [31:0] out_PC_Imm_dut;
  wire [31:0] out_PC_Four_ref;
  wire [31:0] out_PC_Four_dut;
  wire [31:0] out_BrPC_ref;
  wire [31:0] out_BrPC_dut;
  wire out_PcSel_ref;
  wire out_PcSel_dut;
  wire tb_match = ({out_PC_Imm_ref, out_PC_Four_ref, out_BrPC_ref, out_PcSel_ref} === ({out_PC_Imm_ref, out_PC_Four_ref, out_BrPC_ref, out_PcSel_ref} ^ {out_PC_Imm_dut, out_PC_Four_dut, out_BrPC_dut, out_PcSel_dut} ^ {out_PC_Imm_ref, out_PC_Four_ref, out_BrPC_ref, out_PcSel_ref}));
  always #5 clk = ~clk;
  always @(negedge clk) begin
    clocks = clocks + 1;
    if (!tb_match) errors = errors + 1;
  end
  RefModule ref_i (.Cur_PC(in_Cur_PC), .Imm(in_Imm), .JalrSel(in_JalrSel), .Branch(in_Branch), .AluResult(in_AluResult), .PC_Imm(out_PC_Imm_ref), .PC_Four(out_PC_Four_ref), .BrPC(out_BrPC_ref), .PcSel(out_PcSel_ref));
  TopModule top_i (.Cur_PC(in_Cur_PC), .Imm(in_Imm), .JalrSel(in_JalrSel), .Branch(in_Branch), .AluResult(in_AluResult), .PC_Imm(out_PC_Imm_dut), .PC_Four(out_PC_Four_dut), .BrPC(out_BrPC_dut), .PcSel(out_PcSel_dut));
  task step(input integer unused);
    begin
      @(posedge clk);
      #1;
      clocks = clocks + 1;
      if (!tb_match) begin
        if (errors == 0) $display("First mismatch at %0t", $time);
        errors = errors + 1;
      end
    end
  endtask
  task randomize_inputs;
    begin
      in_Cur_PC = $urandom;
      in_Imm = $urandom;
      in_JalrSel = $urandom;
      in_Branch = $urandom;
      in_AluResult = $urandom;
    end
  endtask
  initial begin
    randomize_inputs();
    for (i = 0; i < 300; i = i + 1) begin
      #6 randomize_inputs();
      step(0);
    end
    #1 $finish;
  end
  initial begin
    #100000;
    $display("TIMEOUT");
    $finish;
  end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, clocks);
  end
endmodule
