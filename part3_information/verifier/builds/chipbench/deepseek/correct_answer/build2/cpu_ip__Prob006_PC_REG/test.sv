`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial begin forever #5 clk = ~clk; end

  reg rst;
  reg [5:0] stall;
  reg flush;
  reg [31:0] new_pc;
  reg branch_flag_i;
  reg [31:0] branch_target_address_i;
  wire [31:0] pc_ref, pc_dut;
  wire ce_ref, ce_dut;

  integer errors = 0;
  integer samples = 0;
  reg check_en = 0;

  task check;
    begin
      if (check_en) begin
        samples = samples + 1;
        if ({pc_ref, ce_ref} !== {pc_dut, ce_dut}) begin
          errors = errors + 1;
          if (errors <= 10) $display("MISMATCH t=%0t ref=%h dut=%h", $time, {pc_ref, ce_ref}, {pc_dut, ce_dut});
        end
      end
    end
  endtask

  RefModule ref_module (
      .clk(clk),
      .rst(rst),
      .stall(stall),
      .flush(flush),
      .new_pc(new_pc),
      .branch_flag_i(branch_flag_i),
      .branch_target_address_i(branch_target_address_i),
      .pc(pc_ref),
      .ce(ce_ref)
  );
  TopModule dut (
      .clk(clk),
      .rst(rst),
      .stall(stall),
      .flush(flush),
      .new_pc(new_pc),
      .branch_flag_i(branch_flag_i),
      .branch_target_address_i(branch_target_address_i),
      .pc(pc_dut),
      .ce(ce_dut)
  );

  always @(posedge clk or negedge clk) begin
    #1; check;
  end

  initial begin
    rst = 0;
    stall = 0;
    flush = 0;
    new_pc = 0;
    branch_flag_i = 0;
    branch_target_address_i = 0;
    rst = 1;
    #1; check_en = 1;
    repeat (3) @(posedge clk);
    @(negedge clk);
    rst = 0;
    begin : stim_blk
      integer i;
      for (i = 0; i < 800; i = i + 1) begin
        @(negedge clk);
        rst <= (($urandom % 50) == 0);
        stall <= $urandom;
        flush <= (($urandom % 4) == 0);
        new_pc <= $urandom;
        branch_flag_i <= $urandom;
        branch_target_address_i <= $urandom;
      end
      repeat (20) @(negedge clk);
    end
    $finish;
  end

  initial begin
    #1000000;
    $display("TIMEOUT");
    $finish;
  end

  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
