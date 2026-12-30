`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg rst = 1'b1;
  reg [5:0] stall = 6'd0;
  reg flush = 1'b0;
  reg [31:0] new_pc = 32'd0;
  reg branch_flag_i = 1'b0;
  reg [31:0] branch_target_address_i = 32'd0;
  wire [31:0] pc_r, pc_d;
  wire ce_r, ce_d;

  RefModule ref0 (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i), .pc(pc_r), .ce(ce_r));
  TopModule dut (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i), .pc(pc_d), .ce(ce_d));
  wire [32:0] rv = {pc_r, ce_r};
  wire [32:0] dv = {pc_d, ce_d};
  wire [32:0] cmask = {33{1'b1}};
  integer errors = 0, samples = 0;
  integer erra [0:0];
  integer ai_;
  initial for (ai_ = 0; ai_ < 0; ai_ = ai_ + 1) erra[ai_] = 0;
  reg chk_en = 1'b1;
  reg [32:0] rm, dm;
  task do_check;
    begin
      if (chk_en) begin
        samples = samples + 1;
        rm = rv | ~cmask; dm = dv | ~cmask;
        if (rm !== (rm ^ dm ^ rm)) begin
          errors = errors + 1;
          if (errors <= 8) $display("MISMATCH t=%0t ref=%h dut=%h mask=%h", $time, rv, dv, cmask);
        end
      end
    end
  endtask
  always @(posedge clk) begin
    #1 do_check;
    #2 do_check;
    #3 do_check;
    #3 do_check;
  end
  function integer best_err(input integer dummy);
    integer b, q;
    begin
      b = errors;
      for (q = 0; q < 0; q = q + 1) if (erra[q] < b) b = erra[q];
      best_err = b;
    end
  endfunction
  task cyc; begin @(posedge clk); #2; end endtask
  task ncyc(input integer n); begin repeat (n) cyc; end endtask
  initial begin

    integer i, k, mode;
    // initial reset
    ncyc(4);
    rst = 0; ncyc(6);                       // free run +4
    // stall holds pc, also blocks branch
    stall = 6'b000001; branch_flag_i = 1; branch_target_address_i = 32'h00001000; ncyc(3);
    stall = 6'b111110; ncyc(3);              // stall[0]=0 -> branch taken
    branch_flag_i = 0; ncyc(2);
    // flush overrides stall
    stall = 6'b000001; flush = 1; new_pc = 32'h00000020; ncyc(1);
    flush = 0; ncyc(2);
    stall = 0; flush = 1; branch_flag_i = 1; new_pc = 32'h00000040; branch_target_address_i = 32'h00000099; ncyc(2);
    flush = 0; branch_flag_i = 0; ncyc(3);
    // short reset pulses (one and two cycles) in the middle of a run
    rst = 1; ncyc(1); rst = 0; ncyc(4);
    rst = 1; ncyc(2); rst = 0; ncyc(4);
    rst = 1; ncyc(1); rst = 0; flush = 1; new_pc = 32'h0000ABCD; ncyc(1); flush = 0; ncyc(3);
    // reset with flush / branch / stall asserted
    flush = 1; new_pc = 32'h12345678; rst = 1; ncyc(3); rst = 0; ncyc(2); flush = 0; ncyc(2);
    branch_flag_i = 1; branch_target_address_i = 32'h000F0000; rst = 1; ncyc(2); rst = 0; ncyc(2); branch_flag_i = 0; ncyc(3);
    // wraparound
    flush = 1; new_pc = 32'hFFFFFFF8; ncyc(1); flush = 0; ncyc(4);
    // random
    for (i = 0; i < 6000; i = i + 1) begin
      rst = (($urandom % 60) == 0);
      stall = $urandom;
      if ($urandom % 3 == 0) stall[0] = 1'b0;
      flush = (($urandom % 8) == 0);
      branch_flag_i = (($urandom % 4) == 0);
      new_pc = $urandom; branch_target_address_i = $urandom;
      if ($urandom % 4 == 0) begin new_pc = new_pc & 32'hFFFF; branch_target_address_i = branch_target_address_i & 32'hFFF; end
      cyc;
    end
    rst = 0; flush = 0; stall = 0; branch_flag_i = 0; ncyc(5);
    ncyc(3);
    $finish;
  end
  final begin
    $display("Simulation finished at %0t ns", $time);
    $display("Mismatches: %0d in %0d samples", best_err(0), samples);
  end
endmodule
