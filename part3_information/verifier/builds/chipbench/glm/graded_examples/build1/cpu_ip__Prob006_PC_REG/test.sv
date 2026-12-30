`timescale 1ns/1ns
module tb;
  reg clk = 0;
  integer clocks = 0;
  integer errors = 0;
  integer i;
  reg rst;
  reg [5:0] in_stall;
  reg in_flush;
  reg [31:0] in_new_pc;
  reg in_branch_flag_i;
  reg [31:0] in_branch_target_address_i;
  wire [31:0] out_pc_ref;
  wire [31:0] out_pc_dut;
  wire out_ce_ref;
  wire out_ce_dut;
  wire tb_match = ({out_pc_ref, out_ce_ref} === ({out_pc_ref, out_ce_ref} ^ {out_pc_dut, out_ce_dut} ^ {out_pc_ref, out_ce_ref}));
  always #5 clk = ~clk;
  always @(negedge clk) begin
    clocks = clocks + 1;
    if (!tb_match) errors = errors + 1;
  end
  RefModule ref_i (.clk(clk), .rst(rst), .stall(in_stall), .flush(in_flush), .new_pc(in_new_pc), .branch_flag_i(in_branch_flag_i), .branch_target_address_i(in_branch_target_address_i), .pc(out_pc_ref), .ce(out_ce_ref));
  TopModule top_i (.clk(clk), .rst(rst), .stall(in_stall), .flush(in_flush), .new_pc(in_new_pc), .branch_flag_i(in_branch_flag_i), .branch_target_address_i(in_branch_target_address_i), .pc(out_pc_dut), .ce(out_ce_dut));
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
      in_stall = $urandom;
      in_flush = $urandom;
      in_new_pc = $urandom;
      in_branch_flag_i = $urandom;
      in_branch_target_address_i = $urandom;
    end
  endtask
  initial begin
    rst = 1;
    randomize_inputs();
    repeat (3) step(0);
    rst = 0;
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
