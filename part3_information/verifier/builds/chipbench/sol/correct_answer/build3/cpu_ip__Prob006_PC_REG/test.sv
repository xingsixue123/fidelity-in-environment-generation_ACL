`timescale 1ns/1ps
module tb;
  reg clk=0;
  always #5 clk=~clk;
  reg  rst;
  reg [5:0] stall;
  reg  flush;
  reg [31:0] new_pc;
  reg  branch_flag_i;
  reg [31:0] branch_target_address_i;
  wire [31:0] pc_ref;
  wire [31:0] pc_dut;
  wire  ce_ref;
  wire  ce_dut;
  RefModule good(.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i), .pc(pc_ref), .ce(ce_ref));
  TopModule dut(.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i), .pc(pc_dut), .ce(ce_dut));
  integer errors=0, samples=0;
  task automatic check;
    begin
      samples=samples+1;
      if ((^pc_ref !== 1'bx) && (pc_ref !== pc_dut)) begin errors=errors+1; if (errors<8) $display("mismatch pc t=%0t ref=%h dut=%h",$time,pc_ref,pc_dut); end
      if ((^ce_ref !== 1'bx) && (ce_ref !== ce_dut)) begin errors=errors+1; if (errors<8) $display("mismatch ce t=%0t ref=%h dut=%h",$time,ce_ref,ce_dut); end
    end
  endtask
  always @(posedge clk or negedge clk) begin #1; check(); end
  integer i;
  initial begin
    rst=1'b1;
    stall='0;
    flush='0;
    new_pc='0;
    branch_flag_i='0;
    branch_target_address_i='0;
    repeat(3) @(negedge clk);
    #1; check();
    rst=1'b0;
    #1; check();
    for(i=0;i<410;i=i+1) begin
      @(negedge clk);
      rst=(i==205 || i==206) ? 1'b1 : 1'b0;
      stall=(i%13<5) ? 6'b000001 : 0;
      flush=(i%23==7);
      new_pc=$urandom;
      branch_flag_i=(i%11==0);
      branch_target_address_i=$urandom;
      #2; check();
    end
    repeat(5) @(posedge clk);
    #2; $finish;
  end
  initial begin #1000000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
