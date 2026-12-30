`timescale 1ns/1ps
module tb;
  reg clk = 0;
  reg rst_n = 0;
  reg [9:0] money = 0;
  reg set = 0;
  reg boost = 0;
  wire [9:0] remain_ref, remain_dut;
  wire yellow_ref, yellow_dut;
  wire red_ref, red_dut;
  integer errors=0, samples=0;
  reg checking=0, done=0;
  integer i,j,k,n;
  reg [31:0] seed=32'h3188ebcc;
  function [31:0] rng;
    input dummy;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  RefModule oracle (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost), .remain(remain_ref), .yellow(yellow_ref), .red(red_ref));
  TopModule dut (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost), .remain(remain_dut), .yellow(yellow_dut), .red(red_dut));
  task check;
    reg bad;
    begin
      if(checking) begin
        samples=samples+1; bad=0;
        if ((1) && (remain_dut !== remain_ref)) begin
          bad=1;
          if(errors<8) $display("remain at %0t: expected %h, got %h", $time, remain_ref, remain_dut);
        end
        if ((1) && (yellow_dut !== yellow_ref)) begin
          bad=1;
          if(errors<8) $display("yellow at %0t: expected %h, got %h", $time, yellow_ref, yellow_dut);
        end
        if ((1) && (red_dut !== red_ref)) begin
          bad=1;
          if(errors<8) $display("red at %0t: expected %h, got %h", $time, red_ref, red_dut);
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

  initial begin
    reset_dut();

    for(i=0;i<2;i=i+1)for(j=0;j<14;j=j+1)begin reset_dut();boost=i;set=1;money=j;tick();set=0;repeat(18)tick();end
    set=1;money=1023;repeat(3)tick();set=0;repeat(20)tick();
    for(i=0;i<1800;i=i+1)begin set=rng(0)%7==0;money=rng(0);boost=rng(0);tick();if(i%199==0)begin if(i[0])reset_dut();else short_reset();end end
    done=1; $finish;
  end
  initial begin #10000000; $display("TIMEOUT"); $finish; end
  final begin
    if(!done) errors=errors+1;
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
