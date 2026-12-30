`timescale 1ns/1ns
module tb;
  reg clk = 0;
  integer clocks = 0;
  integer errors = 0;
  integer i;
  reg [6:0] in_Opcode;
  wire out_ALUSrc_ref;
  wire out_ALUSrc_dut;
  wire out_MemtoReg_ref;
  wire out_MemtoReg_dut;
  wire out_RegWrite_ref;
  wire out_RegWrite_dut;
  wire out_MemRead_ref;
  wire out_MemRead_dut;
  wire out_MemWrite_ref;
  wire out_MemWrite_dut;
  wire [1:0] out_ALUOp_ref;
  wire [1:0] out_ALUOp_dut;
  wire out_Branch_ref;
  wire out_Branch_dut;
  wire out_JalrSel_ref;
  wire out_JalrSel_dut;
  wire [1:0] out_RWSel_ref;
  wire [1:0] out_RWSel_dut;
  wire tb_match = ({out_ALUSrc_ref, out_MemtoReg_ref, out_RegWrite_ref, out_MemRead_ref, out_MemWrite_ref, out_ALUOp_ref, out_Branch_ref, out_JalrSel_ref, out_RWSel_ref} === ({out_ALUSrc_ref, out_MemtoReg_ref, out_RegWrite_ref, out_MemRead_ref, out_MemWrite_ref, out_ALUOp_ref, out_Branch_ref, out_JalrSel_ref, out_RWSel_ref} ^ {out_ALUSrc_dut, out_MemtoReg_dut, out_RegWrite_dut, out_MemRead_dut, out_MemWrite_dut, out_ALUOp_dut, out_Branch_dut, out_JalrSel_dut, out_RWSel_dut} ^ {out_ALUSrc_ref, out_MemtoReg_ref, out_RegWrite_ref, out_MemRead_ref, out_MemWrite_ref, out_ALUOp_ref, out_Branch_ref, out_JalrSel_ref, out_RWSel_ref}));
  always #5 clk = ~clk;
  always @(negedge clk) begin
    clocks = clocks + 1;
    if (!tb_match) errors = errors + 1;
  end
  RefModule ref_i (.Opcode(in_Opcode), .ALUSrc(out_ALUSrc_ref), .MemtoReg(out_MemtoReg_ref), .RegWrite(out_RegWrite_ref), .MemRead(out_MemRead_ref), .MemWrite(out_MemWrite_ref), .ALUOp(out_ALUOp_ref), .Branch(out_Branch_ref), .JalrSel(out_JalrSel_ref), .RWSel(out_RWSel_ref));
  TopModule top_i (.Opcode(in_Opcode), .ALUSrc(out_ALUSrc_dut), .MemtoReg(out_MemtoReg_dut), .RegWrite(out_RegWrite_dut), .MemRead(out_MemRead_dut), .MemWrite(out_MemWrite_dut), .ALUOp(out_ALUOp_dut), .Branch(out_Branch_dut), .JalrSel(out_JalrSel_dut), .RWSel(out_RWSel_dut));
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
      in_Opcode = $urandom;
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
