`timescale 1ns/1ps
module tb;
  reg clk = 0;
  reg rst = 0;
  reg signed_div_i = 0;
  reg [31:0] opdata1_i = 0;
  reg [31:0] opdata2_i = 0;
  reg start_i = 0;
  reg annul_i = 0;
  wire [63:0] result_o_ref, result_o_dut;
  wire ready_o_ref, ready_o_dut;
  integer errors=0, samples=0;
  reg checking=0, done=0;
  integer i,j,k,n;
  reg [31:0] seed=32'hb54cda56;
  function [31:0] rng;
    input dummy;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  RefModule oracle (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i), .result_o(result_o_ref), .ready_o(ready_o_ref));
  TopModule dut (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i), .result_o(result_o_dut), .ready_o(ready_o_dut));
  task check;
    reg bad;
    begin
      if(checking) begin
        samples=samples+1; bad=0;
        if ((1) && (result_o_dut !== result_o_ref)) begin
          bad=1;
          if(errors<8) $display("result_o at %0t: expected %h, got %h", $time, result_o_ref, result_o_dut);
        end
        if ((1) && (ready_o_dut !== ready_o_ref)) begin
          bad=1;
          if(errors<8) $display("ready_o at %0t: expected %h, got %h", $time, ready_o_ref, ready_o_dut);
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

task divide(input [31:0] aa,input [31:0] bb,input ss);
 integer t;
 begin
  opdata1_i=aa;opdata2_i=bb;signed_div_i=ss;start_i=1;annul_i=0;tick();
  for(t=0;t<(bb==0?2:34);t=t+1)tick();
  repeat(3)tick();start_i=0;tick();tick();
 end
endtask
  initial begin
    reset_dut();

    for(i=0;i<2;i=i+1)begin
      divide(0,1,i);divide(1,1,i);divide(32'hffffffff,1,i);divide(32'h80000000,32'hffffffff,i);
      divide(32'hffffffff,32'h80000000,i);divide(32'h80000000,3,i);divide(123,0,i);
      divide(17,5,i);divide(-17,5,i);divide(17,-5,i);divide(-17,-5,i);
      for(j=0;j<80;j=j+1)divide(rng(0),rng(0),i);
    end
    // Late sign inputs are sampled one edge before ready, magnitudes at start.
    for(i=0;i<8;i=i+1)begin
      opdata1_i=71;opdata2_i=6;signed_div_i=0;start_i=1;tick();repeat(32)tick();
      signed_div_i=i[2];opdata1_i={i[1],31'd999};opdata2_i={i[0],31'd11};tick();
      signed_div_i=~i[2];opdata1_i=1;opdata2_i=1;tick();repeat(3)tick();start_i=0;tick();
    end
    // Cancellation at early, last iteration, sign-fix and completion edges.
    for(i=0;i<35;i=i+1)begin
      start_i=1;annul_i=0;signed_div_i=0;opdata1_i=32'habcdef01;opdata2_i=31;tick();
      repeat(i)tick();annul_i=1;tick();annul_i=0;start_i=0;repeat(3)tick();
    end
    for(i=0;i<2;i=i+1)begin
      opdata1_i=31;opdata2_i=i?0:3;start_i=1;tick();
      repeat(i?1:33)tick();start_i=0;tick();repeat(4)tick();
    end
    for(i=0;i<2;i=i+1)begin
      start_i=1;opdata1_i=31;opdata2_i=0;annul_i=0;tick();repeat(i)tick();annul_i=1;tick();start_i=0;annul_i=0;repeat(4)tick();
    end
    start_i=1;opdata1_i=255;opdata2_i=3;tick();repeat(12)tick();reset_dut();start_i=0;repeat(40)tick();
    done=1; $finish;
  end
  initial begin #10000000; $display("TIMEOUT"); $finish; end
  final begin
    if(!done) errors=errors+1;
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
