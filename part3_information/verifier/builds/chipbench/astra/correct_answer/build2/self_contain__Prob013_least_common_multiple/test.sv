`timescale 1ns/1ps
module tb;
  reg clk = 0;
  reg rst_n = 0;
  reg [7:0] A = 0;
  reg [7:0] B = 0;
  reg vld_in = 0;
  wire [15:0] lcm_out_ref, lcm_out_dut;
  wire [7:0] mcd_out_ref, mcd_out_dut;
  wire vld_out_ref, vld_out_dut;
  integer errors=0, samples=0;
  reg checking=0, done=0;
  integer i,j,k,n;
  reg [31:0] seed=32'h4e11503c;
  function [31:0] rng;
    input dummy;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  RefModule oracle (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_out_ref), .mcd_out(mcd_out_ref), .vld_out(vld_out_ref));
  TopModule dut (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_out_dut), .mcd_out(mcd_out_dut), .vld_out(vld_out_dut));
  task check;
    reg bad;
    begin
      if(checking) begin
        samples=samples+1; bad=0;
        if ((1) && (lcm_out_dut !== lcm_out_ref)) begin
          bad=1;
          if(errors<8) $display("lcm_out at %0t: expected %h, got %h", $time, lcm_out_ref, lcm_out_dut);
        end
        if ((1) && (mcd_out_dut !== mcd_out_ref)) begin
          bad=1;
          if(errors<8) $display("mcd_out at %0t: expected %h, got %h", $time, mcd_out_ref, mcd_out_dut);
        end
        if ((1) && (vld_out_dut !== vld_out_ref)) begin
          bad=1;
          if(errors<8) $display("vld_out at %0t: expected %h, got %h", $time, vld_out_ref, vld_out_dut);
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
      rst_n=1; #1; rst_n=0; #1;
      checking=1; check();
      tick(); checking=1; tick();
      rst_n=1; #1; check();
    end
  endtask
  task short_reset;
    begin
      #1; rst_n=0; #1; check();
      #1; rst_n=1; #1; check();
    end
  endtask

task calculate(input [7:0] aa,input [7:0] bb);
 integer cycles;
 begin
  A=aa;B=bb;vld_in=1;tick();vld_in=0;cycles=0;
  while(!vld_out_ref && cycles<260)begin A=rng(0);B=rng(0);vld_in=(cycles%7==3);tick();cycles=cycles+1;end
  if(cycles==260)begin errors=errors+1;$display("LCM reference did not complete");end
  vld_in=0;tick();
 end
endtask
  initial begin
    reset_dut();

    for(i=1;i<=32;i=i+1)for(j=1;j<=32;j=j+1)calculate(i,j);
    calculate(255,1);calculate(1,255);calculate(254,255);calculate(128,255);calculate(255,255);
    for(i=0;i<100;i=i+1)calculate(1+rng(0)%255,1+rng(0)%255);
    A=255;B=1;vld_in=1;tick();vld_in=0;repeat(17)tick();reset_dut();calculate(18,24);
    repeat(4)tick();
    done=1; $finish;
  end
  initial begin #10000000; $display("TIMEOUT"); $finish; end
  final begin
    if(!done) errors=errors+1;
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
