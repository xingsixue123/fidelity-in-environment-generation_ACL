`timescale 1ns/1ps
module tb;
  reg clk = 0;
  reg rst = 0;
  reg [5:0] stall = 0;
  reg flush = 0;
  reg [31:0] new_pc = 0;
  reg branch_flag_i = 0;
  reg [31:0] branch_target_address_i = 0;
  wire [31:0] pc_ref, pc_dut;
  wire ce_ref, ce_dut;
  integer errors=0, samples=0;
  reg checking=0, done=0;
  integer i,j,k,n;
  reg [31:0] seed=32'h1715609d;
  function [31:0] rng;
    input dummy;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  RefModule oracle (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i), .pc(pc_ref), .ce(ce_ref));
  TopModule dut (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i), .pc(pc_dut), .ce(ce_dut));
  task check;
    reg bad;
    begin
      if(checking) begin
        samples=samples+1; bad=0;
        if ((1) && (pc_dut !== pc_ref)) begin
          bad=1;
          if(errors<8) $display("pc at %0t: expected %h, got %h", $time, pc_ref, pc_dut);
        end
        if ((1) && (ce_dut !== ce_ref)) begin
          bad=1;
          if(errors<8) $display("ce at %0t: expected %h, got %h", $time, ce_ref, ce_dut);
        end
        if(bad) errors=errors+1;
      end
    end
  endtask
  task tick;
    begin
      #4; check(); clk=1; #1; check();
      #4; clk=0; #1; check();
    end
  endtask
  task reset_dut;
    begin
      rst=0; #1; rst=1; #1;
      tick(); checking=1; tick();
      rst=0; #1; check();
    end
  endtask

  initial begin
    reset_dut();

    repeat(5)tick();
    for(i=0;i<64;i=i+1)for(j=0;j<4;j=j+1)begin stall=i;{flush,branch_flag_i}=j;new_pc=rng(0);branch_target_address_i=rng(0);tick();end
    stall=0;flush=1;new_pc=32'hfffffffc;tick();flush=0;branch_flag_i=0;repeat(4)tick();
    for(i=0;i<1200;i=i+1)begin stall=rng(0);flush=(rng(0)%5==0);branch_flag_i=rng(0);new_pc=rng(0);branch_target_address_i=rng(0);tick();if(i%137==0)reset_dut();end
    done=1; $finish;
  end
  initial begin #10000000; $display("TIMEOUT"); $finish; end
  final begin
    if(!done) errors=errors+1;
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
